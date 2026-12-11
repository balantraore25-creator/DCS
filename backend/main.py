import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1 import checkin, ws_gate
from app.services.seat_lock import purge_expired_locks
from app.db import db


async def _lock_janitor():
    while True:
        await asyncio.sleep(15)
        try:
            await purge_expired_locks(db)
        except Exception as e:
            print("janitor error:", e)


@asynccontextmanager
async def lifespan(app: FastAPI):
    tasks = [asyncio.create_task(ws_gate.watch_seat_changes()), asyncio.create_task(_lock_janitor())]
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="DCS Acceptance Module", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://localhost:3000"],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(checkin.router, prefix="/api/v1")
app.include_router(ws_gate.router)


@app.get("/health")
async def health():
    return {"ok": True}
