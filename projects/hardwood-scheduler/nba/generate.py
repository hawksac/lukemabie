"""Build an NBA 2027-28 schedule with clingo.

    pip install clingo
    python3 generate.py                # writes ../schedule-2027-28.json (about half an hour)
    python3 generate.py --seed 7 --open
    python3 check.py                   # a second, independent check

1. matchups.lp (clingo): who plays whom and where. The 82-game formula, the
   three-game series and the NBA Cup groups.
2. draft.py (plain Python): a fast first draft that puts every game on a night,
   night by night, following the rules where it can.
3. repair.py + repair.lp (clingo, large-neighborhood search): free a few weeks,
   hold the rest of the season fixed, re-date the freed games to break fewer
   rules, and repeat until nothing is broken.
4. dates.lp (clingo): every rule written as a hard constraint, checked over the
   whole finished season in one pass.

One clingo solve over all 1,230 games and 174 nights never finishes, and solving
three weeks at a time paints itself into a corner by January. Repairing a whole
season a stretch at a time does neither.
--open drops the house rule that back-to-backs only happen at home.
"""
import argparse
import json
import pathlib
import sys
import time

import clingo

import draft
import league
import repair

HERE = pathlib.Path(__file__).parent


def solve(program, args, seconds):
    """One answer set as a list of strings, or None if unsat or out of time."""
    ctl = clingo.Control(["1", *args])
    ctl.add("base", [], program)
    ctl.ground([("base", [])])
    found = []
    with ctl.solve(async_=True, on_model=lambda m: found.append([str(s) for s in m.symbols(shown=True)])) as h:
        if not h.wait(seconds):
            h.cancel()
    return found[-1] if found else None


def atoms(name, s):
    return [tuple(int(x) if x.isdigit() else x for x in a[len(name) + 1:-1].split(",")) for a in s if a.startswith(name + "(")]


def verify(hosts, cup, games, house):
    """Check the finished season against every rule in dates.lp, all at once."""
    prog = league.facts() + "".join(f"left({h},{a},{n})." for (h, a), n in hosts.items()) + \
        "".join(f"cupleft({h},{a})." for h, a in cup) + \
        "".join(f"past({h},{a},{d})." for h, a, d in games) + "\n" + (HERE / "dates.lp").read_text()
    return solve(prog, [] if house else ["-c", "home_b2b=0"], 600) is not None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--open", action="store_true", help="allow road back-to-backs")
    ap.add_argument("--minutes", type=float, default=90, help="time allowed for repair")
    ap.add_argument("--out", default=str(HERE.parent / "schedule-2027-28.json"))
    a = ap.parse_args()
    house = not a.open
    log = sys.stderr

    stage1 = solve(league.facts() + (HERE / "matchups.lp").read_text(), [f"--seed={a.seed}", "--rand-prob=10,20"], 60)
    if not stage1:
        sys.exit("matchups: no answer")
    hosts = {(h, aw): n for h, aw, n in atoms("hosts", stage1)}
    cup = set(atoms("cup", stage1))
    groups = {}
    for t, g in atoms("in", stage1):
        groups.setdefault(g, []).append(t.upper())
    print(f"matchups: {sum(hosts.values())} games, {len(cup)} of them Cup games", file=log)

    games = draft.draft(hosts, cup, a.seed)
    print(f"draft: {len(games)} games, {len(repair.problems(games, house))} broken rules", file=log)

    cup_nights = set(league.CUP_NIGHTS)
    cup_games = {(h, aw, d) for h, aw, d in games if (h, aw) in cup and d in cup_nights}
    t = time.time()
    games = repair.repair(games, cup_games, a.seed, a.minutes, house)
    if repair.problems(games, house):
        sys.exit(f"repair: rules still broken after {a.minutes} minutes; try another --seed or more --minutes")
    print(f"repair: done in {time.time() - t:.0f} s", file=log)

    if not verify(hosts, cup, games, house):
        sys.exit("check: dates.lp says the finished season breaks a rule")
    print("check: dates.lp agrees every rule holds over the whole season", file=log)

    out = {
        "season": "2027-28",
        "seed": a.seed,
        "homeBackToBacksOnly": house,
        "start": league.START.isoformat(),
        "days": league.DAYS,
        "teams": {t: {"city": c, "name": n, "conf": cf, "div": dv, "lat": la, "lon": lo}
                  for t, (c, n, cf, dv, la, lo) in league.TEAMS.items()},
        "cupGroups": {f"{'East' if g <= 3 else 'West'} {'ABC'[(g - 1) % 3]}": sorted(ts) for g, ts in sorted(groups.items())},
        "tags": {**{str(k): v for k, v in league.DARK.items()},
                 **{str(k): v for k, v in league.CUP_KO.items()},
                 str(league.CHRISTMAS): "Christmas", str(league.MLK): "MLK Day",
                 "1": "Opening Night", str(league.DAYS): "Final Sunday"},
        "cupNights": league.CUP_NIGHTS,
        "games": [{"day": d, "date": league.date_of(d).isoformat(), "home": h.upper(), "away": aw.upper(),
                   **({"cup": True} if (h, aw, d) in cup_games else {})}
                  for h, aw, d in sorted(games, key=lambda g: (g[2], g[0]))],
    }
    pathlib.Path(a.out).write_text(json.dumps(out, separators=(",", ":")))
    print(f"wrote {len(games)} games to {a.out}", file=log)


if __name__ == "__main__":
    main()
