// Small helpers shared by every page.

const $ = (id) => document.getElementById(id);

// Each page is split into <section class="screen"> blocks. Show one, hide the rest.
function show(screenId) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("hidden", s.id !== screenId));
}

// Build a ws:// (or wss:// on https) URL pointing at the same server that served this page.
function socketUrl(path) {
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  return `${protocol}://${location.host}${path}`;
}

// Draw the four coloured answer tiles. onPick is optional (the host screen is not clickable).
function renderOptions(container, options, onPick) {
  container.innerHTML = "";
  options.forEach((text, i) => {
    const button = document.createElement("button");
    button.className = `option opt-${i}`;
    button.textContent = `${"ABCD"[i]}. ${text}`; // textContent keeps player/AI text safe from HTML injection
    if (onPick) button.onclick = () => onPick(i);
    else button.disabled = true;
    container.appendChild(button);
  });
}

// Fill an <ol> with leaderboard rows, highlighting one player's name.
function renderLeaderboard(list, rows, highlight = null, limit = 10) {
  list.innerHTML = "";
  rows.slice(0, limit).forEach((row) => {
    const li = document.createElement("li");
    const name = document.createElement("span");
    const score = document.createElement("b");
    name.textContent = row.name + (row.alive === false ? " (out)" : "");
    score.textContent = row.score;
    if (row.name === highlight) li.classList.add("me");
    li.append(name, score);
    list.appendChild(li);
  });
}

// Visual countdown only. The server is the real timekeeper.
let timerId;
function startTimer(element, seconds) {
  clearInterval(timerId);
  let left = seconds;
  element.textContent = left;
  timerId = setInterval(() => {
    left -= 1;
    element.textContent = Math.max(left, 0);
    if (left <= 0) clearInterval(timerId);
  }, 1000);
}
