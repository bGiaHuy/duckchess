from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

import chess
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.capture import FrameProcessor, LocalCaptureService
from app.capture.local import CaptureRegion
from app.config import PROJECT_DIR, Settings, settings
from app.engine import EngineUnavailableError, StockfishService
from app.game import GameState, GameStateError
from app.realtime import RealtimeCoordinator, WebSocketHub
from app.schemas import (
    AnalyzeRequest,
    CalibrationRequest,
    EncodedFrameRequest,
    LocalCaptureConfig,
    MoveRequest,
    ResetRequest,
)
from app.vision import CalibrationError, RecognitionError, TemplateRecognizer
from app.vision.codec import ImageDecodeError, decode_image_data


logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


class AppContainer:
    def __init__(self, config: Settings) -> None:
        self.settings = config
        self.game = GameState()
        self.engine = StockfishService(config)
        self.hub = WebSocketHub()
        self.coordinator = RealtimeCoordinator(config, self.game, self.engine, self.hub)
        self.recognizer = TemplateRecognizer(config.calibration_path)
        self.processor = FrameProcessor(config, self.recognizer, self.game, self.coordinator)
        self.local_capture = LocalCaptureService(self.processor)

    async def close(self) -> None:
        await self.local_capture.stop()
        await self.coordinator.close()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.container = AppContainer(settings)
    logger.info("ChessAI backend ready; Stockfish status: %s", app.state.container.engine.status())
    try:
        yield
    finally:
        await app.state.container.close()


app = FastAPI(
    title="ChessAI API",
    version="0.1.0",
    description="Real-time board recognition and local Stockfish analysis",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def container() -> AppContainer:
    return app.state.container


@app.get("/api/health")
async def health() -> dict[str, Any]:
    services = container()
    return {
        "status": "ok",
        "version": app.version,
        "engine": services.engine.status(),
        "vision": services.processor.status(),
        "capture": services.local_capture.status(),
        "websocket_clients": services.hub.connection_count,
    }


@app.get("/api/status")
async def get_status() -> dict[str, Any]:
    services = container()
    return {
        "position": services.game.snapshot().to_dict(),
        "engine": services.engine.status(),
        "vision": services.processor.status(),
        "capture": services.local_capture.status(),
    }


@app.post("/api/analyze")
async def analyze(request: AnalyzeRequest) -> dict[str, Any]:
    try:
        return await container().coordinator.analyze_now(
            request.fen,
            movetime_ms=request.movetime_ms,
            multipv=request.multipv,
        )
    except EngineUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@app.post("/api/game/reset")
async def reset_game(request: ResetRequest) -> dict[str, Any]:
    services = container()
    try:
        snapshot = services.game.reset(request.fen)
    except GameStateError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    services.processor.reset_filter()
    await services.coordinator.publish_state(source="manual_reset")
    services.coordinator.schedule_analysis()
    return snapshot.to_dict()


@app.post("/api/game/move")
async def apply_move(request: MoveRequest) -> dict[str, Any]:
    services = container()
    try:
        snapshot = services.game.apply_uci(request.uci)
    except GameStateError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    services.processor.reset_filter()
    await services.coordinator.publish_state(source="manual_move")
    services.coordinator.schedule_analysis()
    return snapshot.to_dict()


@app.get("/api/game/pgn")
async def get_pgn() -> dict[str, str]:
    return {"pgn": container().game.pgn()}


@app.post("/api/calibration")
async def calibrate(request: CalibrationRequest) -> dict[str, Any]:
    services = container()
    try:
        image = decode_image_data(request.image_data)
        metadata = await services.processor.calibrate(image, request.fen, request.orientation)
    except (ImageDecodeError, CalibrationError, RecognitionError, GameStateError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"status": "calibrated", "metadata": metadata}


@app.post("/api/capture/frame")
async def process_frame(request: EncodedFrameRequest) -> dict[str, Any]:
    try:
        image = decode_image_data(request.image_data)
        return await container().processor.ingest(image, source="browser")
    except (ImageDecodeError, RecognitionError, GameStateError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/capture/monitors")
async def list_monitors() -> dict[str, Any]:
    try:
        monitors = await asyncio.to_thread(LocalCaptureService.list_monitors)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Không đọc được danh sách màn hình: {exc}") from exc
    return {"monitors": monitors}


@app.post("/api/capture/local/start")
async def start_local_capture(request: LocalCaptureConfig) -> dict[str, Any]:
    services = container()
    region = CaptureRegion(**request.model_dump())
    await services.local_capture.start(region)
    return services.local_capture.status()


@app.post("/api/capture/local/stop")
async def stop_local_capture() -> dict[str, Any]:
    services = container()
    await services.local_capture.stop()
    return services.local_capture.status()


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    services = container()
    await services.hub.connect(websocket)
    await websocket.send_json(
        {
            "type": "hello",
            "position": services.game.snapshot().to_dict(),
            "engine": services.engine.status(),
            "vision": services.processor.status(),
        }
    )
    try:
        while True:
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await services.hub.disconnect(websocket)
    except Exception:
        await services.hub.disconnect(websocket)


frontend_dist = PROJECT_DIR / "frontend" / "dist"
if frontend_dist.exists():
    assets_dir = frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def serve_frontend(path: str) -> FileResponse:
        requested = (frontend_dist / path).resolve()
        if path and requested.is_file() and frontend_dist.resolve() in requested.parents:
            return FileResponse(requested)
        return FileResponse(frontend_dist / "index.html")

