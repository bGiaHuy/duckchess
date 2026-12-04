from pathlib import Path

import chess
import cv2
import numpy as np
import pytest

from app.capture import FrameProcessor
from app.config import Settings
from app.game import GameState
from app.vision import TemplateRecognizer


class FakeHub:
    def __init__(self) -> None:
        self.messages: list[dict[str, object]] = []

    async def publish(self, payload: dict[str, object]) -> None:
        self.messages.append(payload)


class FakeCoordinator:
    def __init__(self) -> None:
        self.hub = FakeHub()
        self.analysis_requests = 0
        self.state_publications = 0

    async def publish_state(self, *, source: str) -> None:
        self.state_publications += 1

    def schedule_analysis(self) -> int:
        self.analysis_requests += 1
        return self.analysis_requests


def render_board(board: chess.Board, size: int = 512) -> np.ndarray:
    image = np.zeros((size, size, 3), dtype=np.uint8)
    step = size // 8
    labels = "PNBRQKpnbrqk"
    for row in range(8):
        for col in range(8):
            background = (185, 210, 230) if (row + col) % 2 == 0 else (75, 110, 140)
            image[row * step : (row + 1) * step, col * step : (col + 1) * step] = background
            piece = board.piece_at(chess.square(col, 7 - row))
            if piece:
                center = (col * step + step // 2, row * step + step // 2)
                index = labels.index(piece.symbol())
                color = (230 - index * 17,) * 3
                cv2.circle(image, center, 9 + index, color, -1)
                cv2.putText(
                    image,
                    piece.symbol(),
                    (center[0] - 8, center[1] + 6),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 0, 255),
                    2,
                    cv2.LINE_AA,
                )
    return image


@pytest.mark.asyncio
async def test_stable_frames_advance_game_and_request_analysis(tmp_path: Path) -> None:
    config = Settings(
        calibration_path=tmp_path / "calibration.npz",
        stable_frames=2,
        min_recognition_confidence=0,
    )
    game = GameState()
    coordinator = FakeCoordinator()
    processor = FrameProcessor(
        config,
        TemplateRecognizer(config.calibration_path),
        game,
        coordinator,  # type: ignore[arg-type]
    )
    await processor.calibrate(render_board(chess.Board()), chess.STARTING_FEN, "white")

    moved = chess.Board()
    moved.push_uci("e2e4")
    frame = render_board(moved)
    first = await processor.ingest(frame)
    second = await processor.ingest(frame)

    assert first["status"] == "stabilizing"
    assert second["status"] == "advanced"
    assert second["move"] == "e2e4"
    assert game.snapshot().last_move == "e2e4"
    assert coordinator.analysis_requests == 2  # once after calibration, once after the move
    assert coordinator.state_publications == 2

