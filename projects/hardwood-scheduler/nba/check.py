"""Check a finished schedule against every rule, in plain Python (no clingo).

    python3 check.py ../schedule-2027-28.json

This is a second opinion on generate.py, which checks its own work with
clingo: here each rule is written out again by hand and tested game by game.
Prints one line per rule and exits 1 if any rule fails.
"""
import json
import pathlib
import sys
from collections import Counter, defaultdict

import league


def main(path):
    s = json.load(open(path))
    teams = s["teams"]
    games = s["games"]
    days = s["days"]
    house = s["homeBackToBacksOnly"]
    cup_nights = set(s["cupNights"])
    groups = s["cupGroups"]
    fails = []

    def rule(name, problems):
        problems = list(problems)
        print(f"{'ok  ' if not problems else 'FAIL'} {name}" + (f": {len(problems)} problems, e.g. {problems[:3]}" if problems else ""))
        if problems:
            fails.append(name)

    # --- the calendar matches league.py
    rule("calendar matches league.py", [
        x for x in [
            s["start"] != league.START.isoformat() and "start",
            days != league.DAYS and "days",
            sorted(cup_nights) != sorted(league.CUP_NIGHTS) and "cup nights",
        ] if x])

    # --- who plays whom
    div = {t: v["div"] for t, v in teams.items()}
    conf = {t: v["conf"] for t, v in teams.items()}
    hosted = Counter((g["home"], g["away"]) for g in games)
    rule("1,230 games", [] if len(games) == 1230 else [len(games)])
    per = defaultdict(lambda: [0, 0])
    for g in games:
        per[g["home"]][0] += 1
        per[g["away"]][1] += 1
    rule("82 games a team, 41 home and 41 road", [(t, per[t]) for t in teams if per[t] != [41, 41]])
    bad = []
    for a in teams:
        threes = Counter()
        for b in teams:
            if a == b:
                continue
            n, home = hosted[a, b] + hosted[b, a], hosted[a, b]
            if div[a] == div[b]:
                ok = n == 4 and home == 2
            elif conf[a] == conf[b]:
                ok = (n == 4 and home == 2) or (n == 3 and home in (1, 2))
                if n == 3:
                    threes[div[b]] += 1
            else:
                ok = n == 2 and home == 1
            if not ok:
                bad.append((a, b, n, home))
        if sorted(threes.values()) != [2, 2]:
            bad.append((a, "threes", dict(threes)))
    rule("NBA formula: 4 vs division, 4 or 3 vs conference (two 3s per other division), 2 vs other conference", bad)

    # --- dates
    by_day = defaultdict(list)
    for g in games:
        by_day[g["day"]].append(g)
        if league.date_of(g["day"]).isoformat() != g["date"]:
            fails.append("date labels")
    blocked = set(league.DARK) | set(league.CUP_KO)
    rule("no games on dark nights or Cup knockout nights", [g for g in games if g["day"] in blocked or not 1 <= g["day"] <= days])

    status = {t: {} for t in teams}   # team -> day -> "H" / "A"
    double = []
    for g in games:
        for t, side in ((g["home"], "H"), (g["away"], "A")):
            if g["day"] in status[t]:
                double.append((t, g["day"]))
            status[t][g["day"]] = side
    rule("one game a night", double)

    def plays(t, d):
        return d in status[t]

    if house:
        rule("HOUSE RULE: back-to-backs only at home", [
            (t, d) for t in teams for d in range(1, days)
            if plays(t, d) and plays(t, d + 1) and (status[t][d] == "A" or status[t][d + 1] == "A")])
    rule("no three in three", [(t, d) for t in teams for d in range(1, days - 1) if all(plays(t, d + k) for k in range(3))])
    rule("no four in five", [(t, d) for t in teams for d in range(1, days - 3) if sum(plays(t, d + k) for k in range(5)) >= 4])
    rule("a home game in every 16 nights", [(t, d) for t in teams for d in range(1, days - 14)
                                           if not any(status[t].get(d + k) == "H" for k in range(16))])
    rule("a road game in every 16 nights", [(t, d) for t in teams for d in range(1, days - 14)
                                           if not any(status[t].get(d + k) == "A" for k in range(16))])
    brk = {d for d, why in league.DARK.items() if why == "All-Star break"}
    rule("no more than four nights off (except around the All-Star break)", [
        (t, d) for t in teams for d in range(1, days - 3)
        if not any(d - 1 <= e <= d + 5 for e in brk) and not any(plays(t, d + k) for k in range(5))])
    meets = defaultdict(list)
    for g in games:
        meets[frozenset((g["home"], g["away"]))].append(g["day"])
    rule("rematches at least five nights apart", [
        (tuple(p), a, b) for p, ds in meets.items() for a, b in zip(sorted(ds), sorted(ds)[1:]) if b - a < 5])

    # --- NBA Cup
    group_of = {t: name for name, ts in groups.items() for t in ts}
    gbad = [name for name, ts in groups.items() if len(ts) != 5 or len({conf[t] for t in ts}) != 1]
    gbad += [t for t in teams if t not in group_of]
    rule("Cup: six groups of five, each within a conference", gbad)
    cupg = [g for g in games if g.get("cup")]
    rule("Cup games fall on Cup nights, and Cup nights hold only Cup games", [
        g for g in games if (g["day"] in cup_nights) != bool(g.get("cup"))])
    rule("Cup games are between group mates", [g for g in cupg if group_of[g["home"]] != group_of[g["away"]]])
    cup_per = defaultdict(lambda: [0, 0])
    for g in cupg:
        cup_per[g["home"]][0] += 1
        cup_per[g["away"]][1] += 1
    pairs = Counter(frozenset((g["home"], g["away"])) for g in cupg)
    rule("Cup: each team plays its four group mates once, two home and two away", [
        (t, cup_per[t]) for t in teams if cup_per[t] != [2, 2]] + [tuple(p) for p, n in pairs.items() if n != 1])

    # --- nightly slate
    rule("Opening Night has two games", [] if len(by_day[1]) == 2 else [len(by_day[1])])
    rule("at least four games on every other playable night", [
        (d, len(by_day[d])) for d in range(2, days + 1) if d not in blocked and len(by_day[d]) < 4])
    rule("five games on Christmas", [] if len(by_day[league.CHRISTMAS]) == 5 else [len(by_day[league.CHRISTMAS])])
    rule("eight games on MLK Day", [] if len(by_day[league.MLK]) == 8 else [len(by_day[league.MLK])])
    rule("all thirty teams play on the final Sunday", [] if len(by_day[days]) == 15 else [len(by_day[days])])

    b2b = sum(1 for t in teams for d in range(1, days) if plays(t, d) and plays(t, d + 1))
    road_b2b = sum(1 for t in teams for d in range(1, days)
                   if plays(t, d) and plays(t, d + 1) and "A" in (status[t][d], status[t][d + 1]))
    print(f"\nback-to-backs: {b2b} ({road_b2b} involving a road game)")
    print("ALL RULES HOLD" if not fails else f"{len(fails)} RULES FAIL: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    default = pathlib.Path(__file__).parent.parent / "schedule-2027-28.json"
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else str(default)))
