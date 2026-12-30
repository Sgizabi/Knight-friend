"""Encounters: when a being comes, what Rooken can do, and what happens. No AI here: fair rules.

His own mind chooses what he does (knight.py, Knight.encounter); these rules settle what comes
of it, so the AI never writes either side a win. They weigh the being's nature and its mood
this visit, how rested and warm he is, whether he prepared, their history, whether what he did
happens to use the being's weakness or offer what it likes, and chance.

The floor (DESIGN.md section 5): he is never killed. A being can push a need only so low,
injuries never stack past a set level and heal in days, damage is repairable and limited each
week, losses are capped and can be won back, and he is woken at night only so often.
"""

import datetime as dt
import json
import random
import re
from pathlib import Path

import beings
import creatures
import life
import kin
import neighbours
import people
import wake_store

FLOOR = 25                  # a being can push a need no lower than this
INJURIES_MOST = 2           # injuries at once
# Out at the forest edge or the lake (outdoors.py): nothing to fall back on, so it goes worse for him
OUT_BAD = .1                # added to the chance it goes badly
OUT_DRIVE = .75             # driving it off works this much as well (no gate to slam, no fire to wave)
OUT_HURT_DANGER = 1         # lesser beings can hurt him too out there (at the keep: danger 2 and up)
OUT_DROP = .5               # a bad turn that doesn't hurt him: getting away, he may leave the day's work behind
SEVERITY_MOST = 3           # their total severity
DAMAGE_PER_WEEK = 1         # damaging visits in seven days (and so never more than one building at a time)
LOSSES_PER_WEEK = 1         # things taken in seven days
NIGHT_WAKES_PER_WEEK = 2    # nights a week a being may wake him
STEPS_MOST = 3              # decisions in one encounter
GRACE_MINUTES = 20          # a queued being's stay is stretched by this long, once, before it is glimpsed
NOTICE_BEFORE = 20          # minutes before it arrives that the signs begin
GIFT_CHANCE = .35
WIN_BACK_CHANCE = .6
HEAL_DAYS = {1: (2, 3), 2: (3, 5)}
# So no answer works forever (beings.MORE_WEAKNESSES, FAILS_IN, LEARNS):
DEEP_AFTER = 5              # meetings with a kind before its deep weakness can show itself
HALF_LIFE_DAYS = 90         # a grown being's wariness halves every 90 days
WISE_MOST = .85             # however used to a trick it gets, it never works less than this well... (1 - this)
MARK_WISDOM = {"young": .3, "old": 1.25, "scarred": 1.25}   # the young don't know his tricks; the old and scarred do
AGE_MEMORY = {"young": .5, "old": 2.0}     # and the old hold on to what they know twice as long
CUNNING_CUT = .6            # a quick learner that comes ready for his last answer blunts it this much
TOOL_BONUS = .08            # using something he made for the keep
HELP_GOOD = .03             # each visitor helping against a hostile or nuisance being (up to visitors.HELP_FULL = 5):
HELP_BAD = .05             #   +.03 to the good chance and 5% off the bad one: at most +.15 and x.75
LIKES_SHARE = .6            # each individual cares for about this share of what its kind likes

# (good, bad) for each nature and choice; the rest of the chance is "nothing much happens".
# What "good" means depends on the choice: wonder when watching, accepted when offering,
# gone when driving it off, nothing harmed when sheltering.
ODDS = {
    "gentle":    {"watch": (.55, 0), "approach": (.6, .03), "offer": (.75, 0), "speak": (.5, 0), "hide": (0, 0),
                  "prepare": (0, 0), "drive_off": (.85, 0), "leave": (.15, 0)},
    "neutral":   {"watch": (.45, .05), "approach": (.4, .15), "offer": (.5, .05), "speak": (.4, .05), "hide": (0, .03),
                  "prepare": (0, 0), "drive_off": (.5, .3), "leave": (.15, .05)},
    "courteous": {"watch": (.3, .05), "approach": (.5, .05), "offer": (.7, .03), "speak": (.7, .03), "hide": (0, .1),
                  "prepare": (0, 0), "drive_off": (.5, .35), "leave": (.1, .05)},
    "proud":     {"watch": (.3, .2), "approach": (.3, .3), "offer": (.6, .15), "speak": (.55, .15), "hide": (0, .25),
                  "prepare": (0, 0), "drive_off": (.3, .55), "leave": (.1, .25)},
    "nuisance":  {"watch": (.2, .5), "approach": (.35, .3), "offer": (.65, .1), "speak": (.2, .4), "hide": (.1, .35),
                  "prepare": (.3, .15), "drive_off": (.55, .25), "leave": (.05, .55)},
    "hostile":   {"watch": (.25, .4), "approach": (.1, .55), "offer": (.1, .45), "speak": (.1, .45), "hide": (.3, .15),
                  "prepare": (.35, .1), "drive_off": (.45, .4), "leave": (.05, .5)},
}

SAYS = {   # what happened, in plain words; "+" adds how this being answers (beings.REACTS)
    ("watch", "good"): "You watch, and it lets you. +",
    ("watch", "neutral"): "You watch. It goes on with whatever it came for.",
    ("watch", "bad"): "You watch. +",
    ("approach", "good"): "You go closer, and it allows it. +",
    ("approach", "neutral"): "You go closer. It keeps its distance.",
    ("approach", "bad"): "You go closer. +",
    ("offer", "good"): "It seems to accept what you offer. +",
    ("offer", "neutral"): "It pays no attention to what you offer.",
    ("offer", "bad"): "Your offering doesn't go down well. +",
    ("speak", "good"): "It seems to listen. +",
    ("speak", "neutral"): "You speak; if it hears, it gives no sign.",
    ("speak", "bad"): "Your voice sets it off. +",
    ("hide", "good"): "You shelter, and it passes without harming anything.",
    ("hide", "neutral"): "You shelter. It is still out there; you can hear it.",
    ("hide", "bad"): "You shelter, but outside it does as it likes. +",
    ("prepare", "good"): "You get ready in time.",
    ("prepare", "neutral"): "You do what you can before it comes.",
    ("prepare", "bad"): "You are still getting ready when it comes. +",
    ("drive_off", "good"): "It gives way, and goes.",
    ("drive_off", "neutral"): "It backs off a little, but doesn't leave.",
    ("drive_off", "bad"): "It doesn't give way. +",
    ("leave", "good"): "You carry on, and in time it goes on its way.",
    ("leave", "neutral"): "You carry on, aware of it the whole time.",
    ("leave", "bad"): "You carry on, and it takes its chance. +",
}
STANCE_SAYS = {   # how the first being treats the second, as he would see it
    "team up": "The two of them seem to be working together.", "rival": "They are plainly rivals; each keeps the other in view.",
    "squabble": "The two of them are squabbling, snapping and circling.", "ignore": "Neither pays the other any mind.",
    "avoid": "It keeps well clear of the other.", "flee": "It is trying to get away from the other.",
    "chase off": "It is set on driving the other away.", "follow": "It follows the other, keeping close.",
    "compete": "They seem to be after the same thing.", "steal from": "It keeps edging toward whatever the other has.",
    "uneasy truce": "They keep an uneasy peace between them.", "size up": "They are sizing each other up.",
}
DISTRACTED = {"rival", "squabble", "compete", "chase off", "steal from"}   # busy with each other: a chance for him
TOGETHER = {"team up"}                                                     # hunting together: harder for him


