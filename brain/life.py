"""The knight's body and home: its needs, the state of the keep, and the things it has made.

Needs (rest, warmth, inspiration, spirit) rise and fall with what it does, including
the plan it plays out between wake-ups. They are feelings it is told about, not orders.

The keep starts ruined. Repairs take several sessions each; some open new places and
some change how its needs behave (a mended roof keeps the warmth in, for instance).
"""

import datetime as dt
import json
import math
import re
from pathlib import Path

import creatures
import weather
import animals
import outdoors
import possessions

NEEDS = ["rest", "warmth", "inspiration", "spirit"]

REPAIRS = {
    "doorway": {"name": "the rubble choking the doorway to the courtyard", "needed": 3,
                "unlocks": "courtyard", "effect": "the overgrown courtyard beyond is open to you"},
    "hearth":  {"name": "the scattered stones of the old hearth", "needed": 2,
                "effect": "the fire warms you better"},
    "window":  {"name": "the broken window, its frame rotten and glass long gone", "needed": 2,
                "effect": "gazing out lifts your inspiration more"},
    "stair":   {"name": "the fallen stair up to the tower", "needed": 3,
                "unlocks": "tower", "effect": "you can climb to the tower top and look far out"},
    "wall":    {"name": "the collapsed east wall", "needed": 4, "effect": "the hall feels whole and safe"},
    "roof":    {"name": "the open gap in the roof", "needed": 4, "effect": "the warmth no longer escapes"},
}

MENDED_NAMES = {"doorway": "courtyard doorway", "hearth": "hearth", "window": "window",
                "stair": "tower stair", "wall": "east wall", "roof": "roof"}

BASE_PLACES = ["fire", "window", "bookshelf", "desk", "easel", "workbench", "bedroll"]

# How each waking activity moves its needs.
ACTIVITY_EFFECTS = {
    "rest":   {"warmth": 22, "rest": 12, "spirit": 2},
    "sleep":  {"rest": 40, "warmth": -4},
    "study":  {"inspiration": 16, "rest": -5},
    "wander": {"inspiration": 10, "spirit": 4, "rest": -3},
    "draw":   {"inspiration": -14, "rest": -5},
    "write":  {"inspiration": -12, "rest": -4},
    "build":  {"inspiration": -16, "rest": -7},
    "craft":  {"inspiration": -12, "rest": -8, "warmth": 3},
    "repair": {"rest": -12, "warmth": 5, "spirit": 6},
    "raise":  {"rest": -12, "warmth": 5, "spirit": 4},
}

# Pastimes it invents for itself. It picks the kind; the kind (not the knight) sets how
# its needs move, so no invented pastime can be a shortcut to feeling perfect.
PASTIME_KINDS = {
    "restful":    {"rest": 8, "warmth": 4, "spirit": 2},
    "creative":   {"inspiration": -10, "rest": -4, "spirit": 4},
    "physical":   {"rest": -10, "warmth": 4, "spirit": 5},
    "thoughtful": {"inspiration": 10, "rest": -3},
}
MAX_PASTIMES = 8

# A mended hearth warms better; a mended window lifts inspiration more.
HEARTH_WARMTH = 1.4
WINDOW_INSPIRATION = 1.2

