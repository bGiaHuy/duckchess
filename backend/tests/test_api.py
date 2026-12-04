from fastapi.testclient import TestClient

from app.main import app


def test_health_and_status() -> None:
    with TestClient(app) as client:
        health = client.get("/api/health")
        status = client.get("/api/status")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert status.status_code == 200
    assert status.json()["position"]["turn"] == "white"


def test_manual_move_updates_game() -> None:
    with TestClient(app) as client:
        response = client.post("/api/game/move", json={"uci": "e2e4"})

    assert response.status_code == 200
    assert response.json()["last_move"] == "e2e4"
    assert response.json()["turn"] == "black"

