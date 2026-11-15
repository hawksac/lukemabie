// Hardwood Scheduler: hands schedule.lp to clingo-wasm with a random seed and draws the
// answer set as a two-month calendar plus a box score. "Cut the mileage" adds a
// #minimize over flight miles and streams each cheaper schedule until the time limit.
const CLINGO_URL = "../garden-planner/vendor/clingo/index.web.js";
const MAX_SECONDS = 10;
const MINIMIZE = "\n#minimize { M,T,D : trip(T,D,M) }.\n";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const TEAMS = {
  njt: { name: "Turnpikes", city: "New Jersey", color: "#2b4bb3" },
  pit: { name: "Inclines", city: "Pittsburgh", color: "#c98c12" },
  car: { name: "Swamp Foxes", city: "Carolina", color: "#14837f" },
  ken: { name: "Thoroughbreds", city: "Kentucky", color: "#2f7d32" },
  ind: { name: "Speedways", city: "Indiana", color: "#d4462a" },
  den: { name: "Altitude", city: "Denver", color: "#7246b0" },
  san: { name: "Armadillos", city: "San Antonio", color: "#b8631a" },
  uta: { name: "Salt Flats", city: "Utah", color: "#8a5a34" }
};
const ORDER = ["njt", "pit", "car", "ken", "ind", "den", "san", "uta"];
const DIVISION = { njt: "East", pit: "East", car: "East", ken: "East", ind: "West", den: "West", san: "West", uta: "West" };
const DAYS = 61;
const TAGS = { 1: "Opening Night", 27: "Thanksgiving", 55: "Christmas", 61: "New Year's Eve" };
const abbr = (t) => t.toUpperCase();

let clingo = null, source = "", busy = false, stopFn = null;
let current = null, focus = "all", firstMiles = null;

async function getClingo() {
  if (!clingo) { const m = await import(CLINGO_URL); clingo = m.default ?? m; }
  return clingo;
}
function setStatus(html) { $("#status").innerHTML = html; }
function setBusy(on, opt = false) {
  busy = on;
  $("#new").disabled = on; $("#opt").disabled = on; $("#b2b").disabled = on;
  $("#stop").hidden = !opt;
}
const homeB2B = () => $("#b2b").checked;
function solverArgs(seed) {
  const a = [`--seed=${seed}`, "--rand-prob=10,20"];
  if (!homeB2B()) a.push("-c", "home_b2b=0");
  return a;
}

// ---------- reading the answer set ----------
function parse(atoms) {
  const games = [], trips = [];
  for (const a of atoms) {
    let m = /^on\((\w+),(\w+),(\d+),(\d+)\)$/.exec(a);
    if (m) { games.push({ home: m[1], away: m[2], day: +m[4] }); continue; }
    m = /^trip\((\w+),(\d+),(\d+)\)$/.exec(a);
    if (m) trips.push({ team: m[1], day: +m[2], miles: +m[3] });
  }
  games.sort((x, y) => x.day - y.day || x.home.localeCompare(y.home));
  const byTeam = {};
  for (const t of ORDER) byTeam[t] = { games: [], miles: 0, tripOn: {} };
  for (const g of games) {
    byTeam[g.home].games.push({ day: g.day, opp: g.away, home: true });
    byTeam[g.away].games.push({ day: g.day, opp: g.home, home: false });
  }
  for (const tr of trips) { byTeam[tr.team].miles += tr.miles; byTeam[tr.team].tripOn[tr.day] = tr.miles; }
  for (const t of ORDER) {
    const s = byTeam[t], gs = s.games;
    s.onDay = Object.fromEntries(gs.map((g) => [g.day, g]));
    s.b2b = 0; s.roadB2B = 0; s.b2bDays = new Set(); s.roadB2BDays = new Set();
    let road = 0, stand = 0; s.longRoad = 0; s.longStand = 0; s.longRest = 0;
    gs.forEach((g, i) => {
      if (g.home) { stand++; road = 0; } else { road++; stand = 0; }
      s.longRoad = Math.max(s.longRoad, road); s.longStand = Math.max(s.longStand, stand);
      const prev = gs[i - 1];
      if (prev) {
        s.longRest = Math.max(s.longRest, g.day - prev.day - 1);
        if (g.day === prev.day + 1) {
          s.b2b++; s.b2bDays.add(prev.day); s.b2bDays.add(g.day);
          if (!g.home || !prev.home) { s.roadB2B++; s.roadB2BDays.add(prev.day); s.roadB2BDays.add(g.day); }
        }
      }
    });
    s.homeN = gs.filter((g) => g.home).length;
  }
  const byDay = {};
  for (const g of games) (byDay[g.day] ||= []).push(g);
  const miles = ORDER.reduce((n, t) => n + byTeam[t].miles, 0);
  return { games, byTeam, byDay, miles };
}

