"""Outside the walls: felling trees at the forest edge and fishing at the lake. No AI here: fair rules.

His own mind chooses whether to go (knight.py, Knight.decide): the prompt says plainly what each
trip gives and what it risks. These rules settle the rest.

WOOD. The woodshed holds a log pile; the fire burns it down, steadily, all day and night (more in
winter, less in summer). A good pile makes the fire warmer than it was (the old flat woodshed bonus,
now earned); an empty one leaves the fire on twigs and scraps, a little colder than a plain fire.
A felling trip (by day only) brings back one tree: logs for the pile and a few straight lengths of
timber for the workbench. Each tree felled leaves a stump at the forest edge, which grows a sapling
and, much later, a tree again.

FISH. Fishing is an evening pastime (fish bite at dusk): restful, out in the weather. What bites
depends on the season, the weather and luck; everything caught goes in his catch book (kinds,
sizes, his best of each). Most go back; he keeps the best one or two a couple of days, to give
away (a road person, a lake being, the lake folk). There is no hunger.

RISK. Both trips are out in the open (full weather; a winter chill on top), heavy weather keeps
him in, and each has a small chance of a minor injury (a tree falls wrong; a slip on wet rocks),
under the same caps as every other injury. Beings that suit the outdoors can come upon him out
there, but only those, and only if they arrive while he is out (where_met). A man alone at the forest
edge draws them: when he sets out, one of them due later that day may come to him out there instead
(draw_out), and now and then one turns up there that wasn't coming at all (find_out). And out there it goes worse for him
(encounters.resolve, OUT_*): no walls, no gate, no fire to fall back on.

The switch: OPEN (or KNIGHT_OUTSIDE=on for tests and the simulator). While it is off none of this
runs and the woodshed keeps its old flat bonus.
"""

import datetime as dt
import json
import os
import random
from pathlib import Path

import weather

OPEN = True


def is_open():
    return OPEN or os.environ.get("KNIGHT_OUTSIDE", "").strip().lower() == "on"


ACTIVITIES = ("fell", "fish")
PLACES = {"fell": "forest", "fish": "lake"}          # where each trip goes (the page's names)
OUT = set(PLACES.values())

# --- when he can go ----------------------------------------------------------------------------
# The keeper's clock (US Eastern), as part_of_day and the beings' hours use it.
FELL_HOURS = (8.0, 16.0)       # daylight work: done and home before dusk
FISH_HOURS = (16.5, 23.0)      # from late afternoon (to be on the bank by dusk) into the late evening


def local_hour(t):
    k = weather.keeper_time(t)
    return k.hour + k.minute / 60


def in_hours(activity, t):
    lo, hi = FELL_HOURS if activity == "fell" else FISH_HOURS
    return lo <= local_hour(t) < hi


def blocked(period):
    """Heavy weather keeps him in: the same limit as courtyard work (storm, gale, glass hail, hard
    rain or snow)."""
    return weather.blocks_courtyard(period)


def can_go(activity, keep, t, sky):
    """Whether a trip is open to him now, and if not, why (for his own prompt)."""
    if activity not in ACTIVITIES or not is_open():
        return False, ""
    if activity == "fell" and not in_hours("fell", t):
        return False, "felling is daylight work"
    if activity == "fish" and not in_hours("fish", t):
        return False, "the fish bite at dusk and into the evening"
    if blocked(weather.at(sky, t)):
        return False, "the weather is too wild to go out"
    return True, ""


# --- the stretch outside ------------------------------------------------------------------------
# How long a trip keeps him out, as the first steps of the plan after he decides to go. The page
# plays these; a being that arrives during them can find him out there.
STRETCH = {
    "fell": [{"place": "forest", "action": "work", "minutes": 80, "emote": "dots", "note": "felling a tree at the forest edge"},
             {"place": "woodshed", "action": "work", "minutes": 20, "emote": "dots", "note": "stacking the logs"}],
    "fish": [{"place": "lake", "action": "sit", "minutes": 90, "emote": "dots", "note": "fishing at the lake"}],
}
# Per minute out there (instead of the 'away' rates), plus the weather at full exposure.
RATES = {
    "forest": {"rest": -.06, "warmth": .02},                       # hard work keeps you warm, and wears you out
    "lake":   {"rest": .05, "warmth": -.06, "spirit": .03},        # sitting still on the bank: restful, and chilly
}
CHILL = {"winter": -.05, "autumn": -.015}                         # and the season's cold on top, out in the open


