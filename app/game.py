"""Game logic: rooms, players, scoring, tournament knockouts and the question loop."""
import asyncio
import random
import string
import time

from app.database import save_game
from app.questions import get_questions

QUESTION_TIME = 15  # seconds players get to answer
REVEAL_TIME = 6     # seconds to show the answer and leaderboard

rooms = {}  # room code -> Room (all live games are kept in memory)


def points(correct, seconds_taken):
    """A correct answer earns 500 points plus up to 500 more for answering fast."""
    if not correct:
        return 0
    time_left = max(0, QUESTION_TIME - seconds_taken)
    return 500 + round(500 * time_left / QUESTION_TIME)


def knockout(alive_players):
    """Tournament rule: after each question the lower-scoring half is knocked out.
    Players tied with the last safe spot stay in, so ties are always fair."""
    ranked = sorted(alive_players, key=lambda p: p.score, reverse=True)
    keep = (len(ranked) + 1) // 2
    cutoff = ranked[keep - 1].score if ranked else 0
    out = [p for p in ranked if p.score < cutoff]
    for p in out:
        p.alive = False
    return [p.name for p in out]


def create_room():
    while True:
        code = "".join(random.choices(string.ascii_uppercase, k=4))
        if code not in rooms:
            rooms[code] = Room(code)
            return rooms[code]


class Player:
    def __init__(self, name, ws):
        self.name = name
        self.ws = ws        # None while the player is disconnected
        self.score = 0
        self.alive = True   # False once knocked out of a tournament


class Room:
    def __init__(self, code):
        self.code = code
        self.host = None
        self.players = {}       # name -> Player
        self.state = "lobby"    # lobby -> playing -> finished
        self.topic = ""
        self.mode = "classic"   # "classic" or "tournament"
        self.questions = []
        self.answers = {}       # name -> (choice, seconds taken) for the current question
        self.question_start = 0
        self.all_answered = asyncio.Event()
        self.task = None

    # ---------- sending messages ----------

    async def send(self, ws, message):
        try:
            await ws.send_json(message)
        except Exception:
            pass  # that connection dropped; its own handler will clean up

    async def broadcast(self, message):
        sockets = [p.ws for p in self.players.values() if p.ws]
        if self.host:
            sockets.append(self.host)
        await asyncio.gather(*(self.send(ws, message) for ws in sockets))

    async def send_lobby(self):
        if self.state == "lobby":
            await self.broadcast({"type": "lobby", "players": list(self.players)})

    def leaderboard(self):
        ranked = sorted(self.players.values(), key=lambda p: p.score, reverse=True)
        return [{"name": p.name, "score": p.score, "alive": p.alive} for p in ranked]

    def active_players(self):
        return [p for p in self.players.values() if p.alive and p.ws]

    # ---------- players joining and leaving ----------

    def can_join(self, name):
        """Returns an error message, or None if the player may join."""
        if not name:
            return "Please enter a name."
        player = self.players.get(name)
        if player and player.ws:
            return "That name is already taken in this room."
        if not player and self.state != "lobby":
            return "This game has already started."
        return None

    def join(self, name, ws):
        player = self.players.get(name)
        if player:
            player.ws = ws  # a reconnecting player keeps their score
        else:
            player = self.players[name] = Player(name, ws)
        return player

    async def leave(self, name):
        player = self.players.get(name)
        if not player:
            return
        if self.state == "lobby":
            del self.players[name]
        else:
            player.ws = None  # keep their score so they can rejoin with the same name
            self.check_all_answered()
        await self.send_lobby()

    async def close(self):
        """The host left: stop the game and tell everyone."""
        if self.task:
            self.task.cancel()
        self.host = None
        await self.broadcast({"type": "error", "message": "The host has ended the game."})
        rooms.pop(self.code, None)

    # ---------- playing ----------

    async def record_answer(self, name, choice):
        player = self.players[name]
        if self.state != "playing" or not player.alive or name in self.answers:
            return
        if not isinstance(choice, int) or not 0 <= choice <= 3:
            return
        self.answers[name] = (choice, time.time() - self.question_start)
        if self.host:
            await self.send(self.host, {"type": "answered", "count": len(self.answers)})
        self.check_all_answered()

    def check_all_answered(self):
        """End the question early once every active player has answered."""
        if len(self.answers) >= len(self.active_players()):
            self.all_answered.set()

    async def start(self, topic, count, mode):
        if self.state != "lobby" or not self.players:
            return
        self.state, self.topic, self.mode = "playing", topic, mode
        await self.broadcast({"type": "loading", "topic": topic})
        self.questions = await get_questions(topic, count)
        await self.run()

    async def run(self):
        for number, q in enumerate(self.questions, start=1):
            self.answers = {}
            self.all_answered.clear()
            self.question_start = time.time()
            await self.broadcast({
                "type": "question", "number": number, "total": len(self.questions),
                "question": q["question"], "options": q["options"],
                "time": QUESTION_TIME, "players": len(self.active_players()),
            })

            # Wait until everyone answers or the time runs out, whichever is first.
            try:
                await asyncio.wait_for(self.all_answered.wait(), QUESTION_TIME)
            except asyncio.TimeoutError:
                pass

            for name, (choice, seconds) in self.answers.items():
                self.players[name].score += points(choice == q["answer"], seconds)

            knocked_out = []
            if self.mode == "tournament":
                knocked_out = knockout([p for p in self.players.values() if p.alive])

            await self.broadcast({
                "type": "reveal", "answer": q["answer"],
                "knocked_out": knocked_out, "leaderboard": self.leaderboard(),
            })
            await asyncio.sleep(REVEAL_TIME)

            if self.mode == "tournament" and sum(p.alive for p in self.players.values()) <= 1:
                break  # we have a champion

        self.state = "finished"
        board = self.leaderboard()
        try:
            save_game(self.code, self.topic, self.mode, board)
        except Exception as error:
            print("Could not save game results:", error)  # never let a DB problem stop the game
        await self.broadcast({"type": "game_over", "leaderboard": board})

    def reset(self):
        """Play again with the same people: drop disconnected players, zero the scores."""
        if self.state != "finished":
            return
        self.state = "lobby"
        self.players = {name: p for name, p in self.players.items() if p.ws}
        for p in self.players.values():
            p.score, p.alive = 0, True
