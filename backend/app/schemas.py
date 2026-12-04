from __future__ import annotations

from typing import Literal

import chess
from pydantic import BaseModel, Field, field_validator


class AnalyzeRequest(BaseModel):
    fen: str
    movetime_ms: int = Field(default=180, ge=25, le=10_000)
    multipv: int = Field(default=3, ge=1, le=10)

    @field_validator("fen")
    @classmethod
    def validate_fen(cls, value: str) -> str:
        try:
            chess.Board(value)
        except ValueError as exc:
            raise ValueError(f"FEN không hợp lệ: {exc}") from exc
        return value


class ResetRequest(BaseModel):
    fen: str = chess.STARTING_FEN

    @field_validator("fen")
    @classmethod
    def validate_fen(cls, value: str) -> str:
        try:
            chess.Board(value)
        except ValueError as exc:
            raise ValueError(f"FEN không hợp lệ: {exc}") from exc
        return value


class MoveRequest(BaseModel):
    uci: str = Field(min_length=4, max_length=5)


class EncodedFrameRequest(BaseModel):
    image_data: str = Field(description="JPEG/PNG encoded as base64 or a data URL")


class CalibrationRequest(EncodedFrameRequest):
    fen: str = chess.STARTING_FEN
    orientation: Literal["white", "black"] = "white"

    @field_validator("fen")
    @classmethod
    def validate_fen(cls, value: str) -> str:
        try:
            chess.Board(value)
        except ValueError as exc:
            raise ValueError(f"FEN hiệu chỉnh không hợp lệ: {exc}") from exc
        return value


class LocalCaptureConfig(BaseModel):
    left: int
    top: int
    width: int = Field(ge=160, le=4096)
    height: int = Field(ge=160, le=4096)
    fps: int = Field(default=10, ge=1, le=30)