def partner_note(lead_kind, lead_entry, kind, stance):
    """A bestiary note for the one that came along, when he never met it on its own: what he saw,
    with his own name for the one it came with (no words put in his mouth: the note says only what
    the scene showed him)."""
    lead = lead_entry.get("name") or "the one it came with"
    looks = character(kind).get("looks") or "something else"
    return f"Seen with {lead}: {looks[0].upper() + looks[1:]}. {STANCE_SAYS.get(stance, '')}".strip()

WEAKNESS_SAYS = "It stops short: whatever you did, it works on it. +"
PEOPLE_SAYS = {   # the same outcomes, said of a person ({n}: their name); "+" adds how they answer (beings.REACTS)
    ("watch", "good"): "You watch from the wall, and {n} is easy about it. +", ("watch", "neutral"): "You watch. {n} goes on with what they came for.",
    ("watch", "bad"): "You only watch, and {n} seems uneasy about it. +",
    ("approach", "good"): "You go up to the wall, and {n} comes closer to talk. +", ("approach", "neutral"): "You go up to the wall. {n} stays where they are.",
    ("approach", "bad"): "You go up to the wall. +",
    ("offer", "good"): "{n} is glad of what you offer. +", ("offer", "neutral"): "{n} thanks you, but doesn't take it.",
    ("offer", "bad"): "Your offer doesn't go down well with {n}. +",
    ("speak", "good"): "{n} listens, and talks back readily. +", ("speak", "neutral"): "You talk a little; {n} answers politely, no more.",
    ("speak", "bad"): "{n} takes what you said the wrong way. +",
    ("hide", "good"): "You stay inside, and after a while {n} goes on along the road.", ("hide", "neutral"): "You stay inside. {n} waits a while by the wall.",
    ("hide", "bad"): "You stay inside. {n} calls over the wall, puzzled, then gives up. +",
    ("prepare", "good"): "You get ready before they reach the keep.", ("prepare", "neutral"): "You do what you can before they reach the keep.",
    ("prepare", "bad"): "They reach the wall while you are still getting ready.",
    ("drive_off", "good"): "{n} takes the hint, and goes on along the road.", ("drive_off", "neutral"): "{n} steps back from the wall, but doesn't leave yet.",
    ("drive_off", "bad"): "{n} doesn't take kindly to being sent off. +",
    ("leave", "good"): "You carry on, and in time {n} goes on along the road.", ("leave", "neutral"): "You carry on; {n} lingers by the wall a while.",
    ("leave", "bad"): "You carry on, and {n} goes off looking hurt. +",
}


def _now():
    return dt.datetime.now(dt.timezone.utc)


def _iso(t):
    return t.replace(microsecond=0).isoformat()


def _parse(s):
    try:
        return dt.datetime.fromisoformat(s)
    except (TypeError, ValueError):
        return None


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _lines(path):
    out = []
    try:
        for line in path.read_text(encoding="utf-8").split("\n"):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    except OSError:
        pass
    return out


def character(kind):
    return beings.CHARACTERS.get(kind, {})


# --- his body: injuries that heal ------------------------------------------------------

def load_body(world: Path):
    body = _load(world / "body.json", {})
    body.setdefault("injuries", [])
    return body


def save_body(world: Path, body):
    (world / "body.json").write_text(json.dumps(body, indent=2, ensure_ascii=False), encoding="utf-8")


def heal(body, now=None):
    """Injuries heal on their own in a few days. Returns what has healed."""
    now = now or _now()
    healed = [i for i in body["injuries"] if _parse(i.get("heals")) and _parse(i["heals"]) <= now]
    body["injuries"] = [i for i in body["injuries"] if i not in healed]
    return healed


def severity(body):
    return sum(i.get("severity", 1) for i in body["injuries"])


def describe_body(body, now=None):
    now = now or _now()
    if not body["injuries"]:
        return ""
    parts = []
    for i in body["injuries"]:
        days = max(0, (_parse(i["heals"]) - now).total_seconds() / 86400) if _parse(i.get("heals")) else 1
        when = "nearly healed" if days < 1 else "healing, a day or two more" if days < 2.5 else "healing, a few days more"
        parts.append(f"{i['what']} ({when})")
    return "Your body: " + "; ".join(parts) + ". Heavy work tires you more until it heals."


def work_strain(body):
    """Extra rest heavy work costs while injured (one-off, per session of work)."""
    return -3 * min(SEVERITY_MOST, severity(body))


# --- what has happened lately (for the weekly caps) --------------------------------------

def recent(world: Path, days=7, now=None):
    now = now or _now()
    return [e for e in _lines(world / "encounters.jsonl")
            if _parse(e.get("time")) and now - _parse(e["time"]) < dt.timedelta(days=days)]


def record(world: Path, entry):
    with (world / "encounters.jsonl").open("a", encoding="utf-8") as f:
        f.write(wake_store.json_line(entry))


# --- when he meets one --------------------------------------------------------------------

def is_loud(kind):
    k = creatures.KINDS.get(kind, {})
    return bool(character(kind).get("loud")) or k.get("nature") == "hostile"


def partner_present(a, partner, now):
    """A linked independent visitor may arrive later or have already left.
    Legacy companions share one meeting, even with staggered arrivals."""
    if not partner or partner.get("cancelled") or partner.get("slept"):
        return False
    if (partner.get("met") or {}).get("outcome") == "driven off by visitors":
        return False
    if a.get("companion") or partner.get("companion"):
        return True
    start, end = _parse(partner.get("start")), _parse(partner.get("end"))
    return bool(start and end and start <= now < end)


