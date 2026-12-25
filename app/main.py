"""QuizArena server: serves the web pages, a small REST API and the WebSocket endpoints."""
import asyncio
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError

from app.database import hall_of_fame, init_db
from app.game import create_room, rooms

load_dotenv()  # reads GEMINI_API_KEY from the .env file

STATIC = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="QuizArena")
app.mount("/static", StaticFiles(directory=STATIC), name="static")
init_db()


class GameSettings(BaseModel):
    topic: str = Field("General Knowledge", min_length=1, max_length=60)
    count: int = Field(8, ge=3, le=20)
    mode: Literal["classic", "tournament"] = "classic"


# ---------- pages ----------

@app.get("/")
def home_page():
    return FileResponse(STATIC / "index.html")


@app.get("/host")
def host_page():
    return FileResponse(STATIC / "host.html")


@app.get("/play")
def play_page():
    return FileResponse(STATIC / "play.html")


# ---------- REST API ----------

@app.post("/api/rooms")
def new_room():
    return {"code": create_room().code}


@app.get("/api/leaderboard")
def leaderboard():
    return hall_of_fame()


# ---------- WebSockets ----------

@app.websocket("/ws/host/{code}")
async def host_socket(ws: WebSocket, code: str):
    await ws.accept()
    room = rooms.get(code)
    if not room or room.host:
        await ws.send_json({"type": "error", "message": "Room not found or it already has a host."})
        return await ws.close()

    room.host = ws
    await room.send_lobby()
    try:
        while True:
            message = await ws.receive_json()
            if message.get("type") == "start":
                try:
                    settings = GameSettings(**message.get("settings", {}))
                except ValidationError:
                    await ws.send_json({"type": "error", "message": "Invalid game settings."})
                    continue
                # Run the game in the background so this loop keeps listening.
                room.task = asyncio.create_task(room.start(settings.topic, settings.count, settings.mode))
            elif message.get("type") == "play_again":
                room.reset()
                await room.send_lobby()
    except WebSocketDisconnect:
        pass
    finally:
        await room.close()


@app.websocket("/ws/play/{code}")
async def player_socket(ws: WebSocket, code: str, name: str = ""):
    await ws.accept()
    room = rooms.get(code.upper())
    name = name.strip()[:20]
    error = room.can_join(name) if room else "Room not found. Check the code!"
    if error:
        await ws.send_json({"type": "error", "message": error})
        return await ws.close()

    player = room.join(name, ws)
    await ws.send_json({"type": "welcome", "name": name, "state": room.state,
                        "score": player.score, "alive": player.alive})
    await room.send_lobby()
    try:
        while True:
            message = await ws.receive_json()
            if message.get("type") == "answer":
                await room.record_answer(name, message.get("choice"))
    except WebSocketDisconnect:
        pass
    finally:
        await room.leave(name)