// ---------- drawing ----------
function drawTeams() {
  const btn = (key, label, color, cls = "") =>
    `<button type="button" class="pennant ${cls}" data-team="${key}" aria-pressed="${focus === key}" style="--c:${color}"><span class="dot"></span>${label}</button>`;
  $("#teams").innerHTML = btn("all", "Whole league", "var(--ink)", "all") +
    ORDER.map((t) => btn(t, abbr(t), TEAMS[t].color)).join("");
  document.querySelectorAll(".pennant").forEach((b) => b.addEventListener("click", () => { focus = b.dataset.team; draw(); }));
}
function drawLegend() {
  const t = TEAMS[focus];
  $("#legend").innerHTML = focus === "all"
    ? `<span>Every game, visitors @ home. Pick a club to follow its season.</span>`
    : `<b style="color:${t.color}">${esc(t.city)} ${esc(t.name)}</b>` +
      `<span class="k"><span class="sw home"></span>Home</span>` +
      `<span class="k"><span class="sw road"></span>Road</span>` +
      `<span class="k"><span class="sw b2b"></span>Back-to-back</span>`;
}
function cell(day) {
  const s = current, tag = TAGS[day] ? `<span class="tag">${TAGS[day]}</span>` : "";
  const date = day <= 30 ? day : day - 30;
  const wd = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][(5 + day) % 7]; // Nov 1, 1975 was a Saturday
  const head = `<div class="n"><span><span class="wd">${wd} </span>${date}</span>${tag}</div>`;
  if (focus === "all") {
    const gs = s.byDay[day] || [];
    const body = gs.map((g) => `<div class="g">${abbr(g.away)} <span class="at">@</span> ${abbr(g.home)}</div>`).join("");
    return `<div class="cell${gs.length ? "" : " empty"}">${head}${body}</div>`;
  }
  const t = s.byTeam[focus], g = t.onDay[day];
  if (!g) return `<div class="cell empty">${head}</div>`;
  const fly = t.tripOn[day] ? `<small>&#9992; ${t.tripOn[day].toLocaleString()} mi</small>` : `<small>${g.home ? "Home" : "Road"}</small>`;
  const cls = ["cell", g.home ? "mine-home" : "mine-road"];
  if (t.b2bDays.has(day)) cls.push("b2b");
  if (t.roadB2BDays.has(day)) cls.push("road-b2b");
  return `<div class="${cls.join(" ")}">${head}<div class="mine">${g.home ? "vs" : "@"} ${abbr(g.opp)}${fly}</div></div>`;
}
function month(title, firstDay, len, startDow) {
  const dows = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => `<div class="dow">${d}</div>`).join("");
  let cells = "";
  for (let i = 0; i < startDow; i++) cells += `<div class="cell pad" aria-hidden="true"></div>`;
  for (let d = 0; d < len; d++) cells += cell(firstDay + d);
  const tail = (7 - ((startDow + len) % 7)) % 7;
  for (let i = 0; i < tail; i++) cells += `<div class="cell pad" aria-hidden="true"></div>`;
  return `<div class="month"><h3>${title}</h3><div class="grid">${dows}${cells}</div></div>`;
}
function drawTable() {
  const s = current;
  const row = (t) => {
    const x = s.byTeam[t];
    return `<tr><td><span class="club" style="color:${TEAMS[t].color}">${abbr(t)}</span> <span class="city">${esc(TEAMS[t].city)} ${esc(TEAMS[t].name)} · ${DIVISION[t]}</span></td>` +
      `<td>${x.homeN}&ndash;${x.games.length - x.homeN}</td><td>${x.b2b}</td>` +
      `<td class="${x.roadB2B ? "bad" : "good"}">${x.roadB2B}</td>` +
      `<td>${x.longRoad}</td><td>${x.longStand}</td><td>${x.longRest}</td><td>${x.miles.toLocaleString()}</td></tr>`;
  };
  const sum = (k) => ORDER.reduce((n, t) => n + s.byTeam[t][k], 0);
  $("#table").innerHTML =
    `<thead><tr><th>Club</th><th title="Home games, road games">Home&ndash;Road</th><th>Back-to-backs</th><th>Road B2Bs</th><th title="Most road games in a row">Longest trip</th><th title="Most home games in a row">Longest stand</th><th title="Most days off in a row">Longest rest</th><th>Miles</th></tr></thead>` +
    `<tbody>${ORDER.map(row).join("")}</tbody>` +
    `<tfoot><tr><td>League</td><td>${s.games.length} games</td><td>${sum("b2b")}</td><td class="${sum("roadB2B") ? "bad" : "good"}">${sum("roadB2B")}</td><td></td><td></td><td></td><td>${s.miles.toLocaleString()}</td></tr></tfoot>`;
  const r = sum("roadB2B");
  $("#boxnote").textContent = homeB2B()
    ? `Bylaw 3 is on, so all ${sum("b2b")} back-to-backs are two home nights. Trips and stands count games in a row; rest counts days.`
    : r ? `Bylaw 3 is off: ${r} back-to-back${r === 1 ? "" : "s"} now involve a road game, so somebody plays, packs and flies overnight.`
        : `Bylaw 3 is off, but this schedule happened to need no road back-to-backs. Try another.`;
}
function draw() {
  if (!current) return;
  $("#season").hidden = false; $("#boxscore").hidden = false;
  drawTeams(); drawLegend();
  // Nov 1, 1975 was a Saturday; Dec 1 a Monday.
  $("#months").innerHTML = month("November 1975", 1, 30, 6) + month("December 1975", 31, 31, 1);
  drawTable();
}

