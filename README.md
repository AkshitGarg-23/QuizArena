# QuizArena 🏆

**🔗 Live demo: https://quizarena-6rt2.onrender.com** (free hosting: the first load after a quiet period can take up to a minute while the server wakes up)

**AI-powered multiplayer quiz battles for the workplace.** One person hosts on a laptop or TV, everyone else joins from their phone's browser by scanning a QR code. Gemini writes fresh questions on any topic the team picks, so no two games are the same.

Works for a **small team** (classic mode) and for the **whole office** (tournament mode, where the bottom half is knocked out after every question until one champion is left).

---

## Features

- **Join from any phone.** No app, no sign-up. Scan the QR code or type a 4-letter room code.
- **AI-generated questions.** Type any topic ("Cricket", "90s Bollywood", "Python") and Gemini creates the quiz. A built-in question bank is used if there is no API key or Gemini fails.
- **Real-time play over WebSockets.** Questions, timers and leaderboards update instantly on every screen.
- **Speed scoring.** Correct answers earn 500 points plus up to 500 bonus points for answering quickly.
- **Two game modes.**
  - *Classic*: everyone plays every question, highest score wins.
  - *Tournament*: after each question the lower-scoring half is knocked out (ties stay in). With 64 players, a champion is found in about 6 questions.
- **Reconnect support.** If a phone drops, rejoining with the same name keeps the score.
- **Hall of Fame.** Finished games are saved in SQLite, and the home page shows all-time top players.
- **Server-authoritative.** The server keeps the correct answers, the timer and the scores, so players can't cheat from the browser.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, FastAPI, WebSockets (asyncio) |
| Validation | Pydantic |
| Database | SQLite + SQLAlchemy |
| AI | Google Gemini API (`google-genai`) |
| Frontend | Plain HTML, CSS and JavaScript (no framework, no build step) |
| QR codes | qrcode.js (CDN) |
| Tests | pytest + FastAPI TestClient |
| Deployment | Docker, Render |

## Project structure

```
QuizArena/
├── app/
│   ├── main.py        # FastAPI app: page routes, REST API, WebSocket endpoints
│   ├── game.py        # Room & Player classes, scoring, knockout, question loop
│   ├── questions.py   # Gemini question generation + fallback question bank
│   └── database.py    # SQLAlchemy models, save results, Hall of Fame query
├── static/
│   ├── index.html     # Home: join a game, host a game, Hall of Fame
│   ├── host.html/.js  # Big screen: code, QR, questions, leaderboard
│   ├── play.html/.js  # Phone: answer buttons and personal results
│   ├── common.js      # Shared helpers (screens, options, leaderboard, timer)
│   └── style.css
├── tests/test_game.py # Unit tests + a full game played over WebSockets
├── docs/              # Project guide and interview Q&A (PDF)
├── Dockerfile
└── requirements.txt
```

## How it works

```
 Host (laptop/TV)                Server (FastAPI)                 Players (phones)
 ────────────────                ────────────────                 ────────────────
 POST /api/rooms   ───────────▶  create room "ABCD"
 WS /ws/host/ABCD  ◀──────────▶  room.host = socket
                                                    ◀──────────▶  WS /ws/play/ABCD?name=...
                                 "lobby" (player list)  ───────▶  everyone
 "start" {topic, count, mode} ─▶ Gemini → questions
                                 "question" (no answer!) ──────▶  everyone
                                                    ◀──────────   "answer" {choice}
                                 wait until all answered or 15 s
                                 score, knockout (tournament)
                                 "reveal" + leaderboard ───────▶  everyone
                                 ... repeat ...
                                 save to SQLite, "game_over" ──▶  everyone
```

Every message is a small JSON object with a `type` field:

| Direction | Types |
|---|---|
| Server → clients | `welcome`, `lobby`, `loading`, `question`, `answered` (host only), `reveal`, `game_over`, `error` |
| Clients → server | `start`, `play_again` (host), `answer` (player) |

## Running locally

```bash
# 1. Create a virtual environment and install dependencies
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 2. Add your Gemini key (optional, the built-in questions are used without it)
copy .env.example .env          # then edit .env and paste your key

# 3. Start the server, reachable from other devices on your Wi-Fi
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

- On your laptop, open `http://localhost:8000` and click **Create a room**.
- **For phones to join**, open the host page using your laptop's Wi-Fi IP instead of localhost (find it with `ipconfig`, for example `http://192.168.1.5:8000`). The QR code uses whatever address the host page was opened with.
- Phones must be on the same Wi-Fi network. If Windows Firewall asks, allow Python on private networks.

## Running the tests

```bash
pytest -q
```

The tests cover scoring, the knockout rule (including ties), joining an unknown room, and a **complete game** played through real WebSocket connections.

## Deploying to Render

1. Push the project to GitHub.
2. On Render, create a **Web Service** from the repo and choose **Docker** as the runtime.
3. Add the `GEMINI_API_KEY` environment variable.
4. Deploy. Render gives you an `https://...onrender.com` URL that anyone can open, and the app switches to secure `wss://` WebSockets automatically.

> Note: on Render's free plan the SQLite file is reset when the service restarts. For a permanent Hall of Fame, set `DATABASE_URL` to a hosted PostgreSQL database.

## Possible improvements

- Redis to share room state so the server can run as several instances
- Automatic reconnect in the browser (right now you tap "Try again")
- Team mode (departments compete against each other)
- Host-uploaded question packs, and a "report a bad AI question" button
- Player accounts instead of name-based identity for the Hall of Fame