def rates(place, t=None):
    """Per-minute effect of a step out at the forest edge or the lake (before the weather)."""
    r = dict(RATES[place])
    chill = CHILL.get(weather.season(t or _now()), 0)
    if chill:
        r["warmth"] = round(r.get("warmth", 0) + chill, 4)
    return r


# The trip itself (once, when he goes; like ACTIVITY_EFFECTS)
EFFECTS = {
    "fell": {"rest": -10, "warmth": 4, "spirit": 4},
    "fish": {"rest": 3, "inspiration": 3, "spirit": 4},
}

# --- wood ---------------------------------------------------------------------------------------
BURN_PER_HOUR = {"winter": .33, "spring": .25, "autumn": .25, "summer": .17}   # logs a day: 8 / 6 / 6 / 4
PILE_MOST = 60                # what the woodshed holds (about 10 days of fire in spring)
PILE_MOST_NO_SHED = 16        # stacked by the hearth, with no woodshed
TIMBER_MOST = 12
START_LOGS = 30               # the pile when the switch first opens (left from the woodshed's building)
LOGS_PER_TREE = (14, 20)
TIMBER_PER_TREE = (1, 3)
GOOD_PILE = 8                 # at or above this many logs the fire burns at its best
FIRE_FULL = 1.15              # the fire's warmth with a good pile (what the woodshed used to give for free)
FIRE_EMPTY = .85              # on twigs and scraps
FIRE_DAMP = 1.0               # the best it can do while the woodshed is damaged (the logs got wet)
TREES = ["pine", "spruce", "fir"]   # the forest edge on the page is all conifers


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _iso(t):
    return t.replace(microsecond=0).isoformat()


def _parse(s):
    try:
        t = dt.datetime.fromisoformat(s)
        return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
    except (TypeError, ValueError):
        return None


def wood(keep, now=None):
    """The keep's wood record, started on first use: {logs, at, timber, felled: [...]}."""
    w = keep.get("wood")
    if not isinstance(w, dict):
        w = keep["wood"] = {"logs": float(START_LOGS), "at": _iso(now or _now()), "timber": 0, "felled": []}
    w.setdefault("timber", 0)
    w.setdefault("felled", [])
    return w


def burn_rate(t):
    return BURN_PER_HOUR[weather.season(t)]


def logs_at(keep, t):
    """Logs in the pile at time t (after the pile's last count): it burns down in a straight line."""
    w = keep.get("wood")
    if not isinstance(w, dict):
        return float(START_LOGS)
    since = _parse(w.get("at")) or t
    hours = max(0.0, (t - since).total_seconds() / 3600)
    return max(0.0, w.get("logs", 0) - burn_rate(since) * hours)


def settle_pile(keep, now=None):
    """Count the pile as it is now (what the fire has burned since the last count)."""
    now = now or _now()
    w = wood(keep, now)
    w["logs"] = round(logs_at(keep, now), 2)
    w["at"] = _iso(now)
    return w


def has_shed(keep):
    import life                     # (life imports this module)
    return life.has_building(keep, "woodshed")


def shed_works(keep):
    import life
    return life.building_works(keep, "woodshed")


def pile_most(keep):
    return PILE_MOST if has_shed(keep) else PILE_MOST_NO_SHED