PLACEMENTS = ["floor", "table", "shelf", "wall"]
SHAPES = {"box": 3, "cylinder": 3, "cone": 2, "sphere": 1, "torus": 2}
MAX_PARTS = 24


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _save(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def _now():
    return dt.datetime.now(dt.timezone.utc)


# --------------------------------------------------------------------------
# The keep
# --------------------------------------------------------------------------

def load_keep(world: Path):
    keep = _load(world / "keep.json", {})
    keep.setdefault("repairs", {k: 0 for k in REPAIRS})
    for k in REPAIRS:
        keep["repairs"].setdefault(k, 0)
    keep.setdefault("objects", [])
    keep.setdefault("buildings", [])
    keep.setdefault("damage", {})     # harm from the beings: {key: {"left": sessions to mend, "how": ...}}
    return keep


def save_keep(world: Path, keep):
    _save(world / "keep.json", keep)


def repaired(keep, key):
    return keep["repairs"].get(key, 0) >= REPAIRS[key]["needed"]


# --------------------------------------------------------------------------
# Damage: what a being harmed. Always repairable, never gone: a damaged part of the keep or a
# damaged building stays where it is, only it doesn't do its good until it is mended again.
# key: a repair (roof, wall, ...) or a finished building's place.
# --------------------------------------------------------------------------

def damaged(keep, key):
    return (keep.get("damage") or {}).get(key, {}).get("left", 0) > 0


def intact(keep, key):
    """A repair that is done and not damaged since."""
    return repaired(keep, key) and not damaged(keep, key)


def building_works(keep, key):
    """A finished catalogue building that isn't damaged (the forge's tools, the woodshed's logs)."""
    return any(b.get("key") == key and not damaged(keep, b["place"]) for b in finished_buildings(keep))


def damage_name(keep, key):
    if key in REPAIRS:
        return "the " + MENDED_NAMES[key] if repaired(keep, key) else REPAIRS[key]["name"]
    b = next((b for b in keep.get("buildings", []) if b.get("place") == key), None)
    return b["name"] if b else key


def harm(keep, key, how, sessions=1):
    """A being damages part of the keep. A mended part or a finished building gets damage to mend;
    work under way is set back a step instead. Returns what happened, or None."""
    if key in REPAIRS and not repaired(keep, key):
        if keep["repairs"][key] <= 0:
            return None
        keep["repairs"][key] -= 1
        return f"set back the work on {REPAIRS[key]['name']} ({how})"
    if key not in REPAIRS and not any(b.get("place") == key for b in finished_buildings(keep)):
        return None
    keep.setdefault("damage", {})[key] = {"left": min(2, max(1, sessions)), "how": how}
    return f"{damage_name(keep, key)} {how}"


def repair_jobs(keep):
    """What there is to mend: damage first, then the unmended parts of the keep."""
    hurt = [k for k in (keep.get("damage") or {}) if damaged(keep, k)]
    return hurt + [k for k in REPAIRS if not repaired(keep, k) and k not in hurt]


def places(keep):  # (a damaged part stays a place: harmed, not gone)
    found = list(BASE_PLACES)
    for key, info in REPAIRS.items():
        if info.get("unlocks") and repaired(keep, key):
            found.append(info["unlocks"])
    return found + [b["place"] for b in finished_buildings(keep)]


def keep_brief(keep):
    """Current facts for smaller prompts without the full repair and inventory list."""
    mended = [k for k in REPAIRS if intact(keep, k)]
    jobs = repair_jobs(keep)
    built = [b["name"] for b in finished_buildings(keep)]
    text = "Keep now. Mended: " + (", ".join(mended) or "none") + "."
    if jobs:
        text += " Needs work: " + ", ".join(jobs) + "."
    if built:
        text += " Built: " + ", ".join(built) + "."
    going = under_way(keep)
    if going:
        text += (" Paused: " if going.get("paused") else " Under way: ") + going["name"] + "."
    return text


def describe_keep(keep):
    lines = []
    for key, info in REPAIRS.items():
        done, needed = keep["repairs"][key], info["needed"]
        state = "mended" if done >= needed else f"{done}/{needed} of the work done"
        if damaged(keep, key):
            state = f"mended once, but {keep['damage'][key]['how']}: needs mending again"
        name = MENDED_NAMES[key] if repaired(keep, key) else info["name"]
        lines.append(f"- [{key}] {name}: {state}" + ("" if intact(keep, key) else f" (once mended, {info['effect']})"))
    objects = keep["objects"][-6:]
    text = "The state of your keep now:\n" + "\n".join(lines)
    if objects:
        names = [o["name"].casefold() for o in objects]
        text += "\nRecent things you made, each a separate object: " + "; ".join(
            o["name"] + (f" ({o.get('placement', '?')}, {o.get('about', '')[:60]})"
                         if names.count(o["name"].casefold()) > 1 else "") for o in objects)
    built = finished_buildings(keep)
    if built:
        text += "\nWhat you have built: " + "; ".join(
            f"{b['name']} [{b['place']}] ({site_words(b.get('plot'))}; {building_effect(b)})"
            + "".join(f", {part}: {b[part]['purpose']} with {b[part]['fitting']}"
                      for part in ("interior", "loft") if b.get(part))
            + (f", but {keep['damage'][b['place']]['how']}: needs mending ('repair' with its [key])" if damaged(keep, b["place"]) else "")
            for b in built)
    finds = keep.get("finds") or []
    if finds:
        text += "\nThings you were given or traded for: " + ", ".join(f["what"] for f in finds[-6:])
    going = under_way(keep)
    if going:
        state = "Paused" if going.get("paused") else "Under way"
        text += f"\n{state} {site_words(going.get('plot'))}: {going['name']} ({going['done']}/{going['needed']} of the work done)"
    return text


# --------------------------------------------------------------------------
# Building in the courtyard: a few plots, one building at a time, from a short catalogue
# or of its own design. Its design is a choice of safe parts (walls, roof, size, accent,
# one feature), so whatever it picks the keep can build it well, and it can be walked into.
# --------------------------------------------------------------------------

# Saved IDs are permanent indices. The last coordinate is the door turn in half
# turns. Keep the inline, offline copy in keep.html in sync (grounds_test.py).
COURTYARD = ((-11.9, -2.5, 0), (-11.9, 2.7, 1), (-15.2, -2.5, 0), (-15.2, 2.7, 1))
PLOTS = len(COURTYARD)  # the courtyard plots (the viewer's NORTH: sites from here on are outside the walls)
PLOT_SITES = COURTYARD + ((-14, -15, 0), (-9, -15, 0), (-4, -15, 0))
# Keeper, 12-17: the surveyed northern sites are open to his own designs. False returns
# them to preview-only; buildings already there stay and can still be finished or refitted.
NORTH_OPEN = True


def preview_sites(keep, reserved=()):
    """Vacant surveyed pads only. Never move a saved plot or a scheduled visit.

    The north strip is the surveyed area, beyond the fixed approaches, well,
    road, barrow, forest and water. Include eaves, staging and the way in.
    Additional reservations are swept (west, east, north, south) bounds.
    """
    taken = {b.get("plot") for b in keep.get("buildings", [])}
    reserved = tuple(reserved)
    result = []
    for i, (x, z, turn) in enumerate(PLOT_SITES):
        if i < PLOTS or i in taken or turn or z != -15 or not -14 <= x <= -4:
            continue
        if any(x - 2.35 <= east and x + 2.35 >= west and z - 1.95 <= south and z + 3 >= north
               for west, east, north, south in reserved):
            continue
        result.append(i)
    return result


STRUCTURES = {
    "woodshed":   {"name": "the woodshed", "needed": 3,
                   "about": "an open-fronted timber lean-to for drying logs, with a chopping block",
                   "effect": "dry logs: the fire warms you a little more",
                   "rates": {"rest": -.04, "warmth": -.12}},
    "forge":      {"name": "the forge", "needed": 5,
                   "about": "a small stone hut with a chimney, bellows and an anvil",
                   "effect": "proper tools: repairs, crafting and building tire you less",
                   "rates": {"warmth": .12, "rest": -.04}},
    "glasshouse": {"name": "the glasshouse", "needed": 4,
                   "about": "salvaged panes over a potting bench, warm even in winter",
                   "effect": "time among the seedlings lifts your inspiration",
                   "rates": {"warmth": -.03, "rest": -.02, "inspiration": .07}},
    "bathhouse":  {"name": "the bathhouse", "needed": 4,
                   "about": "a timber hut with a wooden tub and a stove",
                   "effect": "a hot soak restores warmth and rest",
                   "rates": {"warmth": .22, "rest": .08}},
}
OWN = "own"
OWN_NEEDED = 4
# its own buildings: the kind it picks (not the knight) sets how a stay there moves its needs
OWN_KINDS = {
    "restful":    {"rest": .06, "warmth": .04},
    "creative":   {"inspiration": .03, "rest": -.03, "warmth": -.06},
    "physical":   {"rest": -.05, "warmth": .05},
    "thoughtful": {"inspiration": .05, "rest": -.02, "warmth": -.06},
}
LOOK = {
    "walls": ["stone", "timber", "wattle"],
    "roof": ["gable", "lean-to", "flat"],
    "size": ["small", "medium"],
    "accent": ["rust red", "sea blue", "moss green", "plum", "ochre", "slate grey", "bone white"],
    "feature": ["chimney", "bench", "shelves", "lantern", "awning", "flower boxes", "weathervane"],
}
WOODSHED_FIRE = 1.15      # the fire's warmth, with dry logs to hand (while outdoors is off; then the log pile decides)
FORGE_EASE = .75          # the tiring part of repairs, crafting and building, with proper tools


def finished_buildings(keep):
    return [b for b in keep.get("buildings", []) if b.get("finished")]


def under_way(keep):
    return next((b for b in keep.get("buildings", []) if not b.get("finished")), None)


def has_building(keep, key):
    return any(b.get("key") == key for b in finished_buildings(keep))


def free_plots(keep, own=True):
    """Courtyard plots first (the old first-free convention), then the cleared northern
    sites. Catalogue buildings stay in the courtyard: only his own designs were cleared there."""
    taken = {b.get("plot") for b in keep.get("buildings", [])}
    yard = [i for i in range(PLOTS) if i not in taken]
    return yard + (preview_sites(keep) if own and NORTH_OPEN else [])


def site_words(plot):
    """Where a plot is, in his words."""
    if type(plot) is int and PLOTS <= plot < len(PLOT_SITES):
        return "on the north path, just outside the walls"
    return "in the courtyard"


def site_ok(plot):
    return type(plot) is int and 0 <= plot < len(PLOT_SITES)


def can_raise(keep):
    """New construction only. Refits have a separate target and eligibility check."""
    going = under_way(keep)
    return (repaired(keep, "doorway") and not keep.get("alteration")
            and (not going.get("paused") if going else bool(free_plots(keep))))


def catalogue_left(keep):
    """Catalogue buildings it hasn't built (or started) yet: one of each."""
    used = {b.get("key") for b in keep.get("buildings", [])}
    return [k for k in STRUCTURES if k not in used]


def building_effect(b):
    if b.get("key") in STRUCTURES:
        return STRUCTURES[b["key"]]["effect"]
    return {"restful": "a restful place", "creative": "a place to make things",
            "physical": "a place for hard work", "thoughtful": "a place to think"}.get(b.get("kind"), "")


def describe_building_options(keep):
    """For its choices: what it could build now (only when it can)."""
    if not can_raise(keep):
        return ""
    going = under_way(keep)
    if going:
        return (f"\nYou are building {going['name']} {site_words(going.get('plot'))} ({going['done']}/{going['needed']} "
                "of the work done). 'raise' carries on with it; one building at a time.")
    yard = free_plots(keep, own=False)
    lines = [f"- [{k}] {STRUCTURES[k]['name']}: {STRUCTURES[k]['about']} ({STRUCTURES[k]['needed']} sessions; "
             f"once built, {STRUCTURES[k]['effect']}; courtyard plots only)" for k in catalogue_left(keep) if yard]
    lines.append(f"- [{OWN}] a building of your own design: you decide what it is and what it's for "
                 f"({OWN_NEEDED} sessions)")
    locations = ("courtyard, near north", "courtyard, near south", "courtyard, far north", "courtyard, far south")
    sites = ", ".join(f"{i} ({locations[i] if i < PLOTS else 'north path, just outside the walls'})"
                      for i in free_plots(keep))
    return (f"\nFree building plots: {sites}. Optional JSON key plot (number, first free if omitted). "
            "You could start one "
            "with 'raise' (subject: the [key], or what you'd build of your own):\n" + "\n".join(lines))


def _slug(text):
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:24].strip("-")


