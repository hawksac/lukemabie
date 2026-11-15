"""Repair a complete season until every bylaw holds, one stretch at a time.

    python3 repair.py in.json out.json [--seed 1] [--minutes 60]

This is large-neighborhood search. Each round picks a broken rule somewhere in
the season, frees the games on a stretch of two to five weeks around it, holds
everything else fixed, and asks clingo (repair.lp) to re-date the freed games
so as few rules as possible are broken. A round is kept only if the season
gets no worse, and the season is complete the whole time, so there are no
dead ends. It stops when nothing is broken.
"""
import argparse
import json
import pathlib
import random
import sys
import time
from collections import Counter, defaultdict

import clingo

import league

HERE = pathlib.Path(__file__).parent
SPECIAL = {1, league.DAYS, league.CHRISTMAS, league.MLK}
WEIGHT = {"b2b": 3}


def problems(games, house=True):
    """Every broken rule as (kind, night, teams involved). Mirrors repair.lp and check.py."""
    D = league.DAYS
    side = {}
    per_night = Counter()
    meets = defaultdict(list)
    for h, a, d in games:
        side[h, d], side[a, d] = "H", "A"
        per_night[d] += 1
        meets[frozenset((h, a))].append(d)
    out = []
    brk = {d for d, why in league.DARK.items() if why == "All-Star break"}
    blocked = set(league.DARK) | set(league.CUP_KO)
    for t in (x.lower() for x in league.TEAMS):
        p = [None] + [side.get((t, d)) for d in range(1, D + 1)] + [None] * 20
        for d in range(1, D + 1):
            if house and d < D and p[d] and p[d + 1] and "A" in (p[d], p[d + 1]):
                out.append(("b2b", d, (t,)))
            if d + 2 <= D and p[d] and p[d + 1] and p[d + 2]:
                out.append(("t3", d, (t,)))
            if d + 4 <= D and sum(1 for k in range(5) if p[d + k]) >= 4:
                out.append(("f45", d, (t,)))
            if d + 15 <= D:
                if not any(p[d + k] == "H" for k in range(16)):
                    out.append(("noh", d, (t,)))
                if not any(p[d + k] == "A" for k in range(16)):
                    out.append(("noa", d, (t,)))
            if d + 4 <= D and not any(d - 1 <= e <= d + 5 for e in brk) and not any(p[d + k] for k in range(5)):
                out.append(("rest", d, (t,)))
    for pair, ds in meets.items():
        ds.sort()
        for a, b in zip(ds, ds[1:]):
            if b - a < 5:
                out.append(("rem", a, tuple(pair)))
    for d in range(2, D + 1):
        if d not in blocked and per_night[d] < 4:
            out.append(("slate", d, ()))
    return out


def score(probs):
    return sum(WEIGHT.get(p[0], 1) for p in probs)


def solve_window(facts, rules, games, cup, first, last, seed, seconds, house, teams=None):
    fixed, free = [], Counter()
    for h, a, d in games:
        if first <= d <= last and (h, a, d) not in cup and d not in SPECIAL and d not in league.CUP_NIGHTS \
                and (teams is None or h in teams or a in teams):
            free[h, a] += 1
        else:
            fixed.append((h, a, d))
    fixed_set = set(fixed)
    # No rule looks more than 16 nights past the stretch, so farther games can stay out.
    near = [g for g in fixed if first - 16 <= g[2] <= last + 16]
    prog = facts + "".join(f"fixed({h},{a},{d})." for h, a, d in near) + \
        "".join(f"free({h},{a},{n})." for (h, a), n in free.items()) + \
        "".join(f"cur({h},{a},{d})." for h, a, d in games if (h, a, d) not in fixed_set) + \
        "\n" + rules
    if not house:
        prog = prog.replace("bad(3,b2b", "% bad(3,b2b")
    ctl = clingo.Control(["0", f"--seed={seed}", "--heuristic=Domain", "--rand-prob=10,20",
                          "-c", f"first={first}", "-c", f"last={last}"])
    ctl.add("base", [], prog)
    ctl.ground([("base", [])])
    best = [None]

    def on_model(m):
        best[0] = [tuple(int(x) if x.isdigit() else x for x in str(s)[3:-1].split(",")) for s in m.symbols(shown=True)]
        if m.cost and m.cost[0] == 0:
            return False
    t = time.time()
    with ctl.solve(async_=True, on_model=on_model) as h:
        while not h.wait(0.25):
            if time.time() - t > seconds:
                h.cancel()
                break
    if best[0] is None:
        return None
    # clingo only saw the games near the stretch; the rest come back unchanged.
    return [g for g in fixed if not first - 16 <= g[2] <= last + 16] + best[0]