def fire_factor(keep, t=None):
    """How warm the fire is, from the pile at time t: FIRE_EMPTY with nothing, rising in a straight
    line to FIRE_FULL at GOOD_PILE logs (no more than FIRE_DAMP while the woodshed is damaged)."""
    logs = logs_at(keep, t or _now())
    f = FIRE_EMPTY + (FIRE_FULL - FIRE_EMPTY) * min(1.0, logs / GOOD_PILE)
    if has_shed(keep) and not shed_works(keep):
        f = min(f, FIRE_DAMP)
    return round(f, 4)


def days_of_fire(keep, t=None):
    t = t or _now()
    return logs_at(keep, t) / (burn_rate(t) * 24)


def _tree_slot(w):
    """Which tree at the forest edge comes down next: the nearest one standing (slot 0 is the nearest
    to the gate; the page maps slots to its trees). Stumps and saplings are skipped."""
    taken = {f["tree"] for f in w["felled"]}
    n = 0
    while n in taken:
        n += 1
    return n


STUMP_DAYS = 30               # a stump for a month, then a sapling...
TREE_DAYS = 150               # ...that is a tree again (and can be felled again) after about five months


def grow(keep, now=None):
    """Stumps sprout, saplings become trees again (they leave the record)."""
    now = now or _now()
    w = wood(keep, now)
    w["felled"] = [f for f in w["felled"] if (now - (_parse(f["at"]) or now)).days < TREE_DAYS]


def stage(f, now=None):
    age = ((now or _now()) - (_parse(f["at"]) or _now())).days
    return "stump" if age < STUMP_DAYS else "sapling"


def fell(keep, rng=None, now=None):
    """One tree down and carried home. Returns what came of it."""
    rng, now = rng or random, now or _now()
    w = settle_pile(keep, now)
    tree = rng.choice(TREES)
    logs = rng.randint(*LOGS_PER_TREE)
    timber = rng.randint(*TIMBER_PER_TREE)
    room = max(0.0, pile_most(keep) - w["logs"])
    stacked = min(logs, int(room))
    w["logs"] = round(w["logs"] + stacked, 2)
    t_room = max(0, TIMBER_MOST - w["timber"])
    kept_timber = min(timber, t_room)
    w["timber"] += kept_timber
    slot = _tree_slot(w)
    w["felled"].append({"tree": slot, "kind": tree, "at": _iso(now), "logs": stacked, "timber": kept_timber})   # (the page shows them come home)
    return {"tree": tree, "slot": slot, "logs": stacked, "left": logs - stacked, "timber": kept_timber,
            "pile": round(w["logs"]), "days": round(days_of_fire(keep, now), 1)}


def use_timber(keep):
    w = wood(keep)
    if w["timber"] <= 0:
        return False
    w["timber"] -= 1
    return True


def pile_line(keep, now=None):
    """The woodpile and timber, in plain words, for his own context."""
    now = now or _now()
    if not is_open():
        return ""
    logs, days = logs_at(keep, now), days_of_fire(keep, now)
    w = wood(keep, now)
    where = "The woodshed" if has_shed(keep) else "The log pile by the hearth"
    if logs < 1:
        pile = f"{where} is empty: the fire is fed on twigs and scraps and warms you less than it could."
    elif logs < GOOD_PILE:
        pile = (f"{where} is nearly empty ({round(logs)} logs, under a day of fire): soon the fire will be "
                "fed on twigs and warm you less.")
    else:
        pile = (f"{where} holds {round(logs)} logs (about {round(days)} day{'s' if round(days) != 1 else ''} "
                f"of fire at this time of year; it holds {pile_most(keep)}).")
    timber = (f" Good timber for the workbench: {w['timber']} straight length{'s' if w['timber'] != 1 else ''} "
              "from trees you felled." if w["timber"] else "")
    stumps = sum(1 for f in w["felled"] if stage(f, now) == "stump")
    return pile + timber + (f" {stumps} stump{'s' if stumps != 1 else ''} at the forest edge where you felled trees."
                            if stumps else "")


