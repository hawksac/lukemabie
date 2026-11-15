// The 2027-28 NBA season, as solved offline by nba/generate.py and checked by
// nba/check.py. Draws it as seven month calendars, a night's slate, and a box score.
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const DIVS = [["East", ["Atlantic", "Central", "Southeast"]], ["West", ["Northwest", "Pacific", "Southwest"]]];

let S = null, focus = "all", night = 1;

function dateOf(day) {
  const [y, m, d] = S.start.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d + day - 1));
}
const fmt = (day) => { const d = dateOf(day); return `${DOW[d.getUTCDay()]}, ${MONTHS[d.getUTCMonth()].slice(0, 3)} ${d.getUTCDate()}`; };

function miles(a, b) {
  if (a === b) return 0;
  const r = Math.PI / 180, A = S.teams[a], B = S.teams[b];
  const h = Math.sin((B.lat - A.lat) * r / 2) ** 2 + Math.cos(A.lat * r) * Math.cos(B.lat * r) * Math.sin((B.lon - A.lon) * r / 2) ** 2;
  return Math.round(3959 * 2 * Math.asin(Math.sqrt(h)));
}

function analyze() {
  const T = {};
  for (const t of Object.keys(S.teams)) T[t] = { games: [], onDay: {}, trip: {} };
  S.byDay = {};
  for (const g of S.games) {
    (S.byDay[g.day] ||= []).push(g);
    T[g.home].games.push({ day: g.day, opp: g.away, home: true, cup: g.cup });
    T[g.away].games.push({ day: g.day, opp: g.home, home: false, cup: g.cup });
  }
  for (const [t, x] of Object.entries(T)) {
    x.games.sort((a, b) => a.day - b.day);
    let at = t, road = 0, stand = 0;
    Object.assign(x, { miles: 0, b2b: 0, roadB2B: 0, longRoad: 0, longStand: 0, longRest: 0, b2bDays: new Set() });
    x.games.forEach((g, i) => {
      x.onDay[g.day] = g;
      const venue = g.home ? t : g.opp, m = miles(at, venue);
      if (m) { x.trip[g.day] = m; x.miles += m; }
      at = venue;
      if (g.home) { stand++; road = 0; } else { road++; stand = 0; }
      x.longRoad = Math.max(x.longRoad, road); x.longStand = Math.max(x.longStand, stand);
      const p = x.games[i - 1];
      if (p) {
        x.longRest = Math.max(x.longRest, g.day - p.day - 1);
        if (g.day === p.day + 1) { x.b2b++; x.b2bDays.add(p.day).add(g.day); if (!g.home || !p.home) x.roadB2B++; }
      }
    });
    x.miles += miles(at, t);   // everybody flies home after the final Sunday
    x.homeN = x.games.filter((g) => g.home).length;
  }
  S.T = T;
  S.sum = (k) => Object.values(T).reduce((n, x) => n + x[k], 0);
}

