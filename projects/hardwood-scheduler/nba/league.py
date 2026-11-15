"""The 2027-28 league as data: teams, divisions, arenas and the calendar.

Nothing here is official. The NBA hasn't announced 2027-28 dates, so the calendar
follows the 2026-27 pattern (opening on the third Tuesday of October, finale on a
Sunday in early April) and the reported Miami All-Star weekend, Feb 18-20, 2028.
"""
import datetime as dt
import math

# abbr: (city, name, conference, division, lat, lon of the arena)
TEAMS = {
    "BOS": ("Boston", "Celtics", "East", "Atlantic", 42.366, -71.062),
    "BKN": ("Brooklyn", "Nets", "East", "Atlantic", 40.683, -73.975),
    "NYK": ("New York", "Knicks", "East", "Atlantic", 40.751, -73.993),
    "PHI": ("Philadelphia", "76ers", "East", "Atlantic", 39.901, -75.172),
    "TOR": ("Toronto", "Raptors", "East", "Atlantic", 43.643, -79.379),
    "CHI": ("Chicago", "Bulls", "East", "Central", 41.881, -87.674),
    "CLE": ("Cleveland", "Cavaliers", "East", "Central", 41.496, -81.688),
    "DET": ("Detroit", "Pistons", "East", "Central", 42.341, -83.055),
    "IND": ("Indiana", "Pacers", "East", "Central", 39.764, -86.155),
    "MIL": ("Milwaukee", "Bucks", "East", "Central", 43.045, -87.917),
    "ATL": ("Atlanta", "Hawks", "East", "Southeast", 33.757, -84.396),
    "CHA": ("Charlotte", "Hornets", "East", "Southeast", 35.225, -80.839),
    "MIA": ("Miami", "Heat", "East", "Southeast", 25.781, -80.188),
    "ORL": ("Orlando", "Magic", "East", "Southeast", 28.539, -81.384),
    "WAS": ("Washington", "Wizards", "East", "Southeast", 38.898, -77.021),
    "DEN": ("Denver", "Nuggets", "West", "Northwest", 39.749, -105.008),
    "MIN": ("Minnesota", "Timberwolves", "West", "Northwest", 44.980, -93.276),
    "OKC": ("Oklahoma City", "Thunder", "West", "Northwest", 35.463, -97.515),
    "POR": ("Portland", "Trail Blazers", "West", "Northwest", 45.532, -122.667),
    "UTA": ("Utah", "Jazz", "West", "Northwest", 40.768, -111.901),
    "GSW": ("Golden State", "Warriors", "West", "Pacific", 37.768, -122.388),
    "LAC": ("LA", "Clippers", "West", "Pacific", 33.945, -118.341),
    "LAL": ("Los Angeles", "Lakers", "West", "Pacific", 34.043, -118.267),
    "PHX": ("Phoenix", "Suns", "West", "Pacific", 33.446, -112.071),
    "SAC": ("Sacramento", "Kings", "West", "Pacific", 38.580, -121.500),
    "DAL": ("Dallas", "Mavericks", "West", "Southwest", 32.790, -96.810),
    "HOU": ("Houston", "Rockets", "West", "Southwest", 29.751, -95.362),
    "MEM": ("Memphis", "Grizzlies", "West", "Southwest", 35.138, -90.051),
    "NOP": ("New Orleans", "Pelicans", "West", "Southwest", 29.949, -90.082),
    "SAS": ("San Antonio", "Spurs", "West", "Southwest", 29.427, -98.437),
}

START = dt.date(2027, 10, 19)   # Opening Night, a Tuesday
END = dt.date(2028, 4, 9)       # every team plays on the final Sunday
DAYS = (END - START).days + 1

def d(y, m, day):
    return (dt.date(y, m, day) - START).days + 1

# Nights with no NBA games at all.
# The night before the final Sunday is dark too. All thirty teams play on Sunday,
# and under the house rule nobody can play on the road the night before a game,
# and no two Sunday hosts can meet on Saturday, so Saturday can't hold a slate.
DARK = {d(2027, 11, 25): "Thanksgiving", d(2027, 12, 24): "Christmas Eve", d(2028, 4, 8): "Finale eve"}
for x in range(d(2028, 2, 17), d(2028, 2, 22) + 1):
    DARK[x] = "All-Star break"
# Cup knockout nights: only Cup games, which this schedule leaves to the Cup.
CUP_KO = {d(2027, 12, 7): "Cup quarterfinals", d(2027, 12, 8): "Cup quarterfinals",
          d(2027, 12, 11): "Cup semifinals", d(2027, 12, 14): "NBA Cup final"}
# NBA Cup group nights: Tuesdays and Fridays, Oct 29 to Nov 26.
CUP_NIGHTS = [x for x in range(1, DAYS + 1)
              if dt.date(2027, 10, 29) <= START + dt.timedelta(x - 1) <= dt.date(2027, 11, 26)
              and (START + dt.timedelta(x - 1)).weekday() in (1, 4)]
CHRISTMAS = d(2027, 12, 25)
MLK = d(2028, 1, 17)

def date_of(day):
    return START + dt.timedelta(day - 1)

def miles(a, b):
    (la1, lo1), (la2, lo2) = [(math.radians(TEAMS[t][4]), math.radians(TEAMS[t][5])) for t in (a, b)]
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return round(3959 * 2 * math.asin(math.sqrt(h)))

def facts():
    """The league as clingo facts."""
    out = []
    for t, (_, _, conf, div, *_r) in TEAMS.items():
        out.append(f"team({t.lower()}). conf({t.lower()},{conf.lower()}). div({t.lower()},{div.lower()}).")
    out.append(f"#const days = {DAYS}.")
    out.append("day(1..days).")
    out += [f"dark({x})." for x in sorted(DARK)]
    out += [f"cup_ko({x})." for x in sorted(CUP_KO)]
    out += [f"cup_night({x})." for x in CUP_NIGHTS]
    out.append(f"christmas({CHRISTMAS}). mlk({MLK}).")
    out += [f"break_day({x})." for x, why in DARK.items() if why == "All-Star break"]
    return "\n".join(out) + "\n"