# --- fish ---------------------------------------------------------------------------------------
# Kinds in the lake: weight (how common), size range in cm, and what draws each. Bigger fish of a
# kind are rarer (sizes lean to the small end). The glassfin is the lake's own oddity.
FISH = {
    "perch":    {"w": 30, "cm": (14, 36)},
    "roach":    {"w": 28, "cm": (12, 30)},
    "bream":    {"w": 16, "cm": (24, 52)},
    "tench":    {"w": 9, "cm": (20, 50), "season": {"summer": 2.0, "spring": 1.3, "winter": .3}},
    "pike":     {"w": 7, "cm": (40, 100), "season": {"autumn": 1.6, "winter": 1.3}},
    "eel":      {"w": 6, "cm": (40, 90), "weather": {"rain": 2.5, "storm": 2.5}, "late": 1.8},
    "char":     {"w": 3, "cm": (22, 50), "season": {"winter": 3.0, "autumn": 1.5, "summer": .3}},
    "glassfin": {"w": .5, "cm": (9, 19), "weather": {"starfall": 10, "aurora": 8, "upward_rain": 6, "still": 4},
                 "about": "a small fish as clear as glass: you can see its heart beating"},
}
BITES = 1.8                   # fish landed in an evening, on average, in good conditions (four chances)
TRIES = 4
SEASON_BITES = {"winter": .5, "autumn": .9, "spring": 1.1, "summer": 1.0}   # winter: cold, sluggish fish, fewer bites
WEATHER_BITES = {"rain": 1.25, "cloudy": 1.1, "fog": 1.1, "clear": .9, "wind": .8, "snow": .5}
FISH_KEEP_DAYS = 2            # the ones he keeps for giving stay fresh about this long
FISH_KEEP_MOST = 2


def catch(t, period, rng=None):
    """An evening's fishing: the fish landed (kind, cm), in order. Deterministic for a given rng."""
    rng = rng or random
    season, wkind = weather.season(t), (period or {}).get("kind", "clear")
    p = BITES * SEASON_BITES[season] * WEATHER_BITES.get(wkind, 1.0) / TRIES
    late = local_hour(t) >= 20
    fish = []
    for _ in range(TRIES):
        if rng.random() >= p:
            continue
        weights = {}
        for k, f in FISH.items():
            wt = f["w"] * f.get("season", {}).get(season, 1.0) * f.get("weather", {}).get(wkind, 1.0)
            if late:
                wt *= f.get("late", 1.0)
            weights[k] = wt
        kind = rng.choices(list(weights), weights=list(weights.values()))[0]
        lo, hi = FISH[kind]["cm"]
        fish.append({"kind": kind, "cm": round(lo + (hi - lo) * rng.random() ** 1.6)})
    return fish