def repair(games, cup, seed=1, minutes=60, house=True, log=sys.stderr, checkpoint=None):
    """checkpoint(games) is called every ten rounds with the best season so far."""
    facts = league.facts()
    rules = (HERE / "repair.lp").read_text()
    rng = random.Random(seed)
    games = sorted(games, key=lambda g: (g[2], g[0], g[1]))
    cur = score(problems(games, house))
    t0 = time.time()
    rounds, stalled = 0, 0
    print(f"repair: starting with {len(problems(games, house))} broken rules (score {cur})", file=log)
    while True:
        probs = problems(games, house)
        if not probs:
            print(f"repair: every rule holds after {rounds} rounds, {time.time() - t0:.0f} s", file=log)
            return games
        if time.time() - t0 > minutes * 60:
            print(f"repair: {len(probs)} broken rules left when time ran out", file=log)
            return games
        rounds += 1
        # Favor the house rule some of the time; otherwise any broken rule.
        b2b = [p for p in probs if p[0] == "b2b"]
        _, d, who = rng.choice(b2b if b2b and rng.random() < 0.4 else probs)
        # Two kinds of move. Most rounds free every game in a stretch of a few
        # weeks. Some free just a few teams' games over two or three months, so
        # a team's calendar can shift further than one stretch allows.
        # When rounds stop helping, both kinds look wider and longer.
        wide = stalled >= 15
        teams = None
        if who and rng.random() < 0.35:
            teams = set(who) | set(rng.sample([t.lower() for t in league.TEAMS], 2 if wide else 1))
            width = rng.choice((56, 70, 84))
        else:
            width = rng.choice((28, 35, 42, 49) if wide else (14, 21, 28, 35))
        first = max(1, min(league.DAYS - width + 1, d - rng.randrange(width)))
        last = first + width - 1
        new = solve_window(facts, rules, games, cup, first, last, rng.randrange(1 << 30), 20 if wide else 8, house, teams)
        stalled += 1
        if new is not None:
            new = sorted(new, key=lambda g: (g[2], g[0], g[1]))
            s = score(problems(new, house))
            if s < cur:
                stalled = 0
            if s <= cur:
                games, cur = new, s
        if rounds % 10 == 0:
            kinds = Counter(p[0] for p in problems(games, house))
            print(f"round {rounds} ({time.time() - t0:.0f} s): score {cur} {dict(kinds)}", file=log, flush=True)
            if checkpoint:
                checkpoint(games)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--open", action="store_true", help="allow road back-to-backs")
    a = ap.parse_args()
    s = json.loads(pathlib.Path(a.inp).read_text())
    games = [(g["home"].lower(), g["away"].lower(), g["day"]) for g in s["games"]]
    cup = {(g["home"].lower(), g["away"].lower(), g["day"]) for g in s["games"] if g.get("cup")}
    s["homeBackToBacksOnly"] = not a.open

    def save(games):
        s["games"] = [{"day": d, "date": league.date_of(d).isoformat(), "home": h.upper(), "away": aw.upper(),
                       **({"cup": True} if (h, aw, d) in cup else {})} for h, aw, d in sorted(games, key=lambda g: (g[2], g[0]))]
        pathlib.Path(a.out).write_text(json.dumps(s, separators=(",", ":")))
    games = repair(games, cup, a.seed, a.minutes, house=not a.open, checkpoint=save)
    left = problems(games, not a.open)
    save(games)
    print(f"wrote {len(games)} games, {len(left)} broken rules, to {a.out}", file=sys.stderr)
    sys.exit(0 if not left else 2)


if __name__ == "__main__":
    main()