def start_building(keep, key, design=None, *, plot=None):
    """Omitting the site retains the original next-free-plot convention."""
    plots = free_plots(keep, own=key == OWN)
    if (not plots or under_way(keep) or keep.get("alteration") or not repaired(keep, "doorway")
            or plot is not None and (type(plot) is not int or plot not in plots)):
        return None
    if key in STRUCTURES and key in catalogue_left(keep):
        info = STRUCTURES[key]
        b = {"key": key, "name": info["name"], "about": info["about"], "place": key, "needed": info["needed"]}
    elif key == OWN and design:
        taken = set(places(keep)) | set(STRUCTURES) | {"courtyard", "tower"} | {
            x.get("place") for x in keep.get("buildings", [])}
        place = _slug(re.sub(r"^the\s+", "", design["name"], flags=re.I)) or "my-building"
        n = 2
        while place in taken:
            place = f"{place[:20]}-{n}"
            n += 1
        b = {"key": OWN, "name": design["name"], "about": design["about"], "place": place,
             "needed": OWN_NEEDED, "kind": design["kind"], "look": design["look"]}
    else:
        return None
    b.update({"plot": plots[0] if plot is None else plot, "done": 0,
              "started": _now().replace(microsecond=0).isoformat(), "finished": None})
    keep["buildings"].append(b)
    return b


