from __future__ import annotations

import asyncio
import contextlib
from dataclasses import asdict, dataclass
from typing import Any

import cv2
import mss
import numpy as np

from app.capture.processor import FrameProcessor


@dataclass(frozen=True, slots=True)
class CaptureRegion:
    left: int
    top: int
    width: int
    height: int
    fps: int = 10


class LocalCaptureService:
    def __init__(self, processor: FrameProcessor) -> None:
        self.processor = processor
        self._task: asyncio.Task[None] | None = None
        self._region: CaptureRegion | None = None
        self._last_error: str | None = None

    @property
    def running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, region: CaptureRegion) -> None:
        await self.stop()
        self._region = region
        self._last_error = None
        self.processor.reset_filter()
        self._task = asyncio.create_task(self._loop(), name="local-screen-capture")

    async def stop(self) -> None:
        if self._task and not self._task.done():
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        self._task = None

    async def _loop(self) -> None:
        assert self._region is not None
        delay = 1 / self._region.fps
        while True:
            started = asyncio.get_running_loop().time()
            try:
                frame = await asyncio.to_thread(self._grab, self._region)
                await self.processor.ingest(frame, source="local")
                self._last_error = None
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self._last_error = str(exc)
            elapsed = asyncio.get_running_loop().time() - started
            await asyncio.sleep(max(0.01, delay - elapsed))

    @staticmethod
    def _grab(region: CaptureRegion) -> np.ndarray:
        monitor = {
            "left": region.left,
            "top": region.top,
            "width": region.width,
            "height": region.height,
        }
        with mss.mss() as capturer:
            bgra = np.asarray(capturer.grab(monitor))
        return cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR)

    @staticmethod
    def list_monitors() -> list[dict[str, int]]:
        with mss.mss() as capturer:
            return [dict(monitor) for monitor in capturer.monitors]

    def status(self) -> dict[str, Any]:
        return {
            "running": self.running,
            "region": asdict(self._region) if self._region else None,
            "last_error": self._last_error,
        }

