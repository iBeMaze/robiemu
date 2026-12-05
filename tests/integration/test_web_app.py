"""Integrationstests des Web-Controllers: statische View und WebSocket (M0)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from robiemu import __version__
from robiemu.app import create_app
from robiemu.config import Settings


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app(Settings()))


def test_start_page_is_served(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    assert "<h1>RobiEmu</h1>" in response.text


@pytest.mark.parametrize(
    ("path", "content_type"),
    [
        ("/css/style.css", "text/css"),
        ("/js/main.js", "javascript"),
        ("/js/connection.js", "javascript"),
    ],
)
def test_static_assets_are_served(client: TestClient, path: str, content_type: str) -> None:
    response = client.get(path)
    assert response.status_code == 200
    assert content_type in response.headers["content-type"]


def test_unknown_path_returns_404(client: TestClient) -> None:
    assert client.get("/gibt-es-nicht.html").status_code == 404


def test_websocket_hello_and_ping(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        assert ws.receive_json() == {"type": "hello", "app": "RobiEmu", "version": __version__}
        ws.send_json({"type": "ping", "id": 1})
        pong = ws.receive_json()
        assert pong["type"] == "pong" and pong["id"] == 1
        assert isinstance(pong["server_time"], float)


def test_websocket_invalid_message_keeps_connection(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.receive_json()  # hello
        ws.send_text("kein json")
        assert ws.receive_json()["type"] == "error"
        ws.send_json({"type": "ping", "id": 2})
        assert ws.receive_json()["id"] == 2