def raise_work(keep):
    """One session's work on the building under way. Returns (building, finished_now)."""
    b = under_way(keep)
    if not b or b.get("paused"):
        return None, False
    b["done"] = min(b["needed"], b["done"] + 1)
    if b["done"] >= b["needed"]:
        b["finished"] = _now().replace(microsecond=0).isoformat()
        return b, True
    return b, False


def validate_building(data):
    """Clean up a building it designed: a name, what it's for, its kind and its look, each
    from the allowed choices. Returns a safe design or None."""
    if not isinstance(data, dict):
        return None
    name = re.sub(r"\s+", " ", str(data.get("name") or "")).strip(" .")[:40]
    if len(name) < 3 or not re.search(r"[A-Za-z]", name):
        return None
    look_in = data.get("look") if isinstance(data.get("look"), dict) else data
    look = {}
    for part, options in LOOK.items():
        value = str(look_in.get(part, "")).lower().strip()
        look[part] = value if value in options else options[0]
    kind = str(data.get("kind", "")).lower()
    return {"name": name, "about": re.sub(r"\s+", " ", str(data.get("about") or "")).strip()[:140],
            "kind": kind if kind in OWN_KINDS else "restful", "look": look}


def activity_effects(activity, keep):
    """How an activity moves its needs, given what it has built (a forge eases heavy work)."""
    effects = dict(ACTIVITY_EFFECTS.get(activity) or outdoors.EFFECTS.get(activity, {}))
    if activity in ("repair", "craft", "raise") and building_works(keep, "forge") and effects.get("rest", 0) < 0:
        effects["rest"] = round(effects["rest"] * FORGE_EASE, 1)
    return effects


