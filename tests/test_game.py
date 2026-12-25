import pytest
from fastapi.testclient import TestClient

from app import game
from app.game import Player, knockout, points
from app.main import app


@pytest.fixture
def client():
    # "with" runs every connection on one shared event loop, like the real server.
    with TestClient(app) as c:
        yield c


# ---------- scoring and tournament rules ----------

def test_wrong_answer_scores_zero():
    assert points(False, 1) == 0


def test_faster_correct_answer_scores_more():
    assert points(True, 0) == 1000
    assert points(True, game.QUESTION_TIME) == 500
    assert points(True, 2) > points(True, 10)


def make_players(scores):
    players = []
    for i, score in enumerate(scores):
        p = Player(f"p{i}", ws=None)
        p.score = score
        players.append(p)
    return players


def test_knockout_removes_bottom_half():
    players = make_players([900, 700, 300, 100])
    assert knockout(players) == ["p2", "p3"]
    assert [p.alive for p in players] == [True, True, False, False]


def test_knockout_keeps_ties():
    players = make_players([500, 500, 500, 500])
    assert knockout(players) == []  # nobody is knocked out on a full tie


# ---------- WebSocket flow ----------

def test_join_unknown_room_gives_error(client):
    with client.websocket_connect("/ws/play/ZZZZ?name=Akshit") as ws:
        assert ws.receive_json()["type"] == "error"


def test_full_game(client, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)  # use the built-in questions
    monkeypatch.setattr(game, "REVEAL_TIME", 0)           # don't wait between questions

    code = client.post("/api/rooms").json()["code"]
    with client.websocket_connect(f"/ws/host/{code}") as host, \
         client.websocket_connect(f"/ws/play/{code}?name=Akshit") as player:
        assert host.receive_json() == {"type": "lobby", "players": []}
        assert player.receive_json()["type"] == "welcome"
        assert player.receive_json() == {"type": "lobby", "players": ["Akshit"]}
        assert host.receive_json() == {"type": "lobby", "players": ["Akshit"]}

        host.send_json({"type": "start", "settings": {"topic": "Tech", "count": 3}})
        assert player.receive_json()["type"] == "loading"

        for _ in range(3):
            question = player.receive_json()
            assert question["type"] == "question"
            player.send_json({"type": "answer", "choice": 0})
            assert player.receive_json()["type"] == "reveal"

        final = player.receive_json()
        assert final["type"] == "game_over"
        assert final["leaderboard"][0]["name"] == "Akshit"

    # The finished game was saved, so the player now appears in the Hall of Fame.
    assert client.get("/api/leaderboard").json()[0]["name"] == "Akshit"