def load_book(world: Path):
    try:
        book = json.loads((world / "catches.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        book = {}
    book.setdefault("evenings", 0)
    book.setdefault("blank", 0)
    book.setdefault("total", 0)
    book.setdefault("kinds", {})
    book.setdefault("recent", [])
    return book


def save_book(world: Path, book):
    (world / "catches.json").write_text(json.dumps(book, indent=2, ensure_ascii=False), encoding="utf-8")


def note_catch(book, fish, now=None):
    """Into the catch book. Returns what was new: kinds caught for the first time, new bests."""
    now = now or _now()
    book["evenings"] += 1
    if not fish:
        book["blank"] += 1
    first, best = [], []
    for f in fish:
        k = book["kinds"].setdefault(f["kind"], {"count": 0, "best": 0, "first": _iso(now)})
        if k["count"] == 0:
            first.append(f)
        elif f["cm"] > k["best"]:
            best.append(f)
        k["count"] += 1
        if f["cm"] > k["best"]:
            k["best"], k["best_at"] = f["cm"], _iso(now)
        book["total"] += 1
        book["recent"] = (book["recent"] + [{**f, "time": _iso(now)}])[-24:]
    return {"first": first, "best": best}


def fresh_fish(keep, now=None):
    """The fish he kept in the keep-net for giving (after a couple of days he lets them go)."""
    now = now or _now()
    keep["fish"] = [f for f in (keep.get("fish") or [])
                    if (now - (_parse(f.get("caught")) or now)).total_seconds() < FISH_KEEP_DAYS * 86400]
    return keep["fish"]


def keep_best(keep, fish, now=None):
    """He keeps the best of the evening's catch (one, or two in a good evening) and lets the rest go."""
    now = now or _now()
    fresh_fish(keep, now)
    best = sorted(fish, key=lambda f: -f["cm"])[:1 if len(fish) < 3 else 2]
    keep["fish"] = (keep["fish"] + [{**f, "caught": _iso(now)} for f in best])[-FISH_KEEP_MOST:]
    return best


def give_fish(keep, how):
    """He offered a fish (named in what he does): one leaves his keeping. Returns it, or None."""
    fish = fresh_fish(keep)
    if not fish or not any(w in str(how).lower() for w in ("fish", "catch", *FISH)):
        return None
    f = max(fish, key=lambda x: x["cm"])
    fish.remove(f)
    return f


def fish_name(f):
    return f"a {f['kind']} ({f['cm']} cm)"


def fish_line(keep, now=None):
    fish = fresh_fish(keep, now)
    if not fish:
        return ""
    return "Fish you kept alive in a keep-net at the lake, to give away if you like: " + ", ".join(fish_name(f) for f in fish) + "."


# --- risk ---------------------------------------------------------------------------------------
HURT = {"fell": .04, "fish": .02}       # a minor injury, per trip, before what raises it
HURT_TIRED = 2.0                         # felling with rest under 30
HURT_WIND = 1.5                          # felling in a wind
HURT_WET = 2.0                           # fishing in rain, or with rain in the last hours (wet rocks)
HURTS = {
    "fell": ["a bruised shoulder where a branch came down on it", "a wrenched back from a trunk that rolled the wrong way",
             "a scraped forearm from a tree that fell wrong", "a jarred wrist where the axe glanced off a knot"],
    "fish": ["a twisted ankle from a slip on the wet rocks", "a bruised knee from a slip on the shore stones",
             "a soaking to the waist and a bruised hip from a slip on the rocks"],
}
SOAKED = 10                              # warmth lost besides, when the slip ends in the water


def risk(activity, needs, period, wet_before, rng=None, hurts=None):
    """Whether this trip hurts him (before the injury caps). Returns the injury text or None."""
    rng = rng or random
    p = HURT[activity]
    wkind = (period or {}).get("kind", "")
    if activity == "fell":
        if needs.get("rest", 100) < 30:
            p *= HURT_TIRED
        if wkind in ("wind", "gale"):
            p *= HURT_WIND
    elif wkind in ("rain", "storm") or wet_before:
        p *= HURT_WET
    return rng.choice((hurts or HURTS)[activity]) if rng.random() < p else None


def risk_words(activity):
    """What he is told about the risk, honestly, in his prompt."""
    if activity == "fell":
        return ("Hard work out in the weather; now and then a tree falls wrong or the axe glances (a small chance "
                "of a minor injury, about 1 in 25 trips, more when you're tired or it's windy). " + OUT_WORDS)
    return ("Out on the bank in the evening chill; the shore rocks are slippery (a small chance of a minor injury, "
            "about 1 in 50 evenings, more when it's wet). In winter the fish bite far less and the cold gets in. " + OUT_WORDS)


OUT_WORDS = ("And you are away from the walls: now and then something finds you out there, without the signs "
             "you'd see from the keep, and with no walls, gate or fire to fall back on it goes worse than at "
             "home. Some can hurt you, and if you have to get away you may leave the day's work behind")


def wet_before(sky, t):
    """Rain in the last few hours (wet rocks)."""
    return any((weather.at(sky, t - dt.timedelta(hours=h)) or {}).get("kind") in ("rain", "storm") for h in (1, 3, 5))


# --- beings outside -----------------------------------------------------------------------------
# Only beings that suit the outdoors meet him out there (keeper's lists, 2026-12-05), and only if
# they arrive while he is out. Everyone else keeps to the keep (he sees the signs and walks back),
# the road folk keep to the road, and sky beings are seen from anywhere.
MEET_FOREST = {"thorn", "bloom", "listener", "ashwolves", "glassbeak", "basilisk", "lanternheads", "warden", "barrow"}
MEET_LAKE = {"bellcrab", "bloom", "listener", "ashwolves", "glassbeak", "basilisk", "lanternheads", "warden"}
SKY = {"hill", "whale", "moon2", "ninefold", "stitched", "longwalk"}


def where_met(kind, out_place, arrived_out):
    """Where a meeting happens when he is out (out_place) or not (None): 'forest' / 'lake' (there),
    'anywhere' (the sky: where he is) or 'keep' (he comes back to meet it, as always).
    arrived_out: whether he was already out when it arrived (else it was at the keep first)."""
    if not out_place:
        return "keep"
    if kind in SKY:
        return "anywhere"
    if arrived_out and kind in (MEET_FOREST if out_place == "forest" else MEET_LAKE):
        return out_place
    return "keep"


# A man alone out there draws them. When he sets out, a being that suits that place and is due later
# that day (not yet showing its signs) may come to him out there instead: no extra meetings, only
# where they happen; it comes without its usual signs (away from the walls, he doesn't see it coming).
DRAW_CHANCE = .5              # (tuned with simulate.py --outdoors: about once a month out there)
DRAW_AHEAD = (2, 20)          # hours ahead it may be drawn from (under 2: its signs may already show)
DRAW_LATE = 40                # minutes before he heads home, at the latest (so a check-in finds him out there)


def draw_out(state, place, t0, t1, now=None, rng=None):
    """Maybe bring one being due later today to him out there, during [t0, t1). Changes state.
    Returns the appearance moved, or None."""
    import creatures                           # (here: creatures does not need this module)
    rng, now = rng or random, now or t0
    meet = MEET_FOREST if place == "forest" else MEET_LAKE
    paired = {a.get("with") for a in state["appearances"]}
    lo, hi = now + dt.timedelta(hours=DRAW_AHEAD[0]), now + dt.timedelta(hours=DRAW_AHEAD[1])
    latest = t1 - dt.timedelta(minutes=DRAW_LATE)
    picks = []
    for a in state["appearances"]:
        start = creatures._parse(a["start"])
        if (a["kind"] not in meet or not (lo <= start < hi) or a.get("met") or a.get("cancelled") or a.get("witnessed")
                or a.get("with") or a.get("companion") or a.get("chain") or a.get("last") or a.get("person")
                or a.get("drawn") or a["id"] in paired):
            continue
        times = [t0 + dt.timedelta(minutes=m) for m in range(10, int((latest - t0).total_seconds() // 60) + 1, 5)]
        times = [t for t in times if creatures._fits_hour(a["kind"], t, creatures._keeper_day(t))
                 and (creatures.nature_of(a) != "hostile" or creatures.hostile_allowed(state, t))]
        if times:
            picks.append((a, times))
    if not picks or rng.random() >= DRAW_CHANCE:
        return None
    a, times = rng.choice(picks)
    begin = rng.choice(times)
    length = creatures._parse(a["end"]) - creatures._parse(a["start"])
    a["start"], a["end"] = _iso(begin), _iso(begin + length)
    a["drawn"] = place
    return a


# Too few of them keep hours that fit his trips (the forest has only the rare day beings; the lake
# only dusk and night ones) for drawing alone to make it about once a month, so now and then one
# that wasn't coming at all finds him out there (a few more meetings a year: ~6k tokens each).
FIND_CHANCE = .05             # (tuned with simulate.py --outdoors, with DRAW_CHANCE)


def find_out(state, place, t0, t1, sched, step, rng=None, keep=None):
    """Maybe a being that suits the place, and its hours and the weather, turns up during [t0, t1)
    out there. Changes state (as creatures.update would). Returns the appearance, or None."""
    import creatures
    rng = rng or random
    if rng.random() >= FIND_CHANCE:
        return None
    soon = t1 + dt.timedelta(hours=1)
    if any(not a.get("met") and not a.get("cancelled") and creatures._parse(a["start"]) < soon
           and t0 < creatures._parse(a["end"]) for a in state["appearances"]):
        return None                                # something is about already: one at a time out there
    meet = MEET_FOREST if place == "forest" else MEET_LAKE
    latest = t1 - dt.timedelta(minutes=DRAW_LATE)
    times = [t0 + dt.timedelta(minutes=m) for m in range(10, int((latest - t0).total_seconds() // 60) + 1, 5)]
    rng.shuffle(times)
    for t in times:
        day = creatures._keeper_day(t)
        choices = []
        for kind in sorted(meet):
            k = creatures.KINDS[kind]
            if (k["step"] > step or not creatures.released(kind) or k.get("lane") or kind in creatures.CHAINS
                    or kind in state.get("chains", {}) or not creatures.arc_open(state, kind, t)):
                continue
            until = creatures._parse(state["cooldowns"].get(kind))
            fit = creatures._possible(kind, t, sched)
            if (until and until > t) or not fit or not creatures._fits_hour(kind, t, day):
                continue
            if k["nature"] == "hostile" and not creatures.hostile_allowed(state, t):
                continue
            choices.append((kind, creatures.RARITY_WEIGHT[k["rarity"]] * fit * creatures.ecology(kind, state, t, keep)))
        if not choices:
            continue
        kind = rng.choices([c for c, _ in choices], [w for _, w in choices])[0]
        a = creatures._appearance(kind, day, t, rng, state)
        length = creatures._parse(a["end"]) - creatures._parse(a["start"])
        a["start"], a["end"] = _iso(t), _iso(t + length)
        a["drawn"], a["found"] = place, True
        state["appearances"].append(a)
        state["cooldowns"][kind] = _iso(t + dt.timedelta(days=creatures.COOLDOWN_DAYS[creatures.KINDS[kind]["rarity"]]))
        return a
    return None


def come_out(state, place, t0, t1, sched, step, rng=None, keep=None):
    """Setting out: one due later today drawn to him out there, or (now and then) one turning up there."""
    return draw_out(state, place, t0, t1, t0, rng) or find_out(state, place, t0, t1, sched, step, rng, keep)


def where_words(where, out_place=None):
    """How the scene opens, by where it happens."""
    if where == "forest":
        return "You are out at the forest edge, west of the keep, with the axe, away from the walls."
    if where == "lake":
        return "You are out on the lake shore with your rod, east of the keep, away from the walls."
    if where == "keep" and out_place:
        return ("You were out at the " + ("forest edge" if out_place == "forest" else "lake") +
                " when the signs came from the keep, and you hurry back to the walls.")
    return ""


# --- what the page reads ------------------------------------------------------------------------

def export(keep, world: Path, now=None):
    if not is_open():
        return None
    now = now or _now()
    w = wood(keep, now)
    book = load_book(world)
    return {
        "wood": {"logs": round(w["logs"], 2), "at": w["at"], "burn_per_hour": burn_rate(now), "most": pile_most(keep),
                 "good": GOOD_PILE, "timber": w["timber"],
                 # the fire's warmth from the pile (fire_factor), so the page can follow it as the pile burns down
                 "fire": {"empty": FIRE_EMPTY, "full": FIRE_FULL, "most": FIRE_DAMP if has_shed(keep) and not shed_works(keep) else FIRE_FULL},
                 "felled": [{"tree": f["tree"], "kind": f.get("kind", "pine"), "stage": stage(f, now), "at": f["at"],
                             "logs": f.get("logs", 0), "timber": f.get("timber", 0)} for f in w["felled"]]},
        "fish": fresh_fish(keep, now),
        "catches": {"evenings": book["evenings"], "blank": book["blank"], "total": book["total"],
                    "kinds": book["kinds"], "recent": book["recent"][-10:],
                    "about": {k: f["about"] for k, f in FISH.items() if f.get("about")}},
    }