def place_rates(keep):
    """Per-minute effects of staying in each building it has finished."""
    out = {}
    for b in finished_buildings(keep or {}):
        rates = STRUCTURES[b["key"]]["rates"] if b.get("key") in STRUCTURES else OWN_KINDS.get(b.get("kind"), {})
        if damaged(keep, b["place"]):       # harmed: only half the good of it until it is mended
            rates = {k: round(v * .5, 4) if v > 0 else v for k, v in rates.items()}
        out[b["place"]] = dict(rates)
    return out


def rates_for(keep, t=None):
    """NEED_RATES as they are for it at time t (now if not given). With the outdoors open, the log
    pile then decides how warm the fire is (outdoors.fire_factor); before, a working woodshed gave
    a flat bonus."""
    rates = {k: dict(v) for k, v in NEED_RATES.items()}
    if keep and outdoors.is_open():
        rates["fire"]["warmth"] = round(rates["fire"]["warmth"] * outdoors.fire_factor(keep, t), 4)
    elif keep and building_works(keep, "woodshed"):
        rates["fire"]["warmth"] = round(rates["fire"]["warmth"] * WOODSHED_FIRE, 4)
    return rates


def pick_repair(keep, wanted):
    """Which job a repair session goes to: the one it named, else damage, else work under way."""
    wanted = (wanted or "").lower()
    jobs = repair_jobs(keep)
    if not jobs:
        return None
    key = next((k for k in jobs if k in wanted), None)
    key = key or next((k for k in jobs if damaged(keep, k)), None)
    return key or next((k for k in jobs if keep["repairs"].get(k, 0) > 0), jobs[0])