// ---------- solving ----------
function setHash(seed) {
  history.replaceState(null, "", `#s${seed}${homeB2B() ? "" : "-open"}`);
  $("#share").hidden = false;
}
async function draft(seed, quiet = false) {
  if (busy) return;
  setBusy(true);
  if (seed == null) seed = 1 + Math.floor(Math.random() * 999999);
  setStatus('<span class="pill busy">Working the phones</span><span class="hint">Booking arenas, calling the radio network.</span>');
  try {
    await getClingo();
    const t0 = performance.now();
    const res = await clingo.run(source, 1, solverArgs(seed));
    if (res.Result === "ERROR") throw new Error(res.Error);
    const w = res.Call?.[res.Call.length - 1]?.Witnesses?.[0];
    if (!w) { setStatus('<span class="pill err">No schedule</span><span class="hint">The bylaws can\'t all hold at once. Nobody plays this season.</span>'); return; }
    current = parse(w.Value); firstMiles = current.miles;
    draw(); if (!quiet) setHash(seed);
    const ms = Math.max(1, Math.round(performance.now() - t0));
    setStatus(`<span class="pill ok">All ten bylaws hold</span><span class="hint">Schedule No. ${seed}, drawn up in ${ms < 1000 ? ms + " ms" : (ms / 1000).toFixed(1) + " s"} · ${current.miles.toLocaleString()} league miles.</span>`);
  } catch (e) {
    setStatus(`<span class="pill err">Solver error</span><span class="hint">${esc(e && e.message || e)}</span>`);
  } finally { setBusy(false); }
}

