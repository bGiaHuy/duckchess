from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any

from app.config import Settings
from app.engine import EngineUnavailableError, StockfishService
from app.game import GameState
from app.realtime.hub import WebSocketHub


logger = logging.getLogger(__name__)


class RealtimeCoordinator:
    """Connects authoritative game state, Stockfish and WebSocket clients."""

    def __init__(
        self,
        config: Settings,
        game: GameState,
        engine: StockfishService,
        hub: WebSocketHub,
    ) -> None:
        self.config = config
        self.game = game
        self.engine = engine
        self.hub = hub
        self._generation = 0
        self._analysis_task: asyncio.Task[None] | None = None

    async def publish_state(self, *, source: str = "system") -> None:
        await self.hub.publish(
            {
                "type": "position",
                "source": source,
                "position": self.game.snapshot().to_dict(),
            }
        )

    def schedule_analysis(
        self,
        *,
        movetime_ms: int | None = None,
        multipv: int | None = None,
    ) -> int:
        self._generation += 1
        generation = self._generation
        if self._analysis_task and not self._analysis_task.done():
            self._analysis_task.cancel()
        self._analysis_task = asyncio.create_task(
            self._run_analysis(generation, movetime_ms=movetime_ms, multipv=multipv),
            name=f"stockfish-analysis-{generation}",
        )
        return generation

    async def analyze_now(
        self,
        fen: str,
        *,
        movetime_ms: int | None = None,
        multipv: int | None = None,
    ) -> dict[str, Any]:
        return await self.engine.analyze(
            fen,
            movetime_ms=movetime_ms,
            multipv=multipv,
        )

    async def _run_analysis(
        self,
        generation: int,
        *,
        movetime_ms: int | None,
        multipv: int | None,
    ) -> None:
        snapshot = self.game.snapshot()
        try:
            result = await self.engine.analyze(
                snapshot.fen,
                movetime_ms=movetime_ms,
                multipv=multipv,
            )
        except asyncio.CancelledError:
            raise
        except EngineUnavailableError as exc:
            if generation == self._generation:
                await self.hub.publish(
                    {"type": "engine_error", "message": str(exc), "fen": snapshot.fen}
                )
            return
        except Exception as exc:  # keep the live loop alive on engine protocol failures
            logger.exception("Unexpected analysis error")
            if generation == self._generation:
                await self.hub.publish(
                    {"type": "engine_error", "message": str(exc), "fen": snapshot.fen}
                )
            return

        if generation != self._generation or self.game.snapshot().fen != snapshot.fen:
            return
        await self.hub.publish(result)

    async def close(self) -> None:
        if self._analysis_task and not self._analysis_task.done():
            self._analysis_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._analysis_task
        await self.engine.close()