def repair(keep, wanted):
    """Do one session's work on a repair, or on damage a being did. Returns (key, finished_now)
    or (None, False)."""
    key = pick_repair(keep, wanted)
    if not key:
        return None, False
    if damaged(keep, key):
        keep["damage"][key]["left"] -= 1
        if keep["damage"][key]["left"] <= 0:
            del keep["damage"][key]
            return key, True
        return key, False
    keep["repairs"][key] += 1
    return key, repaired(keep, key)


def validate_design(data):
    """Clean up an object the knight designed. Returns a safe design or None."""
    if not isinstance(data, dict):
        return None
    parts = []
    for raw in (data.get("parts") or [])[:MAX_PARTS]:
        if not isinstance(raw, dict):
            continue
        shape = str(raw.get("shape", "")).lower()
        if shape not in SHAPES:
            continue
        size = _numbers(raw.get("size"), SHAPES[shape], 0.005, 2.0, 0.1)
        pos = _numbers(raw.get("pos"), 3, -2.0, 3.0, 0.0)
        rot = _numbers(raw.get("rot"), 3, -7.0, 7.0, 0.0)
        color = str(raw.get("color", ""))
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            color = "#8a8a8a"
        parts.append({"shape": shape, "size": size, "pos": pos, "rot": rot, "color": color})
    if not parts:
        return None
    placement = str(data.get("placement", "floor")).lower()
    return {"name": str(data.get("name") or "a nameless thing")[:60],
            "about": str(data.get("about") or "")[:160],
            "placement": placement if placement in PLACEMENTS else "floor",
            "parts": parts}


def _numbers(value, count, low, high, default):
    if not isinstance(value, (list, tuple)):
        value = []
    out = []
    for i in range(count):
        try:
            v = float(value[i])
            v = default if not math.isfinite(v) else v
        except (IndexError, TypeError, ValueError):
            v = default
        out.append(round(max(low, min(high, v)), 4))
    return out


# --------------------------------------------------------------------------
# Needs
# --------------------------------------------------------------------------

def load_needs(world: Path):
    needs = _load(world / "needs.json", {})
    for n in NEEDS:
        needs.setdefault(n, 70.0)
    return needs


def save_needs(world: Path, needs):
    needs["updated"] = _now().replace(microsecond=0).isoformat()
    _save(world / "needs.json", needs)


def change(needs, deltas, keep=None):
    for name, delta in deltas.items():
        if name == "warmth" and delta > 0 and keep and intact(keep, "hearth"):
            delta *= HEARTH_WARMTH
        if name == "inspiration" and delta > 0 and keep and intact(keep, "window"):
            delta *= WINDOW_INSPIRATION
        if delta > 0 and needs[name] > SATURATE_ABOVE:
            delta *= max(SATURATE_MIN, (100 - needs[name]) / (100 - SATURATE_ABOVE))
        needs[name] = round(max(0.0, min(100.0, needs[name] + delta)), 1)


# How its needs move between wake-ups, per minute of the plan it plays out. This is the one
# place to turn things up or down; the 3D keep reads the same numbers (via state.json) so
# its bars move live in step with what the knight will feel when it next wakes.
NEED_RATES = {
    "sleep":   {"rest": .35, "warmth": -.05, "inspiration": .06},   # sleep restores rest, clears the head
    "fire":    {"warmth": .25, "rest": .05},                        # sitting or working by the fire
    "away":    {"rest": -.04, "warmth": -.2},                       # anywhere else, roof still open
    "away_roofed": {"rest": -.04, "warmth": -.08},                  # anywhere else, roof mended
    "work":    {"rest": -.03},                                      # extra, for hands-on work
    "gaze":    {"inspiration": .06},                                # gazing or reading (extra)
    "dozing":  {"rest": .04, "warmth": .03},                        # after the plan ran out, by the fire
}
# Spirit settles back toward this, by this share of the distance each hour, unless something
# lifts it (a letter, a finished repair, a creation it's glad of) or lowers it.
SPIRIT_HOME = 55.0
# Gains get smaller near the top (going from 90 to 100 is harder than from 40 to 50), so
# its needs don't sit pinned at 100. Above this level a gain is scaled down, to no less
# than SATURATE_MIN of its size.
SATURATE_ABOVE = 60.0
SATURATE_MIN = 0.25
SPIRIT_SETTLE_PER_HOUR = 0.06
DRIFT_MAX_HOURS = 48