async function cutMileage() {
  if (busy) return;
  setBusy(true, true);
  const seed = 1 + Math.floor(Math.random() * 999999);
  let n = 0, best = null, stopped = false, pending = null, resolveStop;
  const start = firstMiles;
  const stopP = new Promise((r) => (resolveStop = r));
  const t0 = performance.now();
  stopFn = () => { if (stopped) return; stopped = true; try { clingo.restart(); } catch (e) {} resolveStop({ stopped: true }); };
  const tick = setInterval(() => {
    setStatus(`<span class="pill busy">Rebooking flights</span><span class="hint">${best ? `${best.miles.toLocaleString()} miles` : "finding a first schedule"} · ${n} cheaper schedule${n === 1 ? "" : "s"} · ${((performance.now() - t0) / 1000).toFixed(1)} of ${MAX_SECONDS} s</span>`);
  }, 200);
  const timer = setTimeout(() => stopFn(), MAX_SECONDS * 1000);
  const onModel = (m) => {
    const atoms = Array.isArray(m) ? m : (m && (m.Value || m.value)) || [];
    n++; pending = atoms;
    requestAnimationFrame(() => { if (!pending) return; best = parse(pending); pending = null; current = best; draw(); });
  };
  let res;
  try {
    await getClingo();
    res = await Promise.race([clingo.run(source + MINIMIZE, 0, [...solverArgs(seed), "--opt-mode=opt"], onModel), stopP]);
  } catch (e) { res = { Result: "ERROR", Error: String(e && e.message || e) }; }
  clearTimeout(timer); clearInterval(tick);
  if (pending) { best = parse(pending); pending = null; }
  stopFn = null;
  setBusy(false);
  const secs = ((performance.now() - t0) / 1000).toFixed(1);
  if (res && res.Result === "ERROR" && !stopped) {
    setStatus(`<span class="pill err">Solver error</span><span class="hint">${esc(res.Error || "unknown")}</span>`);
    return;
  }
  if (!best) { setStatus('<span class="pill err">No schedule yet</span><span class="hint">Stopped before the first schedule came in.</span>'); return; }
  current = best; draw();
  if (/^#s\d/.test(location.hash)) history.replaceState(null, "", location.pathname);
  $("#share").hidden = true;
  const proven = !stopped && res && (res.Result === "OPTIMUM FOUND" || res.Models?.Optimum === "yes");
  const saved = start != null && start > best.miles ? ` That's ${(start - best.miles).toLocaleString()} fewer than the last draft.` : "";
  setStatus(proven
    ? `<span class="pill ok">Cheapest possible</span><span class="hint">${best.miles.toLocaleString()} league miles, and clingo proved nothing beats it (${secs} s).${saved}</span>`
    : `<span class="pill ok">${best.miles.toLocaleString()} miles</span><span class="hint">${n} cheaper schedules in ${secs} s.${saved} A longer search might find more.</span>`);
}

// ---------- code viewer ----------
function renderCode() {
  $("#code").innerHTML = source.split("\n").map((l) => {
    const c = l.indexOf("%");
    if (c < 0) return esc(l);
    return esc(l.slice(0, c)) + `<span class="c">${esc(l.slice(c))}</span>`;
  }).join("\n");
}

// ---------- events + boot ----------
$("#new").addEventListener("click", () => draft());
$("#opt").addEventListener("click", () => cutMileage());
$("#stop").addEventListener("click", () => stopFn && stopFn());
$("#b2b").addEventListener("change", () => draft());
$("#share").addEventListener("click", async () => {
  try { await navigator.clipboard.writeText(location.href); $("#share").textContent = "Copied"; }
  catch (e) { $("#share").textContent = "Copy the address bar"; }
  setTimeout(() => { $("#share").textContent = "Copy link"; }, 1600);
});

(async function boot() {
  try {
    const r = await fetch("schedule.lp");
    if (!r.ok) throw new Error("schedule.lp");
    source = await r.text();
  } catch (e) {
    setStatus('<span class="pill err">Rulebook missing</span><span class="hint">This page needs to be served over HTTP.</span>');
    return;
  }
  renderCode();
  try { await getClingo(); }
  catch (e) {
    setStatus('<span class="pill err">The solver is unavailable</span><span class="hint">The solver files didn\'t load. Check your connection and reload the page.</span>');
    return;
  }
  const m = /^#s(\d{1,7})(-open)?$/.exec(location.hash);
  if (m && m[2]) $("#b2b").checked = false;
  // On load, leave the address alone unless it already names a scale-model schedule
  // (the NBA section uses #TEAM links).
  draft(m ? +m[1] : null, !m);
})();
