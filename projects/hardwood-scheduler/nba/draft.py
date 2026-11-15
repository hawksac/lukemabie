"""A fast first draft of the season, built night by night in plain Python.

The draft places all 1,230 games with one game a night per team, the Cup games
on Cup nights, and the traditional slates (two games on Opening Night, all
thirty teams on the final Sunday). It tries to follow every other bylaw too,
including the house rule, but where it can't it moves on; repair.py fixes
what's left. Teams that are behind pace get first pick of each night.
"""
import random
from collections import Counter, defaultdict

import league


def draft(hosts, cup, seed, tries=200):
    """hosts: {(h, a): n}; cup: {(h, a)}. Returns [(h, a, day)] or raises."""
    rng = random.Random(seed)
    for _ in range(tries):
        games = _attempt(hosts, cup, rng)
        if games:
            return games
    raise RuntimeError("draft: couldn't place every game")


def _attempt(hosts, cup, rng):
    D = league.DAYS
    teams = [t.lower() for t in league.TEAMS]
    blocked = set(league.DARK) | set(league.CUP_KO)
    cup_nights = sorted(league.CUP_NIGHTS)
    nights = [d for d in range(1, D + 1) if d not in blocked]
    left = Counter({k: v for k, v in hosts.items()})
    cupleft = set(cup)
    side = {}                       # (team, day) -> "H" / "A"
    last_meet = {}
    games = []

    def put(h, a, d):
        games.append((h, a, d))
        side[h, d], side[a, d] = "H", "A"
        left[h, a] -= 1
        last_meet[frozenset((h, a))] = d

    # The final Sunday first: a perfect matching of thirty teams, so it can't be
    # squeezed out at the end. Prefer pairs that meet often.
    pairs = [(h, a) for (h, a), n in hosts.items() if n and (h, a) not in cup]
    for _ in range(500):
        rng.shuffle(pairs)
        used, pick = set(), []
        for h, a in sorted(pairs, key=lambda p: -hosts[p]):
            if h not in used and a not in used and rng.random() < 0.7:
                used |= {h, a}
                pick.append((h, a))
        if len(pick) == 15:
            break
    else:
        return None
    for h, a in pick:
        put(h, a, D)

    remaining_nights = {t: len(nights) for t in teams}
    to_play = Counter()
    for (h, a), n in hosts.items():
        to_play[h] += n
        to_play[a] += n
    for h, a in pick:
        to_play[h] -= 1
        to_play[a] -= 1

    def plays(t, d):
        return (t, d) in side

    def free_as(t, d, home):
        if plays(t, d):
            return False
        if plays(t, d - 1) and (side[t, d - 1] == "A" or not home):
            return False                                  # house rule, looking back
        if plays(t, d + 1) and (side[t, d + 1] == "A" or not home):
            return False                                  # house rule, looking ahead
        if plays(t, d - 1) and plays(t, d - 2):
            return False                                  # three in three
        if sum(plays(t, x) for x in range(d - 4, d)) >= 3:
            return False                                  # four in five
        return True

    for d in nights:
        if d == D:
            break
        for t in teams:
            remaining_nights[t] -= 1
        if d in league.CUP_NIGHTS:
            cand = [(h, a) for h, a in cupleft]
            later = sum(1 for x in cup_nights if x >= d)
            target = -(-len(cupleft) // later)      # spread the Cup evenly over its nights
        else:
            cand = [(h, a) for (h, a), n in left.items() if n > 0 and (h, a) not in cupleft or
                    (n > 1 and (h, a) in cupleft)]
            if d == 1:
                target = 2
            elif d == league.CHRISTMAS:
                target = 5
            elif d == league.MLK:
                target = 8
            else:
                games_left = sum(to_play.values()) / 2
                nights_left = sum(1 for x in nights if x >= d and x != D and x not in league.CUP_NIGHTS) or 1
                target = min(11, max(4, round(games_left / nights_left + rng.uniform(-1, 1.5))))
        # Urgency: games left per night left, and a little noise.
        def urgency(t):
            return to_play[t] / max(1, remaining_nights[t])

        scored = []
        for h, a in cand:
            if last_meet.get(frozenset((h, a)), -99) > d - 5 and d not in league.CUP_NIGHTS:
                continue
            if d in league.CUP_NIGHTS:
                # Cup games have nowhere else to go: only one game a night is
                # strict here, and repair.py cleans up after.
                if plays(h, d) or plays(a, d):
                    continue
                pending = sum(1 for x in cupleft if h in x) + sum(1 for x in cupleft if a in x)
                ok = free_as(h, d, True) and free_as(a, d, False)
                scored.append((pending + ok * 2 + rng.random(), h, a))
                continue
            if not free_as(h, d, True) or not free_as(a, d, False):
                continue
            scored.append((urgency(h) + urgency(a) + left[h, a] * 0.05 + rng.random() * 0.3, h, a))
        scored.sort(reverse=True)
        used, n = set(), 0
        for _, h, a in scored:
            if n >= target:
                break
            if h in used or a in used:
                continue
            used |= {h, a}
            put(h, a, d)
            to_play[h] -= 1
            to_play[a] -= 1
            n += 1
            if d in league.CUP_NIGHTS:
                cupleft.discard((h, a))
        if d == cup_nights[-1] and cupleft:
            return None

    if any(n > 0 for n in left.values()):
        # Squeeze leftovers anywhere one game a night still allows (repair fixes the rest).
        for (h, a), n in list(left.items()):
            for _ in range(n):
                spots = [x for x in nights if x != D and x not in league.CUP_NIGHTS and x != 1
                         and x != league.CHRISTMAS and x != league.MLK
                         and not plays(h, x) and not plays(a, x)]
                if not spots:
                    return None
                put(h, a, rng.choice(spots))
    return sorted(games, key=lambda g: (g[2], g[0]))