def drift(needs, minutes):
    """The slow pull of time, whatever it was doing: spirit eases back toward the middle."""
    hours = max(0.0, min(DRIFT_MAX_HOURS, minutes / 60))
    if hours <= 0:
        return
    gap = needs["spirit"] - SPIRIT_HOME
    needs["spirit"] = round(SPIRIT_HOME + gap * (1 - SPIRIT_SETTLE_PER_HOUR) ** hours, 1)


def exposure(step, keep):
    """How much of the weather reaches it: none by the fire, in its buildings or under a mended
    roof; half in the hall while the roof is open; all of it out in the courtyard or on the tower."""
    place = step.get("place") or ""
    if place == "fire" or place in place_rates(keep):
        return 0.0
    if place in BASE_PLACES:
        return 0.0 if intact(keep, "roof") else .5
    return 1.0


def step_rates(step, keep, period=None, t=None):
    """The per-minute effect of one step of its plan (in the weather of that time; t: when, for the
    log pile and the season)."""
    action, place = step.get("action"), step.get("place")
    base, inside = rates_for(keep, t), place_rates(keep)
    if action == "sleep":
        rates = dict(base["sleep"])
    elif place in outdoors.OUT:          # out at the forest edge or the lake (full weather, below)
        rates = outdoors.rates(place, t)
    elif place == "fire":
        rates = dict(base["fire"])
    elif place in inside:
        rates = dict(inside[place])
    else:
        rates = dict(base["away_roofed" if intact(keep, "roof") else "away"])
    extras = []
    if action == "work":
        extras.append(base["work"])
    if action in ("gaze", "read"):
        extras.append(base["gaze"])
    for extra in extras:
        for name, value in extra.items():
            rates[name] = rates.get(name, 0) + value
    for name, value in weather.deltas(period, exposure(step, keep), action == "sleep").items():
        rates[name] = rates.get(name, 0) + value
    return rates


def _overlap_minutes(a0, a1, b0, b1):
    return max(0.0, (min(a1, b1) - max(a0, b0)).total_seconds() / 60)


def live_out_plan(needs, plan, keep, sky=None, until=None):
    """Apply the effects of the plan it has played out since it last woke.

    Only the stretch not yet counted: a light check-in or a night's sleep in between
    catches its needs up and marks the plan with applied_until, so the same hours are
    never counted twice. until: count no further than this (now if not given)."""
    try:
        start = dt.datetime.fromisoformat(plan["start"])
    except (KeyError, TypeError, ValueError):
        return
    now, counted_from = until or _now(), start
    try:
        counted_from = max(start, dt.datetime.fromisoformat(plan["applied_until"]))
    except (KeyError, TypeError, ValueError):
        pass
    t = start
    for step in plan.get("steps", []):
        end = t + dt.timedelta(minutes=step.get("minutes", 20))
        m = _overlap_minutes(t, end, counted_from, now)
        if m > 0:
            mid = max(t, counted_from) + dt.timedelta(minutes=m / 2)
            change(needs, {k: v * m for k, v in step_rates(step, keep, weather.at(sky, t), mid).items()}, keep)
        t = end
    m = _overlap_minutes(t, now, counted_from, now)   # dozed by the fire after the plan ran out
    if m > 0:
        change(needs, {k: v * m for k, v in NEED_RATES["dozing"].items()}, keep)


