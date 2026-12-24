"""The live connection of a duel. The first message carries the token, so it never stands in an address or a log."""

from __future__ import annotations

import asyncio
import contextlib
from collections import defaultdict

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from chanakya import players
from chanakya.play import duels

router = APIRouter()
_open: dict[str, set[tuple[str, WebSocket]]] = defaultdict(set)


async def _send(side: str, ws: WebSocket, d: duels.Duel) -> None:
    with contextlib.suppress(Exception):
        await asyncio.wait_for(ws.send_json(duels.view(d, side)), 2)


async def _tell(d: duels.Duel) -> None:
    await asyncio.gather(*[_send(side, ws, d) for side, ws in list(_open.get(d["code"], ()))])


duels.listeners.append(_tell)


@router.websocket("/ws/duels/{code}")
async def duel(ws: WebSocket, code: str) -> None:
    await ws.accept()
    entry = None
    try:
        hello = await asyncio.wait_for(ws.receive_json(), 5)
        player = players.by_token(hello.get("token"))
        d = duels.find(code)
        side = duels.seat_of(d, player["id"]) if player else None
        if side is None:
            await ws.close(4403)
            return
        entry = (side, ws)
        _open[d["code"]].add(entry)
        duels.touch(d, side)
        await _tell(d)
        while True:
            await ws.receive_json()
            duels.touch(d, side)
    except (WebSocketDisconnect, TimeoutError, HTTPException, ValueError, AttributeError):
        with contextlib.suppress(Exception):
            await ws.close()
    finally:
        if entry:
            _open[code.upper().strip()].discard(entry)
