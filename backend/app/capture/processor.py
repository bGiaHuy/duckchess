from __future__ import annotations

import asyncio
import hashlib
import time
from typing import Any

import cv2
import numpy as np

from app.config import Settings
from app.game import GameState
from app.realtime import RealtimeCoordinator
from app.vision import RecognitionError, TemplateRecognizer


class FrameProcessor:
    """Debounces frames, recognizes a stable board and advances legal game state."""

    def __init__(
        self,
        config: Settings,
        recognizer: TemplateRecognizer,
        game: GameState,
        coordinator: RealtimeCoordinator,
    ) -> None:
        self.config = config
        self.recognizer = recognizer
        self.game = game
        self.coordinator = coordinator
        self._lock = asyncio.Lock()
        self._candidate: np.ndarray | None = None
        self._candidate_frame: np.ndarray | None = None
        self._stable_count = 0
        self._last_digest: str | None = None
        self._frames_received = 0
        self._frames_processed = 0
        self._last_result: dict[str, Any] | None = None

    async def calibrate(self, image: np.ndarray, fen: str, orientation: str) -> dict[str, Any]:
        async with self._lock:
            metadata = await asyncio.to_thread(
                self.recognizer.calibrate,
                image,
                fen,
                orientation,
            )
            snapshot = self.game.reset(fen)
            self._reset_filter_unlocked()
        await self.coordinator.hub.publish(
            {
                "type": "calibration",
                "calibrated": True,
                "metadata": metadata,
                "position": snapshot.to_dict(),
            }
        )
        await self.coordinator.publish_state(source="calibration")
        self.coordinator.schedule_analysis()
        return metadata

    async def ingest(self, image: np.ndarray, *, source: str = "browser") -> dict[str, Any]:
        started = time.perf_counter()
        async with self._lock:
            self._frames_received += 1
            if not self.recognizer.calibrated:
                return {"status": "not_calibrated", "detail": "Hãy hiệu chỉnh từ vị trí đã biết"}

            small = cv2.resize(image, (96, 96), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            if self._candidate is None:
                self._candidate = gray
                self._candidate_frame = image.copy()
                self._stable_count = 1
                return {"status": "stabilizing", "stable_frames": 1}

            absdiff = cv2.absdiff(gray, self._candidate)
            difference = float(np.mean(absdiff))
            max_tile_diff = float(
                np.max(absdiff.reshape(8, 12, 8, 12).mean(axis=(1, 3)))
            )
            tile_threshold = max(2.5, self.config.stable_threshold * 1.8)
            if difference <= self.config.stable_threshold and max_tile_diff <= tile_threshold:
                self._stable_count += 1
                self._candidate_frame = image.copy()
            else:
                self._candidate = gray
                self._candidate_frame = image.copy()
                self._stable_count = 1
                return {
                    "status": "stabilizing",
                    "stable_frames": 1,
                    "difference": round(difference, 3),
                }

            if self._stable_count < self.config.stable_frames:
                return {
                    "status": "stabilizing",
                    "stable_frames": self._stable_count,
                    "difference": round(difference, 3),
                }

            assert self._candidate_frame is not None
            digest = hashlib.blake2b(gray.tobytes(), digest_size=12).hexdigest()
            if digest == self._last_digest:
                return {"status": "duplicate", "stable_frames": self._stable_count}

            frame = self._candidate_frame.copy()
            self._last_digest = digest
            self._frames_processed += 1

            try:
                recognition = await asyncio.to_thread(self.recognizer.recognize, frame)
            except RecognitionError as exc:
                result = {"status": "recognition_error", "detail": str(exc)}
                self._last_result = result
                return result

            reconciliation = self.game.reconcile_piece_placement(
                recognition.board_fen,
                max_square_mismatches=0,
            )
            if (
                recognition.confidence < self.config.min_recognition_confidence
                and reconciliation.status not in {"advanced", "unchanged"}
            ):
                result = {
                    "status": "low_confidence",
                    "confidence": recognition.confidence,
                    "detail": "Độ tin cậy nhận diện dưới ngưỡng",
                }
                self._last_result = result
                return result
            result = {
                "status": reconciliation.status,
                "recognition": recognition.to_dict(),
                "position": reconciliation.snapshot.to_dict(),
                "move": reconciliation.move_uci,
                "san": reconciliation.move_san,
                "moves": list(reconciliation.moves_uci),
                "sans": list(reconciliation.moves_san),
                "detail": reconciliation.detail,
                "processing_ms": round((time.perf_counter() - started) * 1000, 1),
                "source": source,
            }
            self._last_result = result

        await self.coordinator.hub.publish({"type": "recognition", **result})
        if reconciliation.status == "advanced":
            await self.coordinator.publish_state(source="vision")
            self.coordinator.schedule_analysis()
        return result

    def reset_filter(self) -> None:
        self._reset_filter_unlocked()

    def _reset_filter_unlocked(self) -> None:
        self._candidate = None
        self._candidate_frame = None
        self._stable_count = 0
        self._last_digest = None

    def status(self) -> dict[str, Any]:
        return {
            "calibrated": self.recognizer.calibrated,
            "orientation": self.recognizer.orientation,
            "frames_received": self._frames_received,
            "frames_processed": self._frames_processed,
            "stable_frames": self._stable_count,
            "last_result": self._last_result,
        }