def describe_needs(needs):
    words = {
        "rest": ["exhausted", "weary", "rested enough", "well rested"],
        "warmth": ["chilled to the bone", "cold", "comfortable", "warm"],
        "inspiration": ["dry of ideas", "uninspired", "a little inspired", "brimming with ideas"],
        "spirit": ["low in spirit", "subdued", "steady", "in high spirits"],
    }
    parts = [f"{n} {round(needs[n])}/100 ({words[n][min(3, int(needs[n] // 25))]})" for n in NEEDS]
    return ("How you feel in body and spirit: " + ", ".join(parts) + ". These are feelings, "
            "not orders: you may rest when weary, or push through if something matters more.")


# --------------------------------------------------------------------------
# What the 3D keep reads
# --------------------------------------------------------------------------

def _lines(path: Path):
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return rows


def export_state(world: Path, docs: Path):
    """Everything the 3D keep needs, in one small file next to the website."""
    memory = _load(world / "memory.json", {})
    keep = load_keep(world)
    gallery = _load(world / "gallery.json", [])
    needs = load_needs(world)
    state = {
        "identity": _load(world / "identity.json", {}),
        "plan": _load(world / "plan.json", {}),
        "status": _load(world / "status.json", {}),
        "needs": {n: needs[n] for n in NEEDS},
        "needs_prev": needs.get("previous"),  # at the start of its last wake-up, for the ▲▼ marks
        "needs_at": needs.get("updated"),
        # the same rules the knight lives by, so the keep can move the bars live
        "needs_model": {"rates": rates_for(keep), "place_rates": place_rates(keep), "spirit_home": SPIRIT_HOME,
                        "spirit_settle_per_hour": SPIRIT_SETTLE_PER_HOUR,
                        "drift_max_hours": DRIFT_MAX_HOURS, "hearth_warmth": HEARTH_WARMTH,
                        "saturate_above": SATURATE_ABOVE, "saturate_min": SATURATE_MIN,
                        "window_inspiration": WINDOW_INSPIRATION,
                        **({"outside_rates": {p: outdoors.rates(p) for p in outdoors.OUT}} if outdoors.is_open() else {})},
        "keep": {"repairs": {k: {"done": keep["repairs"][k], "needed": v["needed"],
                                 **({"damaged": True} if damaged(keep, k) else {})} for k, v in REPAIRS.items()},
                 "damage": {k: v.get("how", "") for k, v in keep.get("damage", {}).items()},
                 "objects": keep["objects"][-16:],
                 # its courtyard buildings, finished or under way, and where each one stands
                 "buildings": [{k: b.get(k) for k in ("key", "name", "about", "place", "plot", "done", "needed",
                                                      "kind", "look", "finished")} for b in keep.get("buildings", [])],
                 "plots": PLOTS},
        "places": places(keep),
        "gallery": [{"file": g["file"], "title": g["title"], "time": g["time"]} for g in gallery[-7:]],
        "projects": [{"slug": p["slug"], "title": p["title"], "status": p.get("status", "")}
                     for p in (memory.get("projects") or [])][-14:],
        "writings": [{"title": w["title"], "form": w.get("form", "")} for w in _lines(world / "writings.jsonl")[-6:]],
        "interests": list((memory.get("interests") or {}).keys())[:5],
        # what visitors left: candles tonight / knocks today, the gifts it kept, what it left back
        "visits": {**_load(world / "visits.json", {}), "seen_until": memory.get("visits_seen_until")},
        **possessions.view(_load(world / "gifts.json", [])),
        "gate": _load(world / "gate.json", [])[-1:],
        # several failed check-ins in a row (a broken model, key or network): the pages say so
        "health": {k: v for k, v in _load(world / "health.json", {}).items() if k in ("unwell", "failing_since")},
        # the sky over the keep, a day either side, and how it moves the bars
        "weather": weather.export(world),
        # small life about the keep (crows, hares, an owl...): the same for everyone, an hour at a time
        "animals": animals.export(weather.load(world)),
        # beings at the keep now or soon, and how much it can see (only once creatures are switched on)
        **({"creatures": c} if (c := creatures.export(world)) else {}),
        # outside the walls (once open): the log pile and how fast it burns, timber, stumps, his catch book
        **({"outside": o} if (o := outdoors.export(keep, world)) else {}),
        "exported": _now().replace(microsecond=0).isoformat(),
    }
    _save(docs / "data" / "state.json", state)
    return state