def due(world: Path, asleep=False, now=None, *, queue=True):
    """The being he should meet at this check-in, if any: one that is here or whose signs have
    begun, not yet met. The earliest one first, so a second being is met after the first, in
    order, on the next check. Asleep, only a loud or hostile one wakes him, and only so many
    nights a week. A being that is due is marked queued, so settle() gives it a grace window
    instead of calling it merely glimpsed while it waits for him."""
    if not creatures.enabled():
        return None
    now = now or _now()
    state = creatures.load(world)
    by_id = {x["id"]: x for x in state["appearances"]}
    waiting = []
    for a in creatures.current(state, now, ahead_minutes=NOTICE_BEFORE):
        if a.get("met") or a.get("slept") or a["kind"] not in creatures.KINDS or not leads(a, by_id):
            continue                                   # (the other one in a meeting is met with it)
        if a.get("glance"):
            continue                                   # only seen, never met (the Parent walking by: neighbours.py)
        if _parse(a["end"]) - now < dt.timedelta(minutes=5):
            continue                                   # all but gone
        if asleep:
            wakes = sum(1 for e in recent(world, now=now) if e.get("woke"))
            partner = by_id.get(a.get("with"))
            loud = is_loud(a["kind"]) or (partner_present(a, partner, now) and is_loud(partner["kind"]))
            if not loud or wakes >= NIGHT_WAKES_PER_WEEK:
                continue
        waiting.append(a)
    if not waiting:
        return None
    waiting.sort(key=lambda a: _parse(a["start"]) or now)
    first = waiting[0]
    if queue and not first.get("queued"):
        first["queued"] = True
        first["queued_at"] = _iso(now)
        (world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return first


def settle(world: Path, asleep_at, now=None):
    """Settle a saved schedule on its own, outside the planning and witnessing pass."""
    state = creatures.load(world)
    news = settle_ended(state, asleep_at, now or _now(), creatures.load_bestiary(world)["step"])
    (world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
    return news


def settle_ended(state, asleep_at, now, seeing):
    """Beings that came and went without a meeting: slept through (he finds what they left in
    the morning), or only glimpsed. A being that was queued to meet him gets one grace window
    first: its stay is stretched by twenty minutes, and only if he still hasn't met it by
    then is it called glimpsed. asleep_at(t): was he asleep then. Returns what he'll know."""
    news = []
    for a in state["appearances"]:
        end = _parse(a.get("end"))
        if a.get("met") or a.get("slept") or a.get("cancelled") or not end or end > now or a["kind"] not in creatures.KINDS:
            continue
        if a.get("witnessed") is not None:
            continue                                   # already counted before encounters existed
        if a.get("queued") and not a.get("grace_used"):
            a["grace_used"] = True                     # one more chance: twenty minutes longer
            a["queued"] = False
            end += dt.timedelta(minutes=GRACE_MINUTES)
            a["end"] = _iso(end)
            if end > now:
                continue
        c = character(a["kind"])
        if a.get("seen") is False:
            continue
        if asleep_at(_parse(a["start"])):
            a["slept"], a["seen"] = True, False
            if c.get("trace"):
                news.append({"time": a["start"], "kind": a["kind"],
                             "text": f"You slept through it. On waking you found {c['trace']}."})
        elif a.get("glance"):                          # only seen (the Parent walking by, the Long Walk): the plain facts of it
            a["met"] = {"outcome": "glimpsed"}
            news.append({"time": a["start"], "kind": a["kind"],
                         "text": neighbours.sighting_text(a, seeing) if a.get("nb") else c.get("sighting") or f"You saw {c.get('looks', 'something strange')}."})
        else:
            a["met"] = {"outcome": "glimpsed"}
            news.append({"time": a["start"], "kind": a["kind"], "text": f"You glimpsed {c.get('looks', 'something strange')}, and then it was gone."})
    later = neighbours.later_news(state, now)          # what he finds out only now (the knock from inside...)
    news += later
    return news


def phase(a, now=None):
    return "signs" if (now or _now()) < _parse(a["start"]) else "here"


def form_of(a):
    return (a.get("variant") or {}).get("kind", "")


def is_person(a):
    return creatures.KINDS.get(a["kind"], {}).get("lane") == "road"


def is_neighbour(a):
    return neighbours.is_nb(a)


def person_scene(a, entry, ph, history):
    """Someone on the road: who they are, as he would see it (and their name, once they give it)."""
    c, p, form = character(a["kind"]), a.get("person") or {}, form_of(a)
    lines = [] if history else [f"{s[0].upper()}{s[1:]}." for s in c.get("signs", [])[:1]]
    if ph != "here":
        return " ".join(lines + ["Whoever it is hasn't reached the keep yet."])
    known = bool((entry or {}).get("count"))
    if known and p.get("name"):
        lines.append(f"It is {p['name']} again" + (f", {p['who']}" if p.get("who") else "") + ".")
    lines.append(f"You see {c['looks']}.")
    form_look = beings.FORM_LOOKS.get(a["kind"], {}).get(form)
    if form_look and not (known and a["kind"] == "pedlar"):
        lines.append(form_look)
    if people.describe(p):
        lines.append(people.describe(p))
    if p.get("name") and not known:
        lines.append(f"They give their name as {p['name']}.")
    wares = [w for w in (a.get("wares") or []) if w not in (a.get("sold") or [])]
    if wares:
        lines.append("Laid out on their cloth: " + ", ".join(wares[:-1]) + (" and " if len(wares) > 1 else "") + wares[-1] + ".")
    elif a.get("wares"):
        lines.append("Their cloth is empty now: you have had everything they brought.")
    if a.get("regard", 0) < 0 or (entry or {}).get("regard", 0) < 0:
        lines.append("They keep a little back from the wall, warier than before.")
    return " ".join(lines)


def looks_of(kind, seeing):
    c = character(kind)
    return c.get("looks_seeing") if seeing >= 2 and c.get("looks_seeing") else c.get("looks", "something strange")


def which_one(a, seeing):
    """After a meeting with two beings: which of them his name and note are for (else he names the pair)."""
    if not a.get("with_kind") or is_person(a) or is_neighbour(a):
        return ""
    return f"Two of them were here. This record is about one: {looks_of(a['kind'], seeing)}. The other is a separate being.\n"


def scene(a, entry, seeing, ph, history, best=None):
    """What he notices, in plain words: signs first, then the being itself."""
    kind, c = a["kind"], character(a["kind"])
    if is_person(a):
        return person_scene(a, entry, ph, history)
    if is_neighbour(a):
        return neighbours.scene(a, entry, seeing, ph, history, best)
    if kin.is_kin(a):
        return kin.scene(a, ph, history)
    lines = []
    if not history:
        if a.get("arrival") == "meteor":
            lines.append("A streak of light crosses the sky and something comes down on the plain with a thud you feel in your chest.")
        elif a.get("arrival") == "ship":
            lines.append("A pale light comes down over the hills, without a sound.")
        lines += [f"{s[0].upper()}{s[1:]}." for s in c.get("signs", [])[:2]]
    if ph == "here":
        lines.append(f"Then you see it: {looks_of(kind, seeing)}.")
        age, mark = age_of(a), (a.get("variant") or {}).get("mark")
        if a.get("individual") and not age and (size := creatures.adult_size(a.get("variant") or {})):
            lines.append(f"A {size} adult of its kind.")
        if age:
            own = beings.AGE_LOOKS.get(a["kind"], {}).get(age)
            lines.append(f"This one is {age}: {own}." if own else
                         {"old": "This one is old: bigger, worn, slower.", "young": "This one is young: small and quick."}[age])
        form = beings.FORM_LOOKS.get(a["kind"], {}).get((a.get("variant") or {}).get("kind", ""))
        if form:
            lines.append(form)
        others = ((best or {}).get("kinds") or {}).get(kind) if a.get("individual") else None   # (seen others: he can tell)
        if mark == "scarred" and ((entry and entry.get("count")) or (others and others.get("count"))):
            lines.append("This one has an old scar.")
        if a.get("chain"):
            n = a["chain"]
            lines.append("They are at the wall now." if a.get("last") else
                         f"It is the {['', 'first', 'second', 'third', 'fourth', 'fifth'][min(n, 5)]} time; closer than before.")
        if a.get("regard", 0) < 0:
            lines.append("They keep well back, warier than before.")
        elif a.get("regard", 0) > 0:
            lines.append("They come closer than before, as if they remember you.")
        if c.get("voice"):
            lines.append("It looks as if it could talk.")
        if a.get("with_kind"):
            o = character(a["with_kind"])
            lines.append(f"And it is not alone: {o.get('looks', 'something else')}. {STANCE_SAYS.get(a.get('stance'), '')}")
        if a.get("with_met"):
            lines.append("The other one is here too, and you have met it already.")
    else:
        lines.append("Whatever it is hasn't come into sight yet.")
    return " ".join(lines)


def meeting_entry(a, group, state):
    """Only a direct meeting can start a personal record. Old visits have
    no identity. Passing individuals keep their own state just for this visit."""
    if not a.get("individual"):
        return group
    return state.get("individuals", {}).get(a["individual"], {}) if creatures.resident(a) else {}


def remember_meeting(a, state, entry):
    """Called after at least one face-to-face step. The ordinary count and
    seeing points still belong to witness(), including ordinary glimpses."""
    if creatures.resident(a):
        entry.setdefault("first", a["start"])
        entry["last"] = a["start"]
        entry["count"] = entry.get("count", 0) + 1
        state.setdefault("individuals", {})[a["individual"]] = entry


def last_reasons(row, where="keep"):
    """Every reason to come back that the last meeting itself bears out. Each is read by the being ("you came for: ...")
    and can be told to Rooken ("what it seems to want: ..."), so each is true for both: 'it' is the being, 'he' is him."""
    steps = [s for s in row.get("steps", []) if not s.get("signs")]
    did = {}                                       # what he chose -> how it went, the last time he did it
    for s in steps:
        did["watch" if s.get("fallback") else s.get("choice")] = s.get("result")
    why = [f"more like {s['loss']['name']}, which it took last time" for s in steps if (s.get("loss") or {}).get("name")]
    why += [f"to see whether he still has {re.sub('^an? ', 'the ', s['gift'].split(',')[0])} it left him last time"
            for s in steps if s.get("gift")]
    if "offer" in did:
        why.append("another gift like the one he gave it last time" if any(
            s.get("choice") == "offer" and s.get("result") == "good" for s in steps) else "what he offered it last time")
    if "drive_off" in did:
        why.append("to try again, more carefully, after he drove it off last time" if did["drive_off"] == "good" else
                   "to see whether he tries to drive it off again")
    if "hide" in did and row.get("where", "keep") == "keep":
        why.append("a look inside, since he shut himself in last time")
    if "speak" in did:
        why.append("to hear him speak to it again")
    if "approach" in did:
        why.append("to see whether he comes closer to it again")
    if did and set(did) <= {"watch", "leave"}:
        why.append("to see whether he does more than watch this time" if "watch" in did else
                   "to see whether he takes any notice of it this time")
    if row.get("where") in AWAY and where == "keep":
        why.append(f"to see where he lives, after meeting him at the {'lake' if row['where'] == 'lake' else 'forest edge'} last time")
    return why


def recall_reason(a, rows):
    """A returning being that came for "something it saw last time": what that was, from its own last meeting, so
    neither its mind nor Rooken is left to make it up. One true reason, the same however often this visit is tried."""
    if a.get("drive") != creatures.LAST_TIME or not a.get("individual"):
        return
    last = next((r for r in reversed(rows) if r.get("individual") == a["individual"]
                 and any(not s.get("signs") for s in r.get("steps", []))), {})
    why = last_reasons(last, a.get("where") or "keep")
    a["drive"] = random.Random(f"{a.get('id')}:last").choice(why) if why else "shiny things"


def of_its_kind(group, own=None):
    """What he knows of a kind whose members he tells apart. own: the record of the one in front of him, once he can
    see it, {} for a stranger: what follows is then only what others taught him. None: only its signs are here, so
    nothing says which of them is coming."""
    mine = own or {}
    others = own is not None
    def fresh(key):
        return [str(x).rstrip(" .") for x in group.get(key) or [] if x not in (mine.get(key) or [])]
    n = group.get("count") or 0      # (glimpses too, and he can't say which of them he glimpsed: so never "others")
    parts = [f"You have seen {'its' if others else 'this'} kind before ({n} time{'s' if n != 1 else ''})."] if n > (mine.get("count") or 0) else []
    if group.get("note") and group["note"] != mine.get("note"):
        parts.append(f"Your latest note on {'another' if others else 'one'} of them: {group['note'].rstrip(' .')}.")
    for key, few, says in (("tells", slice(3), "You've noticed of the kind"),
                           ("worked", slice(-3, None), f"What has worked with {'others' if others else 'them'}"),
                           ("failed", slice(-3, None), f"What hasn't worked with {'others' if others else 'them'}")):
        if fresh(key):
            parts.append(f"{says}: {'; '.join(fresh(key)[few])}.")
    return " ".join(parts)


def knowledge(entry, person=False, *, group=None):
    """What he knows about this being (or this person) from before, in his own words where he wrote them."""
    if group is not None and entry is not group:
        name = f"You call this kind {group['name']}." if group.get("name") else ""
        if entry is None:                          # (its signs: the kind, and no word on which one)
            return " ".join(x for x in (name, of_its_kind(group)) if x) or knowledge({})
        if not entry.get("count") and not group.get("count") and not name:
            return knowledge({})
        known = "You recognise this particular one. " + knowledge(entry) if entry.get("count") else "You don't recognise this particular one."
        return " ".join(x for x in (name, known, of_its_kind(group, entry)) if x)
    if not entry or not entry.get("count"):
        return "You have never met them before." if person else "You have never seen anything like it."
    n = entry.get("count", 1)
    parts = [(f"You have met them before ({n} time{'s' if n != 1 else ''})" + (f"; you think of them as {entry['name']}" if entry.get("name") else "")
              if person else f"You have seen this before ({n} time{'s' if n != 1 else ''})" + (f"; you call it {entry['name']}" if entry.get("name") else "")) + "."]
    if entry.get("note"):
        parts.append(f"Your own note on it: {entry['note']}")
    if entry.get("tells"):
        parts.append("You've noticed: " + "; ".join(entry["tells"][:3]) + ".")
    if entry.get("worked"):
        parts.append("What has worked before: " + "; ".join(entry["worked"][-3:]) + ".")
    if entry.get("failed"):
        parts.append("What hasn't: " + "; ".join(entry["failed"][-3:]) + ".")
    return " ".join(parts)


# Before it arrives (keeper, 12-20): only what can be done before it reaches him. It is here after this
# one step, and the meeting goes on as usual (knight.encounter). Plain outcomes, no dice and no
# reaction: it isn't there to react. Preparing keeps its one effect, halving a bad turn's odds later on.
SIGNS_OPTIONS = {
    "prepare": beings.OPTIONS["prepare"],
    "watch": "watch for it, from where you are",
    "hide": beings.OPTIONS["hide"],
    "leave": "carry on with what you were doing",
}
SIGNS_DONE = {
    "prepare": "You get things ready before it comes.",
    "watch": "You watch for whatever is coming.",
    "hide": "You bar the door and wait by the fire.",
    "leave": "You carry on with what you were doing.",
}
# Out at the forest edge or the lake there is no door or fire to go to (review 12-21): the same choice, in
# words that fit where he is. Odds unchanged.
AWAY = ("forest", "lake")
HIDE_AWAY = "take cover where you are and keep still"
PREPARE_AWAY = "get ready before it arrives: gather your things and keep them close"
HIDE_AWAY_DONE = "You take cover where you are and keep still."


def signs_done(choice, where=None):
    """What his choice before it arrives comes to (a plain outcome: nothing is there to react)."""
    return HIDE_AWAY_DONE if choice == "hide" and where in AWAY else SIGNS_DONE[choice]


def options(ph, kind="", a=None, where=None):
    if ph == "signs":
        out = dict(SIGNS_OPTIONS)
        if where in AWAY:
            out.update(prepare=PREPARE_AWAY, hide=HIDE_AWAY)
        return out
    out = {k: v for k, v in beings.OPTIONS.items() if k != "prepare"}
    if where in AWAY:
        out["hide"] = HIDE_AWAY
    if ph == "here":                               # some have options of their own (a trade, a bout): added, never instead
        out.update(beings.EXTRA_OPTIONS.get(kind, {}))
        if a and is_neighbour(a):                  # (a treat, when they hold out a sack; coming in, when they ask)
            out.update(neighbours.options(a, ph))
        elif a and kin.is_kin(a):                  # (going to look at the drawing it holds out)
            out.update(kin.options(a, ph))
    return out


def _says(text, words):
    text = " " + re.sub(r"[^a-z' ]+", " ", (text or "").lower()) + " "
    return any(re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", text) for w in words)


def uses_weakness(kind, choice, how):
    """Whether this uses the kind's main weakness (whatever this individual makes of it)."""
    w = character(kind).get("weakness")
    if not w:
        return False
    return choice in w.get("verbs", []) or _says(how, w.get("words", []))


def weaknesses(kind):
    """Every way to keep this kind back: [(key, weakness)], the main one first."""
    c, more = character(kind), beings.MORE_WEAKNESSES.get(kind, {})
    out = [("main", {**c["weakness"], "fails_in": beings.FAILS_IN.get(kind, [])})] if c.get("weakness") else []
    out += [(f"alt{i}", w) for i, w in enumerate(more.get("alt", []))]
    out += [(f"deep{i}", {**w, "deep": True}) for i, w in enumerate(more.get("deep", []))]
    return out


def active(a, entry):
    """Which weaknesses this individual answers to (the same all visit long)."""
    rng = random.Random(f"{a.get('individual') or a.get('id', a['kind'])}:weak")
    keys = []
    for key, w in weaknesses(a["kind"]):
        if w.get("deep"):
            if (entry or {}).get("count", 0) >= DEEP_AFTER:
                keys.append(key)
        elif rng.random() < ((.92 - .5 * beings.LEARNS.get(a["kind"], .15)) if key == "main" else .5):
            keys.append(key)
    if not keys and weaknesses(a["kind"]):
        keys.append(weaknesses(a["kind"])[0][0])
    return keys


def age_of(a):
    """young, old, or "" (grown; or ageless)."""
    v = a.get("variant") or {}
    return v.get("age") or (v.get("mark") if v.get("mark") in ("old", "young") else "")


def wariness(entry, key, now, memory=1.0):
    """How used the kind has got to this trick, faded by the time since he last used it.
    memory: how long this individual holds on to it (the old twice as long, the young half)."""
    w = ((entry or {}).get("wise") or {}).get(key)
    if not w or not _parse(w.get("at")):
        return 0.0
    days = max(0.0, (now - _parse(w["at"])).total_seconds() / 86400)
    return w.get("level", 0) * .5 ** (days / (HALF_LIFE_DAYS * memory))


def leads(a, by_id):
    """Whether this appearance leads its meeting (the one he meets; the other comes with it). A
    hostile being that came alongside a gentler one leads: it is the danger. An independent
    second being leads its own meeting too: both of a second-spawn pair are met, one after
    the other, in start order."""
    if a.get("companion"):
        return bool(a.get("counts"))
    partner = by_id.get(a.get("with"))
    if partner and (a.get("second") or partner.get("second")):
        return True                                    # a second spawn: both lead, met in turn
    return not (partner and partner.get("counts"))


def weakness_used(a, choice, how, entry, now, sky=""):
    """The weakness he used, if any, and how well it works on this one: (key, strength 0-1, why).
    why: "" it works, "worn" it's getting used to it, "weather" the weather blunts it, "other"
    this one doesn't answer to it."""
    best, on = None, active(a, entry)
    mark, age = (a.get("variant") or {}).get("mark", ""), age_of(a)
    knows = MARK_WISDOM.get(age, 1) * (MARK_WISDOM["scarred"] if mark == "scarred" else 1)
    memory = AGE_MEMORY.get(age, 1)
    for key, w in weaknesses(a["kind"]):
        if not (choice in w.get("verbs", []) or _says(how, w.get("words", []))):
            continue
        if key not in on and w.get("deep"):
            continue                               # (not yet: it waits for a long acquaintance)
        if key not in on:
            found = (key, 0.0, "other")
        elif sky in w.get("fails_in", []):
            found = (key, .25, "weather")
        else:
            wise = min(WISE_MOST, wariness(entry, key, now, memory) * knows)
            found = (key, 1 - wise, "worn" if wise > .35 else "")
            if key == a.get("avoid"):              # it came ready for this (its mind chose to)
                found = (key, found[1] * CUNNING_CUT, "ready")
        if best is None or found[1] > best[1]:
            best = found
    return best


def likes_of(a):
    """What this individual cares for: most of what its kind likes, not all of it."""
    likes = beings.FORM_LIKES.get(a["kind"], {}).get(form_of(a)) or character(a["kind"]).get("likes", [])
    if len(likes) <= 2:
        return likes
    rng = random.Random(f"{a.get('individual') or a.get('id', a['kind'])}:likes")
    return rng.sample(likes, max(2, round(len(likes) * LIKES_SHARE)))


def offers_liked(kind, how, a=None):
    return _says(how, likes_of(a) if a else character(kind).get("likes", []))


TOOL_FINDS = {"a brass hand-bell", "a little hand mirror of polished tin", "a horn lantern", "a good whetstone",
              "a twist of salt", "a carved wooden whistle"} | neighbours.TOOLS   # (things he traded for, or was given, that
                                                                                # are of use, like the things he makes)


def uses_tool(how, keep):
    """Whether he uses something he made for the keep, or a useful thing he traded for (named in what he does)."""
    names = [o.get("name", "") for o in (keep.get("objects") or [])] + [f["what"] for f in (keep.get("finds") or []) if f["what"] in TOOL_FINDS]
    words = {w for n in names for w in re.findall(r"[a-z]{5,}", str(n).lower())} - people.COMMON
    return bool(words) and _says(how, sorted(words))


# --- the rules -----------------------------------------------------------------------------

def _blank(choice, result, ctx):
    return {"choice": choice, "result": result, "helpers": 0, "weakness": False, "liked": False, "effects": {}, "tool": False,
            "used": None, "used_why": "", "sky": ctx.get("sky", ""), "strength": 0, "injury": None, "damage": None, "loss": None,
            "gift": None, "returned": None, "regard": 0, "tell": None, "turned_back": False, "trade": None}


def resolve_people(a, choice, how, ctx, rng):
    """A trade with a pedlar, or a bout with a knight (people.py): fair rules, like everything else."""
    p, step = a.get("person") or {}, ctx.get("step", 1)
    regard = (ctx.get("entry") or {}).get("regard", 0) + a.get("regard", 0)
    who = people.short(p)
    if choice == "trade":
        result, x = people.resolve_trade(a, how, {**ctx, "regard": regard}, rng, liked=offers_liked(a["kind"], how, a))
        out = _blank(choice, result, ctx)
        if result == "good":
            out["trade"] = x
            said = "You strike a bargain."
            extra = [f"You give {x['gives']}, and {who} hands you {x['gets']}." if x["gives"] else
                     f"{who} agrees to that, and hands you {x['gets']}."]
            out["effects"], out["regard"] = {"spirit": 5}, 1
        elif result == "bad":
            said, extra = "The haggling turns sour.", ["They look put out."]
            out["effects"], out["regard"] = {"spirit": -2}, -1
        else:
            said, extra = "They shake their head: not for that.", []
        left = [w for w in (a.get("wares") or []) if w not in (a.get("sold") or []) and w != (x.get("gets") if result == "good" else None)]
        out["ends"] = not left or (step >= 2 and result != "neutral") or step >= STEPS_MOST
    else:                                          # a friendly bout with blunted blades
        result = people.resolve_bout(a, ctx, rng)
        out = _blank(choice, result, ctx)
        proud = creatures.nature_of(a) == "proud"
        if result == "good":
            said = "You win the bout: a clean touch they can't argue with."
            out["effects"], out["regard"] = {"spirit": 8, "inspiration": 3, "rest": -6}, 0 if proud else 1
            extra = ["They take it badly." if proud else "They laugh and salute you with the blunted blade."]
        elif result == "neutral":
            said = "An even bout: neither gives way, and you both end it winded."
            out["effects"], out["regard"], extra = {"spirit": 4, "rest": -6}, 1, []
        else:
            said = "They get the better of you, and you end up on your back in the grass."
            out["effects"], extra = {"spirit": -3, "rest": -5}, ["They offer you a hand up."]
            body = ctx["body"]
            if rng.random() < people.BOUT_INJURY and len(body["injuries"]) < INJURIES_MOST and severity(body) < SEVERITY_MOST:
                lo, hi = HEAL_DAYS[1]
                out["injury"] = {"what": rng.choice(people.BOUT_HURTS), "severity": 1, "by": a["kind"],
                                 "heals": _iso(ctx["now"] + dt.timedelta(days=rng.uniform(lo, hi)))}
                extra.append(f"You come away with {out['injury']['what']}.")
        out["ends"] = step >= 2
    if out["ends"] and result == "neutral" and choice == "trade":
        extra.append("In time they pack up and go on their way.")
    out["text"] = " ".join([said] + extra)
    out["said"], out["extra"] = said, extra
    return out


def resolve(a, choice, how, ctx, rng=None):
    """What comes of what he chose. ctx: needs, body, keep, entry (bestiary), prepared, step,
    week (recent encounters), now. Returns the outcome; apply() makes it so."""
    rng = rng or random.Random()
    kind = a["kind"]
    if choice in beings.EXTRA_OPTIONS.get(kind, {}):   # a trade with a pedlar, a bout with a knight
        return resolve_people(a, choice, how, ctx, rng)
    if is_neighbour(a) and not ctx.get("_nb"):      # the Neighbours' own rules (they call back here for the usual ones)
        return neighbours.resolve(a, choice, how, ctx, rng)
    if kin.is_kin(a):                               # the six callers: theirs too, and nothing in them can harm him
        return kin.resolve(a, choice, how, ctx, rng)
    k, c = creatures.KINDS[kind], character(kind)
    nature = creatures.nature_of(a)
    choice = choice if choice in ODDS[nature] else "watch"
    good, bad = ODDS[nature][choice]
    # Deep clues still unlock by sightings of the kind. Learning belongs to this individual.
    experience = ctx.get("entry")
    if a.get("individual") and "group" in ctx:
        experience = {**experience, "count": ctx["group"].get("count", 0)}
    used = weakness_used(a, choice, how, experience, ctx["now"], ctx.get("sky", ""))
    strength = used[1] if used else 0.0
    weak = strength >= .5
    liked = choice in ("offer", "speak", "approach") and offers_liked(kind, how, a)
    tool = uses_tool(how, ctx["keep"])
    if tool:
        good += TOOL_BONUS
    regard = (ctx.get("entry") or {}).get("regard", 0) + a.get("regard", 0)
    if liked:
        good, bad = good + .2, bad * .5
    if ctx.get("prepared"):
        bad *= .5
    temper = a.get("temper", "calm")
    bad *= {"calm": .7, "wary": 1.0, "bold": 1.3}.get(temper, 1)
    if temper == "wary":
        good *= .85
    good += .07 * regard
    bad -= .04 * regard
    helpers = min(5, ctx.get("help", 0)) if nature in ("hostile", "nuisance") else 0   # (visitors.HELP_NATURES)
    if helpers:                                    # visitors outside the walls, helping drive it off
        good += HELP_GOOD * helpers
        bad *= 1 - HELP_BAD * helpers
    away = ctx.get("where") in ("forest", "lake")   # out there: no walls, gate or fire to fall back on
    if away:
        bad += OUT_BAD
        if choice == "drive_off":
            good *= OUT_DRIVE
    needs = ctx["needs"]
    if a.get("stance") in DISTRACTED:              # he can use their squabble
        good += .12
    elif a.get("stance") in TOGETHER:
        good, bad = good - .05, bad + .1
    if needs["rest"] < 25:
        bad += .08
    if needs["warmth"] < 25:
        bad += .04
    if strength:                                   # he found what keeps it back (as well as it works on this one)
        good = good * (1 - strength) + max(good, .9) * strength
        bad = bad * (1 - strength) + min(bad, .02) * strength
    good, bad = max(0, min(.95, good)), max(0, min(.9, bad))
    if good + bad > 1:
        good, bad = good / (good + bad), bad / (good + bad)
    roll = rng.random()
    result = "good" if roll < good else "bad" if roll < good + bad else "neutral"
    if a.get("last") and not (result == "good" and choice in ("drive_off", "hide", "prepare")):
        result = "bad" if nature == "hostile" else result     # a slow presence that reaches the wall

    out = {"choice": choice, "result": result, "helpers": helpers, "weakness": weak, "liked": liked, "effects": {}, "tool": tool,
           "used": used[0] if used else None, "used_why": used[2] if used else "",
           "sky": ctx.get("sky", ""), "strength": round(strength, 2),
           "injury": None, "damage": None, "loss": None, "gift": None, "returned": None, "regard": 0,
           "tell": None, "turned_back": False, "dropped": None}
    # a slow presence on its way (CHAINS) is turned back only by what keeps it back: driving it off, or its
    # weakness (bright fire, for the Crawl). Any other good turn only stops it a while: it keeps coming.
    if a.get("chain") and result == "good" and (choice == "drive_off" or weak):
        out["turned_back"] = True
    n = people.short(a.get("person")) if is_person(a) else ""   # (a person is spoken of by name)
    said = (PEOPLE_SAYS[(choice, result)].format(n=n) if n else WEAKNESS_SAYS if weak and result == "good" else
            (ctx.get("says") or SAYS)[(choice, result)])   # (ctx says: a group's own wording, the Neighbours')
    react = beings.REACTS.get(kind, ("", ""))[0 if result == "good" else 1]
    if a.get("chain") and result == "good" and not out["turned_back"]:
        react = "It stops a while, as if thinking; then it keeps on toward the keep."   # (its own good line says it turns back)
    if any(react and react in t for t in ctx.get("said", [])):
        react = "It keeps on, as before." if result == "bad" else ""   # (it already did that this time)
    text = [said.replace("+", react).strip()]
    if used and result == "good" and used[0].startswith("deep") and weak:
        text.append("That was new: it answers to that like nothing else.")
    elif used and result != "good":                # fair warning that a known answer isn't working
        text.append({"worn": "It hesitates, but not for long: it seems to be getting used to that.",
                     "weather": "In this weather it doesn't work the way it should.",
                     "ready": "It seems to have come ready for that.",
                     "other": "It doesn't react the way you expected; this one seems different."}.get(used[2], ""))
    if result == "good":
        if choice in ("watch", "approach") and c.get("tell") and c["tell"] not in (ctx.get("entry") or {}).get("tells", []):
            out["tell"] = c["tell"]
            text.append(f"You notice something about it: {c['tell']}.")
        out["effects"] = {"watch": {"inspiration": 8, "spirit": 4}, "approach": {"inspiration": 10, "spirit": 5},
                          "offer": {"spirit": 8}, "speak": {"spirit": 6, "inspiration": 4},
                          "drive_off": {"spirit": 6 if nature in ("hostile", "nuisance") else -2},
                          "hide": {"spirit": 2}, "prepare": {"spirit": 2}, "leave": {"spirit": 1}}[choice]
        if choice in ("offer", "speak", "approach") and nature != "hostile":
            out["regard"] = 1
        if choice == "drive_off":
            out["regard"] = -1 if nature not in ("hostile", "nuisance") else 0
        gifts = beings.FORM_GIFTS.get(kind, {}).get(form_of(a)) or c.get("gifts")
        if choice in ("offer", "speak", "approach", "watch") and gifts and nature != "hostile" and \
                rng.random() < (GIFT_CHANCE + (.15 if choice == "offer" else 0)):
            out["gift"] = rng.choice(gifts)
            text.append(f"{n or 'It'} leaves you something: {out['gift']}.")
        # A local Glassbeak can bring back its own haul. Older losses and
        # those taken by passing birds remain recoverable from any of the kind.
        lost = [x for x in (ctx["keep"].get("lost") or []) if x.get("by") == kind
                and (not x.get("taken_by") or x["taken_by"] == a.get("individual"))]
        if lost and choice in ("offer", "drive_off", "speak") and rng.random() < WIN_BACK_CHANCE:
            out["returned"] = lost[0]
            text.append(f"And {lost[0]['name']} is back: it drops it, or leaves it behind.")
    elif result == "bad":
        danger = ctx.get("danger", c.get("danger", 0))   # (one of the Neighbours that has turned, out there: 2)
        out["effects"] = {"spirit": -8, "rest": -3} if danger else {"spirit": -4}
        week = ctx.get("week", [])
        # out there, far from the walls: it can't harm the keep or take what's in it; only him
        can_damage = not away and sum(1 for e in week if e.get("damage")) < DAMAGE_PER_WEEK   # what's in it; only him
        can_take = not away and sum(1 for e in week if e.get("loss")) < LOSSES_PER_WEEK
        body = ctx["body"]
        can_hurt = danger >= (OUT_HURT_DANGER if away else 2) and len(body["injuries"]) < INJURIES_MOST and severity(body) < SEVERITY_MOST
        harms = []
        if can_hurt and c.get("hurts") and choice not in ("hide", "prepare") and                 (choice in ("drive_off", "approach") or nature == "hostile"):
            harms.append("injury")
        if can_damage and c.get("damages") and danger >= 1:
            harms.append("damage")
        if can_take and c.get("takes") and danger >= 1 and _takeable(ctx["keep"]):
            harms.append("loss")
        if choice in ("hide", "leave", "watch", "prepare") and "injury" in harms and len(harms) > 1:
            harms.remove("injury")               # he kept his distance: what suffers is the keep
        if harms:
            what = rng.choice(harms)
            if what == "injury":
                sev = 2 if danger >= 3 and rng.random() < .4 and severity(body) <= SEVERITY_MOST - 2 else 1
                lo, hi = HEAL_DAYS[sev]
                out["injury"] = {"what": rng.choice(c["hurts"]), "severity": sev, "by": kind,
                                 "heals": _iso(ctx["now"] + dt.timedelta(days=rng.uniform(lo, hi)))}
                text.append(f"You come away with {out['injury']['what']}.")
            elif what == "damage":
                out["damage"] = _damage_target(c["damages"], ctx["keep"], rng)
                if out["damage"]:
                    text.append("It does some harm to the keep.")
            elif what == "loss":
                obj = _takeable(ctx["keep"], rng)
                out["taken_object"] = obj  # the exact choice, not copied into the encounter log
                out["loss"] = {"name": obj["name"], "by": kind}
                text.append(f"It makes off with {obj['name']}.")
        if away and not out["injury"] and danger >= 1 and rng.random() < OUT_DROP:   # getting away, he leaves the day's work
            out["dropped"] = ctx["where"]
            text.append("You get away, but " + ("the logs stay where they lie at the forest edge." if ctx["where"] == "forest"
                                                 else "the keep-net, and the fish in it, stay on the bank."))
        if choice == "drive_off" and nature not in ("hostile", "nuisance"):
            out["regard"] = -1
        if choice in ("offer", "speak", "approach") and nature in ("proud", "courteous"):
            out["regard"] = -1
    else:
        if choice in ("watch", "approach"):
            out["effects"] = {"inspiration": 3}
            if a.get("drive") and not any("seems to want" in t for t in ctx.get("said", [])):
                text.append(f"What {n or 'it'} seems to want: {a['drive']}.")   # watching shows what it came for
    # It goes when he drives it off or finds what keeps it back, when it passes him by, or when it
    # has done its harm; otherwise it answers and he decides again (2 or 3 decisions, usually).
    harmed = bool(out["injury"] or out["damage"] or out["loss"] or out["dropped"])
    decisive = (result == "good" and (choice in ("drive_off", "hide", "leave") or weak)) or (result == "bad" and harmed)
    step = ctx.get("step", 1)
    out["ends"] = decisive or (step >= 2 and result != "neutral") or step >= STEPS_MOST
    if out["ends"] and result == "neutral":
        text.append(f"In time, {n} goes on along the road." if n else "In its own time, it goes.")
    out["text"] = " ".join(text)
    out["said"] = said.replace("+", "").strip()    # (the parts, so a being's own mind can tell its part instead)
    out["extra"] = text[1:]
    return out


def _takeable(keep, rng=None):
    """Something it could carry off: one of the things he made, never the newest."""
    objs = (keep.get("objects") or [])[:-1]
    if not objs:
        return None
    return (rng or random).choice(objs[-8:])


def _damage_target(targets, keep, rng):
    options = []
    for t in targets:
        if t == "building":
            options += [b["place"] for b in life.finished_buildings(keep) if not life.damaged(keep, b["place"])]
        elif t in life.REPAIRS and not life.damaged(keep, t) and (life.repaired(keep, t) or keep["repairs"].get(t, 0) > 0):
            options.append(t)
    return rng.choice(options) if options else None


def _ease(body):
    """A salve: the worst injury heals now. Returns whether there was one to ease."""
    if not body.get("injuries"):
        return False
    worst = max(body["injuries"], key=lambda i: i.get("severity", 1))
    body["injuries"].remove(worst)
    return True


def _keep_find(keep, what, by, now):
    keep.setdefault("finds", []).append({"what": what, "from": by, "time": _iso(now)})
    keep["finds"] = keep["finds"][-30:]


HOW = {"roof": "scorched and holed again", "wall": "cracked, stones loosened", "doorway": "knocked askew, stones fallen",
       "window": "cracked across", "stair": "cracked", "hearth": "knocked apart"}


def apply(out, a, needs, body, keep, entry, how, now=None):
    """Make an outcome so: his needs (never below the floor), his body, the keep, his bestiary."""
    now = now or _now()
    for name, delta in out["effects"].items():
        if delta < 0:
            delta = -min(-delta, max(0.0, needs[name] - FLOOR))
        if delta:
            life.change(needs, {name: delta}, keep)
    if out["injury"]:
        body["injuries"].append(out["injury"])
    if out["damage"]:
        key = out["damage"]
        how_ = {**HOW, **character(a["kind"]).get("harm_how", {})}   # (some do it their own way: the diggers undermine)
        did = life.harm(keep, key, how_.get(key, "damaged") if key in life.REPAIRS else "battered and damaged",
                        sessions=2 if character(a["kind"]).get("danger", 0) >= 3 else 1)
        out["damage_text"] = did
        if not did:
            out["damage"] = None
    if out["loss"]:
        if "taken_object" in out:
            i = next((i for i, o in enumerate(keep["objects"]) if o is out["taken_object"]), None)
        else:  # older outcomes only recorded a name
            i = next((i for i, o in enumerate(keep["objects"]) if o["name"] == out["loss"]["name"]), None)
        if i is not None:
            obj = keep["objects"].pop(i)
            owner = {"taken_by": a["individual"]} if creatures.resident(a) else {}
            keep.setdefault("lost", []).append({**obj, "by": out["loss"]["by"], "lost": _iso(now), **owner})
    if out.get("dropped") == "forest":            # the logs from this trip stay at the forest edge (the pile loses them)
        w = keep.get("wood") or {}
        f = next((x for x in reversed(w.get("felled") or []) if x.get("logs")), None)
        if f:
            w["logs"] = round(max(0.0, w["logs"] - f["logs"]), 2)
            f["left"], f["logs"] = f["logs"], 0
    elif out.get("dropped") == "lake":            # the keep-net stays on the bank: the fish kept to give are gone
        keep["fish"] = []
    if out["returned"]:
        lost = keep.get("lost") or []
        obj = out["returned"]
        if obj in lost:
            lost.remove(obj)
            keep["objects"].append({k: v for k, v in obj.items() if k not in ("by", "lost", "taken_by")})
    if out["gift"]:
        does = beings.GIFT_DOES.get(out["gift"])
        kept = out["gift"] not in beings.INTANGIBLE
        if does and does[0] == "repair":
            life.repair(keep, does[1])                 # (help with the work: one session of it)
        elif does and does[0] == "need":
            life.change(needs, does[1], keep)          # (warmth from kindling, a lift from a song)
        elif does and does[0] == "heal":
            kept = not _ease(body) or kept             # (a salve: it eases a bruise now, or he keeps it for later)
        if kept:
            _keep_find(keep, out["gift"], a["kind"], now)
    if is_neighbour(a):                            # what he gave them goes; their gifts do what they do
        neighbours.apply(out, a, needs, body, keep, now)
    elif kin.is_kin(a):
        kin.apply(out, a, needs, body, keep, now)
    if out.get("trade"):                           # what changed hands with a pedlar
        x = out["trade"]
        if x["gives_kind"] == "object":
            obj = next((o for o in keep["objects"] if o["name"] == x["gives"]), None)
            if obj:
                keep["objects"].remove(obj)
        elif x["gives_kind"] == "find":
            f = next((f for f in keep.get("finds") or [] if f["what"] == x["gives"]), None)
            if f:
                keep["finds"].remove(f)
        a.setdefault("sold", []).append(x["gets"])
        does = people.ware_does(x["form"], x["gets"])
        keepit = x["gets"] not in people.CONSUMED
        if does[0] == "repair":
            keepit = not life.repair(keep, "")[0]      # (nails: one session's mending if anything needs it, else kept)
        elif does[0] == "need":
            life.change(needs, does[1], keep)
        elif does[0] == "heal":
            keepit = not _ease(body)
        if keepit:
            _keep_find(keep, x["gets"], a["kind"], now)
        keep["traded"] = (keep.get("traded") or [])[-29:] + [{"gave": x["gives"] or x["pay"], "got": x["gets"],
                                                               "with": (a.get("person") or {}).get("name", ""), "time": _iso(now)}]
    entry["regard"] = max(-3, min(3, entry.get("regard", 0) + out["regard"]))
    if out.get("used") and out["result"] == "good" and out.get("strength", 0) > 0:   # it gets used to the trick
        key, learns = out["used"], beings.LEARNS.get(a["kind"], .15)
        if learns:
            memory = AGE_MEMORY.get(age_of(a), 1) if a.get("individual") else 1
            level = min(WISE_MOST, wariness(entry, key, now, memory) + learns)
            entry.setdefault("wise", {})[key] = {"level": round(level, 3), "at": _iso(now)}
    observation(entry, how, out, a)


def observation(entry, how, out, a=None):
    """His observations can inform the kind's page without sharing a being's adaptation."""
    if out["tell"] and out["tell"] not in entry.setdefault("tells", []):
        entry["tells"].append(out["tell"])
    how = re.sub(r"\s+", " ", str(how or "")).strip()[:120]
    if a and kin.is_kin(a):
        return                                     # (nothing "works" on the callers or fails to: what happened is kept instead)
    if how and out["result"] == "good" and out["choice"] not in ("leave",):
        entry["worked"] = ([x for x in entry.get("worked", []) if x != how] + [how])[-4:]
    elif how and out["result"] == "bad":
        if out.get("used_why") == "weather" and out.get("sky"):
            how = f"{how} (in {out['sky']})"[:120]
        entry["failed"] = ([x for x in entry.get("failed", []) if x != how] + [how])[-4:]
