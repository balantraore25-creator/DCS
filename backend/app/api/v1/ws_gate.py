import asyncio
from collections import defaultdict
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.db import db

router = APIRouter()
_clients: dict[str, set[WebSocket]] = defaultdict(set)


async def broadcast(flight_id: str, message: dict):
    dead = []
    for ws in _clients[flight_id]:
        try:
            await ws.send_json(message)
        except Exception:
            dead.append(ws)
    for ws in dead:
        _clients[flight_id].discard(ws)


@router.websocket("/ws/flights/{flight_id}")
async def ws_flight(ws: WebSocket, flight_id: str):
    await ws.accept()
    _clients[flight_id].add(ws)
    f = await db.flights.find_one({"_id": flight_id}, {"seat_map": 1})
    await ws.send_json({"type": "snapshot", "seat_map": (f or {}).get("seat_map", {})})
    try:
        while True:
            await ws.receive_text()  # keep-alive
    except WebSocketDisconnect:
        _clients[flight_id].discard(ws)


async def watch_seat_changes():
    """Change Stream MongoDB -> diffusion WebSocket (nécessite un replica set)."""
    pipeline = [{"$match": {"operationType": {"$in": ["update", "replace"]}}}]
    while True:
        try:
            async with db.flights.watch(pipeline, full_document="updateLookup") as stream:
                async for ev in stream:
                    doc = ev.get("fullDocument") or {}
                    await broadcast(doc.get("_id", ""), {"type": "snapshot", "seat_map": doc.get("seat_map", {})})
        except Exception as e:
            print("change stream error, retry in 3s:", e)
            await asyncio.sleep(3)
