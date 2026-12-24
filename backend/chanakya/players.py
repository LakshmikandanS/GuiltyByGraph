"""Players. A guest can play at once: a name and a portrait are enough."""

from __future__ import annotations

import secrets
from typing import Annotated, Any

from fastapi import Depends, Header, HTTPException, WebSocket

from chanakya import db

db.register(
    """
    CREATE TABLE IF NOT EXISTS players (
        id TEXT PRIMARY KEY,
        token TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        portrait TEXT NOT NULL,
        college TEXT,
        is_professor INTEGER NOT NULL DEFAULT 0,
        is_sample INTEGER NOT NULL DEFAULT 0,
        created_at REAL NOT NULL
    );
    """
)

Player = dict[str, Any]


def create(
    name: str, portrait: str = "student-1", college: str | None = None, is_professor: bool = False, is_sample: bool = False
) -> Player:
    player_id = db.new_id("p")
    token = secrets.token_urlsafe(24)
    clean = " ".join(name.split())[:24] or "Guest"
    db.run(
        "INSERT INTO players (id, token, name, portrait, college, is_professor, is_sample, created_at) VALUES (?,?,?,?,?,?,?,?)",
        player_id, token, clean, portrait, college, int(is_professor), int(is_sample), db.now(),
    )  # fmt: skip
    return get(player_id)


def get(player_id: str) -> Player:
    row = db.one("SELECT * FROM players WHERE id = ?", player_id)
    if row is None:
        raise KeyError(player_id)
    return row


def by_token(token: str | None) -> Player | None:
    return db.one("SELECT * FROM players WHERE token = ?", token) if token else None


def public(player: Player) -> dict[str, Any]:
    """The only player fields other people may see."""
    return {
        "id": player["id"],
        "name": player["name"],
        "portrait": player["portrait"],
        "college": player["college"],
        "is_professor": bool(player["is_professor"]),
        "is_sample": bool(player["is_sample"]),
    }


def error(status: int, code: str, message: str, retry: bool = False) -> HTTPException:
    """Every API error has this one shape."""
    return HTTPException(status, detail={"error": {"code": code, "message": message, "retry": retry}})


def current_player(x_player_token: Annotated[str | None, Header()] = None) -> Player:
    player = by_token(x_player_token)
    if player is None:
        raise error(401, "no_player", "Start a session first.")
    return player


def current_professor(player: Annotated[Player, Depends(current_player)]) -> Player:
    if not player["is_professor"]:
        raise error(403, "professor_only", "This page is for professors.")
    return player


def socket_player(ws: WebSocket) -> Player | None:
    """WebSocket connections send the token as ?token=..."""
    return by_token(ws.query_params.get("token"))
