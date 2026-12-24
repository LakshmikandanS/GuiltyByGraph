"""Players. A guest can play at once. We keep a name the player chose, nothing else about them."""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import Depends, Header, HTTPException

from chanakya import db

db.register(
    """
    CREATE TABLE IF NOT EXISTS players (
        id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, name TEXT NOT NULL, adult INTEGER NOT NULL, created_at REAL NOT NULL
    );
    CREATE TABLE IF NOT EXISTS days (player_id TEXT NOT NULL, day TEXT NOT NULL, PRIMARY KEY (player_id, day));
    """
)
Player = dict[str, Any]
INDIA = ZoneInfo("Asia/Kolkata")


def error(status: int, code: str, message: str, retry: bool = False) -> HTTPException:
    """Every API error has this one shape."""
    return HTTPException(status, detail={"error": {"code": code, "message": message, "retry": retry}})


def clean_name(name: str | None) -> str:
    kept = "".join(c for c in (name or "") if c.isalpha() or c in " .-'’")
    return " ".join(kept.split())[:20]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create(name: str | None) -> tuple[str, Player]:
    token, player_id = secrets.token_urlsafe(24), db.new_id("p")
    db.run("INSERT INTO players VALUES (?,?,?,1,?)", player_id, _hash(token), clean_name(name) or "Guest", db.now())
    return token, get(player_id)


def get(player_id: str) -> Player:
    row = db.one("SELECT * FROM players WHERE id = ?", player_id)
    if row is None:
        raise KeyError(player_id)
    return row


def rename(player_id: str, name: str) -> None:
    clean = clean_name(name)
    if len(clean) < 2:
        raise error(422, "name", "Use at least two letters.")
    db.run("UPDATE players SET name = ? WHERE id = ?", clean, player_id)


def by_token(token: str | None) -> Player | None:
    return db.one("SELECT * FROM players WHERE token_hash = ?", _hash(token)) if token else None


def current(x_player_token: Annotated[str | None, Header()] = None) -> Player:
    player = by_token(x_player_token)
    if player is None:
        raise error(401, "no_player", "Start a session first.")
    return player


Current = Annotated[Player, Depends(current)]


def today() -> dt.date:
    return dt.datetime.now(INDIA).date()


def day_name(d: dt.date) -> str:
    return f"{d.day} {d:%B}"


def practised(player_id: str) -> None:
    db.run("INSERT OR IGNORE INTO days VALUES (?,?)", player_id, today().isoformat())


def me(player: Player) -> dict[str, Any]:
    days = {r["day"] for r in db.all("SELECT day FROM days WHERE player_id = ?", player["id"])}
    first = db.one("SELECT 1 AS x FROM runs WHERE player_id = ? AND mode = 'first' AND status = 'done'", player["id"])
    return {"id": player["id"], "name": player["name"], "practiceDays": len(days), "playedToday": today().isoformat() in days, "firstDone": bool(first)}
