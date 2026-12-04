from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import WebSocket


logger = logging.getLogger(__name__)


class WebSocketHub:
    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.discard(websocket)

    async def publish(self, payload: dict[str, Any]) -> None:
        async with self._lock:
            connections = tuple(self._connections)
        if not connections:
            return
        results = await asyncio.gather(
            *(connection.send_json(payload) for connection in connections),
            return_exceptions=True,
        )
        stale = [
            connection
            for connection, result in zip(connections, results, strict=True)
            if isinstance(result, Exception)
        ]
        if stale:
            async with self._lock:
                for connection in stale:
                    self._connections.discard(connection)

    @property
    def connection_count(self) -> int:
        return len(self._connections)

