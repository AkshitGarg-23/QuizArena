// Player phone: join with a name, answer questions, see your result after each one.

const params = new URLSearchParams(location.search);
const name = (params.get("name") || "").trim();
const code = (params.get("code") || "").trim().toUpperCase();
if (!name || !code) location.href = "/";

const ws = new WebSocket(socketUrl(`/ws/play/${code}?name=${encodeURIComponent(name)}`));
let myChoice = null; // what I picked for the current question
let myScore = 0;
let alive = true;    // false once knocked out of a tournament

ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);

  if (msg.type === "welcome") {
    myScore = msg.score;
    alive = msg.alive;
    $("hello").textContent = `You're in, ${msg.name}!`;
    // Refreshing the page mid-game rejoins with the same name and keeps the score.
    show(msg.state === "lobby" ? "waiting" : alive ? "loading" : "out");
  }

  else if (msg.type === "lobby") {
    myScore = 0;
    alive = true;
    $("player-count").textContent = msg.players.length;
    show("waiting");
  }

  else if (msg.type === "loading") {
    show("loading");
  }

  else if (msg.type === "question") {
    if (!alive) return show("out");
    myChoice = null;
    $("q-number").textContent = `${msg.number} / ${msg.total}`;
    $("q-text").textContent = msg.question;
    renderOptions($("q-options"), msg.options, pickAnswer);
    startTimer($("timer"), msg.time);
    show("question");
  }

  else if (msg.type === "reveal") {
    if (!alive) return; // spectators stay on the "out" screen
    const me = msg.leaderboard.find((p) => p.name === name);
    const rank = msg.leaderboard.indexOf(me) + 1;
    const gained = me.score - myScore;
    myScore = me.score;

    const correct = myChoice === msg.answer;
    $("result").textContent = correct ? "Correct!" : myChoice === null ? "Too slow!" : "Wrong!";
    $("result").className = `big ${correct ? "good" : "bad"}`;
    $("gained").textContent = `+${gained} points`;
    $("rank").textContent = `You're #${rank} with ${myScore} points`;

    alive = !msg.knocked_out.includes(name);
    $("knocked").textContent = alive ? "" : "You've been knocked out of the tournament!";
    show("reveal");
  }

  else if (msg.type === "game_over") {
    const rank = msg.leaderboard.findIndex((p) => p.name === name) + 1;
    $("final-rank").textContent = `#${rank}`;
    $("final-score").textContent = `${myScore} points`;
    renderLeaderboard($("final-board"), msg.leaderboard, name, 5);
    show("over");
  }

  else if (msg.type === "error") {
    $("error-msg").textContent = msg.message;
    show("error");
  }
};

ws.onclose = () => {
  if ($("error").classList.contains("hidden")) {
    $("error-msg").textContent = "Connection lost. Tap 'Try again' to rejoin. Your score is saved.";
    show("error");
  }
};

function pickAnswer(choice) {
  myChoice = choice;
  ws.send(JSON.stringify({ type: "answer", choice }));
  show("answered");
}
