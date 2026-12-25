// Host screen: shows the room code, starts the game and displays questions + leaderboard.

const code = new URLSearchParams(location.search).get("code");
const ws = new WebSocket(socketUrl(`/ws/host/${code}`));
const joinUrl = `${location.origin}/?code=${code}`;
let currentQuestion = null; // remembered so the reveal screen can show it again

$("room-code").textContent = code;
$("join-url").textContent = joinUrl;
new QRCode($("qr"), { text: joinUrl, width: 180, height: 180 });

ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);

  if (msg.type === "lobby") {
    $("player-count").textContent = msg.players.length;
    $("players").innerHTML = "";
    msg.players.forEach((name) => {
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = name;
      $("players").appendChild(chip);
    });
    $("start-btn").disabled = msg.players.length === 0;
    show("lobby");
  }

  else if (msg.type === "loading") {
    $("loading-topic").textContent = msg.topic;
    show("loading");
  }

  else if (msg.type === "question") {
    currentQuestion = msg;
    $("q-number").textContent = `${msg.number} / ${msg.total}`;
    $("answered").textContent = `0 / ${msg.players}`;
    $("q-text").textContent = msg.question;
    renderOptions($("q-options"), msg.options);
    startTimer($("timer"), msg.time);
    show("question");
  }

  else if (msg.type === "answered") {
    $("answered").textContent = `${msg.count} / ${currentQuestion.players}`;
  }

  else if (msg.type === "reveal") {
    $("r-text").textContent = currentQuestion.question;
    renderOptions($("r-options"), currentQuestion.options);
    // Fade out the wrong options so the correct one stands out.
    $("r-options").querySelectorAll(".option").forEach((b, i) => b.classList.toggle("dim", i !== msg.answer));
    $("knocked").textContent = msg.knocked_out.length ? `Knocked out: ${msg.knocked_out.join(", ")}` : "";
    renderLeaderboard($("r-board"), msg.leaderboard);
    show("reveal");
  }

  else if (msg.type === "game_over") {
    $("winner").textContent = msg.leaderboard.length ? msg.leaderboard[0].name : "Nobody";
    renderLeaderboard($("final-board"), msg.leaderboard);
    show("over");
  }

  else if (msg.type === "error") {
    $("error-msg").textContent = msg.message;
    show("error");
  }
};

ws.onclose = () => {
  if ($("error").classList.contains("hidden")) {
    $("error-msg").textContent = "Connection to the server was lost.";
    show("error");
  }
};

$("start-btn").onclick = () => {
  ws.send(JSON.stringify({
    type: "start",
    settings: {
      topic: $("topic").value.trim() || "General Knowledge",
      count: Number($("count").value),
      mode: $("mode").value,
    },
  }));
};

$("again-btn").onclick = () => ws.send(JSON.stringify({ type: "play_again" }));