// ---------- drawing ----------
function drawScoreboard() {
  const nights = Object.keys(S.byDay).length;
  const cells = [["Games", S.games.length], ["Game nights", nights], ["Back-to-backs", S.sum("b2b")],
    ["Road B2Bs", S.sum("roadB2B")], ["Team miles", S.sum("miles").toLocaleString()]];
  $("#nba-board").innerHTML = cells.map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join("");
}
function drawPicker() {
  const btn = (t) => `<button type="button" class="pennant ${S.teams[t].conf === "East" ? "east" : "west"}" data-team="${t}" aria-pressed="${focus === t}" title="${esc(S.teams[t].city + " " + S.teams[t].name)}"><span class="dot"></span>${t}</button>`;
  const byDiv = (d) => Object.keys(S.teams).filter((t) => S.teams[t].div === d);
  $("#nba-teams").innerHTML =
    `<button type="button" class="pennant all" data-team="all" aria-pressed="${focus === "all"}"><span class="dot"></span>Whole league</button>` +
    DIVS.map(([conf, divs]) => `<div class="conf"><span class="conf-name">${conf}</span>${divs.map((d) =>
      `<div class="div-row"><span class="div-name">${d}</span>${byDiv(d).map(btn).join("")}</div>`).join("")}</div>`).join("");
  document.querySelectorAll("#nba-teams .pennant").forEach((b) => b.addEventListener("click", () => { focus = b.dataset.team; draw(); }));
}
function drawLegend() {
  if (focus === "all") {
    $("#nba-legend").innerHTML = `<span>The number is how many games that night. Pick a night to see its slate, or a team to follow its season.</span>`;
    return;
  }
  const t = S.teams[focus], x = S.T[focus];
  $("#nba-legend").innerHTML = `<b>${esc(t.city)} ${esc(t.name)}</b> <span>${x.homeN}&ndash;${x.games.length - x.homeN} home&ndash;road · ${x.b2b} back-to-backs, all at home · ${x.miles.toLocaleString()} miles</span>` +
    `<span class="k"><span class="sw home"></span>Home</span><span class="k"><span class="sw road"></span>Road</span>` +
    `<span class="k"><span class="sw b2b"></span>Back-to-back</span><span class="k"><span class="cupmark">Cup</span>NBA Cup</span>`;
}
function cell(day) {
  const tag = S.tags[day] ? `<span class="tag">${esc(S.tags[day])}</span>` : "";
  const d = dateOf(day);
  const head = `<div class="n"><span><span class="wd">${DOW[d.getUTCDay()]} </span>${d.getUTCDate()}</span>${tag}</div>`;
  if (focus === "all") {
    const n = (S.byDay[day] || []).length;
    if (!n) return `<div class="cell empty">${head}</div>`;
    const cup = S.cupNights.includes(day) ? " cupnight" : "";
    return `<button type="button" class="cell count${cup}${night === day ? " sel" : ""}" data-day="${day}" aria-label="${fmt(day)}: ${n} games">${head}<span class="num">${n}</span><span class="lbl">game${n === 1 ? "" : "s"}</span></button>`;
  }
  const x = S.T[focus], g = x.onDay[day];
  if (!g) return `<div class="cell empty">${head}</div>`;
  const cls = ["cell", g.home ? "mine-home" : "mine-road"];
  if (x.b2bDays.has(day)) cls.push("b2b");
  const sub = x.trip[day] ? `&#9992; ${x.trip[day].toLocaleString()} mi` : g.home ? "Home" : "Road";
  return `<div class="${cls.join(" ")}">${head}<div class="mine">${g.home ? "vs" : "@"} ${g.opp}${g.cup ? ' <span class="cupmark">Cup</span>' : ""}<small>${sub}</small></div></div>`;
}
function drawMonths() {
  const first = dateOf(1), last = dateOf(S.days);
  let html = "", y = first.getUTCFullYear(), m = first.getUTCMonth();
  const dayIndex = (dt) => Math.round((dt - first) / 864e5) + 1;
  while (y < last.getUTCFullYear() || (y === last.getUTCFullYear() && m <= last.getUTCMonth())) {
    const start = new Date(Date.UTC(y, m, 1)), len = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    let cells = DOW.map((d) => `<div class="dow">${d}</div>`).join("");
    for (let i = 0; i < start.getUTCDay(); i++) cells += `<div class="cell pad" aria-hidden="true"></div>`;
    for (let dd = 1; dd <= len; dd++) {
      const day = dayIndex(new Date(Date.UTC(y, m, dd)));
      cells += day >= 1 && day <= S.days ? cell(day) : `<div class="cell pad off" aria-hidden="true"><div class="n"><span>${dd}</span></div></div>`;
    }
    const tail = (7 - ((start.getUTCDay() + len) % 7)) % 7;
    for (let i = 0; i < tail; i++) cells += `<div class="cell pad" aria-hidden="true"></div>`;
    html += `<div class="month"><h3>${MONTHS[m]} ${y}</h3><div class="grid">${cells}</div></div>`;
    if (++m === 12) { m = 0; y++; }
  }
  $("#nba-months").innerHTML = html;
  document.querySelectorAll("#nba-months .cell.count").forEach((b) => b.addEventListener("click", () => { night = +b.dataset.day; draw(); $("#nba-slate").scrollIntoView({ block: "nearest", behavior: "smooth" }); }));
}
function drawSlate() {
  const el = $("#nba-slate");
  if (focus !== "all") { el.hidden = true; return; }
  el.hidden = false;
  const gs = (S.byDay[night] || []).slice().sort((a, b) => a.home.localeCompare(b.home));
  const tag = S.tags[night] ? ` · ${esc(S.tags[night])}` : S.cupNights.includes(night) ? " · NBA Cup night" : "";
  el.innerHTML = `<h3>${fmt(night)}, ${dateOf(night).getUTCFullYear()}${tag}</h3>` +
    `<ul>${gs.map((g) => `<li><span class="away">${esc(S.teams[g.away].city)} ${esc(S.teams[g.away].name)}</span> <span class="at">@</span> <span class="home">${esc(S.teams[g.home].city)} ${esc(S.teams[g.home].name)}</span>${g.cup ? ' <span class="cupmark">Cup</span>' : ""}</li>`).join("")}</ul>`;
}
function drawTable() {
  const row = (t) => {
    const x = S.T[t], tm = S.teams[t];
    return `<tr${focus === t ? ' class="sel"' : ""}><td><button type="button" class="linkish" data-team="${t}"><span class="club ${tm.conf === "East" ? "east" : "west"}">${t}</span> <span class="city">${esc(tm.city)} ${esc(tm.name)}</span></button></td>` +
      `<td>${x.homeN}&ndash;${x.games.length - x.homeN}</td><td>${x.b2b}</td><td class="${x.roadB2B ? "bad" : "good"}">${x.roadB2B}</td>` +
      `<td>${x.longRoad}</td><td>${x.longStand}</td><td>${x.longRest}</td><td>${x.miles.toLocaleString()}</td></tr>`;
  };
  const head = `<thead><tr><th>Team</th><th>Home&ndash;Road</th><th>Back-to-backs</th><th>Road B2Bs</th><th title="Most road games in a row">Longest trip</th><th title="Most home games in a row">Longest stand</th><th title="Most nights off in a row">Longest rest</th><th>Miles</th></tr></thead>`;
  const body = DIVS.flatMap(([, divs]) => divs).map((d) =>
    `<tr class="divhead"><th colspan="8">${d}</th></tr>` + Object.keys(S.teams).filter((t) => S.teams[t].div === d).map(row).join("")).join("");
  $("#nba-table").innerHTML = head + `<tbody>${body}</tbody>` +
    `<tfoot><tr><td>League</td><td>${S.games.length} games</td><td>${S.sum("b2b")}</td><td class="${S.sum("roadB2B") ? "bad" : "good"}">${S.sum("roadB2B")}</td><td></td><td></td><td></td><td>${S.sum("miles").toLocaleString()}</td></tr></tfoot>`;
  document.querySelectorAll("#nba-table .linkish").forEach((b) => b.addEventListener("click", () => { focus = b.dataset.team; draw(); $("#nba").scrollIntoView({ behavior: "smooth" }); }));
}
function drawCup() {
  $("#nba-cup").innerHTML = Object.entries(S.cupGroups).map(([name, ts]) =>
    `<div class="group"><h4>${esc(name)}</h4><ul>${ts.map((t) => `<li><b>${t}</b> ${esc(S.teams[t].name)}</li>`).join("")}</ul></div>`).join("");
}
function draw() {
  drawPicker(); drawLegend(); drawMonths(); drawSlate(); drawTable();
  if (!location.hash || /^#[A-Z]{3}$/.test(location.hash)) history.replaceState(null, "", focus === "all" ? location.pathname : `#${focus}`);
}

// ---------- code viewer ----------
const code = {};
async function showCode(file) {
  if (!(file in code)) code[file] = await fetch(file).then((r) => (r.ok ? r.text() : "% could not load " + file)).catch(() => "% could not load " + file);
  $("#nba-code").innerHTML = code[file].split("\n").map((l) => {
    const c = l.indexOf("%");
    return c < 0 ? esc(l) : esc(l.slice(0, c)) + `<span class="c">${esc(l.slice(c))}</span>`;
  }).join("\n");
  document.querySelectorAll("[data-file]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.file === file)));
}
document.querySelectorAll("[data-file]").forEach((b) => b.addEventListener("click", () => showCode(b.dataset.file)));
showCode("nba/dates.lp");

(async function boot() {
  try {
    const r = await fetch("schedule-2027-28.json");
    if (!r.ok) throw new Error(r.status);
    S = await r.json();
  } catch (e) {
    $("#nba-status").innerHTML = location.protocol === "file:"
      ? '<span class="pill err">Schedule missing</span><span class="hint">This page needs to be served over HTTP.</span>'
      : '<span class="pill err">Schedule missing</span><span class="hint">schedule-2027-28.json didn\'t load. Build it with nba/generate.py.</span>';
    return;
  }
  analyze();
  const m = /^#([A-Z]{3})$/.exec(location.hash);
  if (m && S.teams[m[1]]) focus = m[1];
  $("#nba-status").innerHTML = `<span class="pill ok">Every rule checked</span><span class="hint">Drafted, then repaired by clingo (seed ${S.seed}). clingo and a separate script each checked every rule over the whole season.</span>`;
  drawScoreboard(); drawCup(); draw();
})();
