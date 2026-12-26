"""Sit by the fire: a visitor asks to come in and sit with Rooken a while, across the hearth in his hall
(the Visit tab). Keeper's choices (2026-12-11): inside, by his own hearth (visitors otherwise stay outside
the walls); one AI call per sitting; the visitor never types, only picks.

Round 2 (visitors' book §11, the words in brain/fire_deck.json): the fire is for being with him, here and now.
- What the visitor can do: three picks at a time from THINGS YOU DO (hand him a stick, warm your hands...) and
  WHAT'S IN THE ROOM NOW (the being that came today, the fish he caught, the moon...), each only when the live
  world fits it; a used pick is replaced from the sitting's pool. Plus sit quietly a while, and goodnight.
- HE ASKS THEM BACK: the code offers him three questions he hasn't asked this visitor (a waiting follow-up or a
  callback always among them, for a regular); he chooses one or none. They see four of its fixed replies and
  "Just smile"; he reacts. A second question only for someone who has answered him before (a follow-up or a
  callback), after they've stayed a while and done a few things, and only if he chose to ask it.
- What they answer goes to being known (known.py) as a plain note, so later sittings can build on it: follow-ups
  unlock, notes 2+ days old can come back (callbacks), and once he has asked them everything the old questions
  come back with the past reply in view. Depth (follow-ups, callbacks) only for someone who came on 3+ days.
- He calls them by his own name for them (being known's `call`), is told what they answered before, and
  remembers what they did and asked about at his fire (from the ids: never his exact words, see `told`).

How a sitting goes:
- A visitor calls at the gate. The limits of his world come first and need no call: asleep, a being about,
  worn right out, out beyond the walls, or busy at the game stone. Then ONE call, in his voice: whether he
  lets them in (his choice), what he says as they sit, his reaction ready for each thing in the sitting's pool,
  his question(s) and his reaction to each reply, a line after a long quiet (or nothing), and goodbye. A
  second, small call is the same public check as everything else he publishes; anything it won't pass, and
  there is no sitting (fails closed).
- They walk in from the west gate to the log across the hearth, he comes to his seat by the fire, and the lines
  come out one at a time at the pace of a real talk: everyone on the home page sees it in the keep.
- When it ends it goes to him as a visit of kind "sit" (what they did, his questions' replies, a screened name,
  their fingerprint), so he hears of it at his next wake-up, and being known keeps it.

Why one call: no waiting after each pick, and a sitting costs ~2k tokens. The trade-off: he can't hear what was
just said before answering the next thing (each answer is written for its pick alone), and every reaction is
written whether or not the visitor picks it.
"""
import datetime as dt
import hashlib
import json
import random
import re
import threading
import time
import uuid
from pathlib import Path

import games
import known
import weather

# The switch: the Visit tab's fire section (and the keep's guest) stay hidden until released (keeper's say).
# Until then it shows with ?fire in the home page's address. Release: True here and FIRE_OPEN in docs/keep.html.
OPEN = True

# ---------------------------------------------------------------- the decks (hand-written, keeper-reviewed)
DECK = json.loads((Path(__file__).resolve().parent / "fire_deck.json").read_text(encoding="utf-8"))
QUESTIONS = {q["id"]: q for q in DECK["his_questions"]}
DEEP = ("follow", "follow2")                            # follow-ups: only after an earlier reply
THINGS = {e["id"].split(".", 1)[1]: dict(e, group=e["id"].split(".", 1)[0]) for e in DECK["things_you_do"] + DECK["room_now"]}
FAMILIES = DECK["callbacks"]["families"]
QUIET, BYE, SMILE = "quiet", "bye", "smile"
SMILE_SAY = "Just smile"
PICK_WORDS = {QUIET: "(sits quietly a while)", SMILE: "(smiles)"}

SHOWN = 3               # things to do on offer at a time
POOL = 6                # things to do in one sitting (his reaction to each is written in the one call)
ROOM_MOST = 3           # of which at most this many are "what's in the room now"
REPLIES_SHOWN = 4       # of a question's 6-8 replies (plus "Just smile")
OFFERED = 3             # questions offered to him (he picks one, or none)
REGULAR_DAYS = 3        # came on this many days: follow-ups and callbacks (depth)
CALLBACK_DAYS = 2       # a note this many days old can come back
FIRST_ASK = 45          # he asks after their first thing, or after this long with nothing done
SECOND_ASK = 150        # a second question: not before this long sat down...
SECOND_GAP = 2          # ...and this many things done since the first answer
NOTES_TOLD = 6          # their past replies he's told when they sit (latest)

PER_DAY = 14            # asks a day, all visitors together (each costs a call)
PER_VISITOR = 2         # asks a day from any one visitor
SIT_TOKENS = 2600       # his one call (the low thinking counts too)
CHECK_TOKENS = 500
WALK_IN = 20            # seconds from the gate to the log by the hearth (the page walks them at this pace)
THINK = 2.5             # a beat before he answers
QUIET_WAIT = 24         # a long quiet, then maybe a word
PICK_GAP = 4            # after his answer appears, before they can pick the next
LEAVE = 18              # seconds to walk back out of the gate
MAX_SIT = 480           # a sitting ends on its own after this long (he sees them off)
GONE = 45               # seconds without a sign of the sitter: they've slipped away
ASK_GONE = 60           # an answer that never came
LINGER = {"declined": 14, "over": 4}
MAX_LINE = 280
NAME = games.NAME
WORDISH = re.compile(r"^[A-Za-z][A-Za-z' -]{1,38}[A-Za-z]$")   # his own names for things, put on a button


def keeper_date(now=None):
    return games.keeper_date(now)


def part_of_day(now=None):
    local = ((now or dt.datetime.now(dt.timezone.utc)).hour - 5) % 24
    for limit, words in ((5, "the middle of the night"), (8, "early morning"), (12, "morning"),
                         (17, "afternoon"), (21, "evening"), (24, "late evening")):
        if local < limit:
            return words
    return "night"


def dark(now=None):
    local = ((now or dt.datetime.now(dt.timezone.utc)).hour - 5) % 24
    return local >= 17 or local < 7


def sky_now(state, now=None):
    return weather.at(state.get("weather") or {}, now or dt.datetime.now(dt.timezone.utc))


def went_out_today(state, now=None):
    """Where his plan took him beyond the walls today ("forest" / "lake"), or "" if nowhere."""
    now = now or dt.datetime.now(dt.timezone.utc)
    plan = state.get("plan") or {}
    try:
        start = dt.datetime.fromisoformat(plan.get("start"))
    except (TypeError, ValueError):
        return ""
    if keeper_date(start) != keeper_date(now):
        return ""
    elapsed = (now - start).total_seconds() / 60
    for step in plan.get("steps") or []:
        if elapsed <= 0:
            break
        if step.get("place") in ("forest", "lake"):
            return step["place"]
        elapsed -= step.get("minutes", 0)
    return ""


def world_says_no(state, game_busy=False, now=None):
    """The limits of his world (not his choice): a reason he can't come to the fire, or None."""
    no = games.world_says_no(state, now)
    if no:
        return no
    if games.doing_now(state, now).get("place") in ("forest", "lake"):
        return "out"
    if game_busy:
        return "game"
    return None


NO_LINES = {   # shown by the page, not said by him: he never hears the ask
    "busy": "Someone is already sitting with him by the fire. Come back in a little while.",
    "asleep": "He's asleep. The hall is dark; better not to knock now.",
    "being": "Not now: something is about the keep, and he has his mind on it.",
    "spent": "He's worn right out. Better to let him rest.",
    "out": "He's out beyond the walls just now. Try again when he's back.",
    "game": "He's at the game stone with someone. Try again after.",
    "today": "He's had a lot of company by the fire today. Come back tomorrow.",
    "you": "That's plenty of fireside for one day. Come back tomorrow.",
}


# ---------------------------------------------------------------- the live world: what fits right now
def moon_phase(now):
    """The moon tonight in a word ("" near the new moon: none to see). The real sky's phase."""
    age = ((now - dt.datetime(2000, 1, 6, 18, 14, tzinfo=dt.timezone.utc)).total_seconds() / 86400) % 29.530588
    for limit, words in ((1.5, ""), (6.4, "thin"), (8.9, "half"), (13.8, "nearly full"), (15.8, "full"),
                         (20.7, "nearly full"), (23.1, "half"), (28.1, "thin")):
        if age < limit:
            return words
    return ""


SKY_WORDS = {"rain": "rain", "storm": "storm", "fog": "fog", "wind": "wind", "gale": "gale", "snow": "snow",
             "ash": "falling ash", "starfall": "falling stars", "aurora": "lights in the sky",
             "upward_rain": "rain falling upward", "glass_hail": "glass hail", "still": "stillness"}


def _today(stamp, now):
    try:
        t = dt.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return False
    return t <= now and keeper_date(t) == keeper_date(now)


def world_now(state, context=None, sat_today=0, now=None):
    """(flags, fill): which of the decks' conditions hold now, and the words that go into the buttons
    ({being}, {weather}, {phase}, {thing}). From the live state and today's visits (context)."""
    context = context or {}
    now = now or dt.datetime.now(dt.timezone.utc)
    flags, fill = set(), {}
    sky = (sky_now(state, now) or {}).get("kind", "clear")
    part = part_of_day(now)
    if dark(now):
        flags |= {"night", "evening"}
    if part in ("early morning", "morning"):
        flags.add("morning")
    flags.add(weather.season(now))
    if sky in ("rain", "storm"):
        flags |= {"rain", "rain_now", "wet"}
    elif sky == "snow":
        flags |= {"snow", "snow_now", "wet"}
    elif sky in ("wind", "gale"):
        flags |= {"wind", "wind_now"}
    if sky in SKY_WORDS:
        flags.add("weather_now")
        fill["weather"] = SKY_WORDS[sky]
    phase = moon_phase(now)
    if dark(now) and phase and sky in ("clear", "wind", "still", "starfall", "aurora"):
        flags.add("moon")
        fill["phase"] = phase
    for a in state.get("animals") or []:
        try:
            start, end = dt.datetime.fromisoformat(a["start"]), dt.datetime.fromisoformat(a["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if start <= now < end and "cat" in (a.get("kinds") or []):
            flags.add("cat_in")
        if "fox" in (a.get("kinds") or []) and start <= now and keeper_date(start) == keeper_date(now):
            flags.add("fox_today")
    out = went_out_today(state, now)
    if out == "lake":
        flags.add("went_lake")
    elif out == "forest":
        flags.add("went_trees")
    if any(_today(f.get("time"), now) for f in ((state.get("outside") or {}).get("catches") or {}).get("recent") or []):
        flags.add("caught_fish")
    made = sorted((o for o in (state.get("keep") or {}).get("objects") or [] if o.get("made")), key=lambda o: o["made"])
    if made:
        last = made[-1]
        try:
            age = now - dt.datetime.fromisoformat(last["made"])
        except (TypeError, ValueError):
            age = dt.timedelta(days=99)
        if age <= dt.timedelta(days=3):
            flags.add("made_recent")
        name = re.sub(r"\s+", " ", str(last.get("name") or "")).strip()
        if _today(last["made"], now) and WORDISH.fullmatch(name):
            flags.add("made_today")
            fill["thing"] = name[0].lower() + name[1:] if not name[:2].isupper() else name
    if any(p.get("status") == "in progress" for p in state.get("projects") or []):
        flags.add("project")
    wood = (state.get("outside") or {}).get("wood") or {}
    if wood.get("logs", 0) >= wood.get("good", 8):
        flags.add("high_fire")
    if (state.get("needs") or {}).get("rest", 100) < 35:
        flags.add("tired")
    being = str(context.get("being") or "").strip()
    if being and WORDISH.fullmatch(being):
        flags.add("being_today")
        fill["being"] = being
    for key, flag in (("candles", "candles_today"), ("gifts", "gift_today"), ("games", "game_today")):
        if context.get(key):
            flags.add(flag)
    if sat_today:
        flags.add("sat_today")
    return flags, fill


def fits(entry, flags):
    return all(c in flags for c in entry.get("when") or [])


def button(tid, fill):
    return THINGS[tid]["button"].format(**{k: fill.get(k, "") for k in ("being", "weather", "phase", "thing")})


# ---------------------------------------------------------------- his questions for this visitor
def history(context):
    """What being known holds about this visitor at the fire (known.py, 'fire')."""
    fire = (context or {}).get("fire") or {}
    return {"asked": dict(fire.get("asked") or {}), "notes": list(fire.get("notes") or []),
            "told": list(fire.get("told") or [])}


def _day_of(day):
    try:
        return dt.datetime.strptime(day, "%Y%m%d").date()
    except (TypeError, ValueError):
        return None


def note_ref(n):
    return f"{n['q']}-{n['r']}"


def deep_questions(hist, flags, today, now_day):
    """For a regular: follow-ups their past replies unlocked (first), then callbacks (one of their notes,
    2+ days old, each once; a note with a follow-up still waiting gets the follow-up, never a callback)."""
    asked = set(hist["asked"]) | set(today)
    given = {(n["q"], n["r"]) for n in hist["notes"] if n.get("q") in QUESTIONS}
    follows, waiting = [], set()
    for q in DECK["his_questions"]:
        if q["kind"] not in DEEP or q["id"] in asked:
            continue
        unlocked = [(q["after"]["q"], r) for r in q["after"]["replies"] if (q["after"]["q"], r) in given]
        if unlocked:
            waiting.update(unlocked)
            if fits(q, flags):
                follows.append({"id": q["id"], "kind": "follow"})
    calls = []
    for n in hist["notes"]:
        if n.get("q") not in QUESTIONS or n.get("cb") or (n["q"], n["r"]) in waiting:
            continue
        reply = QUESTIONS[n["q"]]["replies"][n["r"] - 1] if 0 < n["r"] <= len(QUESTIONS[n["q"]]["replies"]) else {}
        day = _day_of(n.get("day"))
        if reply.get("back") in FAMILIES and day and (now_day - day).days >= CALLBACK_DAYS and "cb:" + note_ref(n) not in asked:
            calls.append({"id": "cb", "kind": "callback", "of": n["q"], "or": n["r"], "family": reply["back"],
                          "note": n.get("note") or reply["known"], "day": n.get("day")})
    return follows + calls


def fresh_questions(hist, flags, today, rng):
    """Questions for anyone he hasn't asked this visitor, kinds varied. When he has asked them every one,
    the old ones come back (least lately asked first) with their past reply in view (keeper's call D)."""
    asked = set(hist["asked"]) | set(today)
    pool = [q for q in DECK["his_questions"] if q["kind"] not in DEEP and fits(q, flags)]
    new = [q for q in pool if q["id"] not in asked]
    if new:
        rng.shuffle(new)
        out, kinds = [], set()
        for q in new + new:                              # one of each kind first, then any
            if len(out) == OFFERED:
                break
            if q in out or (q["kind"] in kinds and len(kinds) < len({x["kind"] for x in new})):
                continue
            out.append(q)
            kinds.add(q["kind"])
        return [{"id": q["id"], "kind": "fresh"} for q in out]
    past = {n["q"]: n for n in hist["notes"] if n.get("q") in QUESTIONS}
    old = sorted((q for q in pool if q["id"] not in today and q["id"] in past),
                 key=lambda q: hist["asked"].get(q["id"], ""))
    return [{"id": q["id"], "kind": "again", "said": past[q["id"]]} for q in old[:OFFERED]]


def replies_for(opt, rng):
    """The replies the visitor will see for this question: (number in the deck, words, what's kept), four of
    them at random; "Just smile" is always there besides."""
    if opt["kind"] == "callback":
        choices = list(enumerate(FAMILIES[opt["family"]]["replies"], 1))
    else:
        choices = list(enumerate(QUESTIONS[opt["id"]]["replies"], 1))
    shown = sorted(rng.sample(choices, min(REPLIES_SHOWN, len(choices))))
    return [(n, r["say"]) for n, r in shown]


def plan_sitting(state, context, today_asked, sat_today=0, rng=random, now=None):
    """What this sitting offers, fixed before his one call: the pool of things to do, the questions he may
    ask first (q1) and second (q2, depth only), each with the replies that will show."""
    now = now or dt.datetime.now(dt.timezone.utc)
    flags, fill = world_now(state, context, sat_today, now)
    things = [t for t, e in THINGS.items() if fits(e, flags)]
    rng.shuffle(things)
    room = [t for t in things if THINGS[t]["group"] == "room"][:ROOM_MOST]
    rest = [t for t in things if THINGS[t]["group"] != "room"]
    pool = (room[:1] + rest[:2] + room[1:] + rest[2:])[:POOL]      # (one from the room among the first three)
    hist = history(context)
    regular = int((context or {}).get("days") or 0) >= REGULAR_DAYS
    deep = deep_questions(hist, flags, today_asked, (now - dt.timedelta(hours=5)).date()) if regular else []
    fresh = fresh_questions(hist, flags, today_asked, rng)
    q1 = (deep[:1] + fresh)[:OFFERED]
    q2 = deep[:OFFERED]
    labels = iter("abcdef")
    for opt in q1 + [o for o in q2 if o not in q1]:
        opt["key"] = next(labels)
        opt["replies"] = replies_for(opt, rng)
    return {"things": pool, "fill": fill, "q1": q1, "q2": q2, "flags": sorted(flags)}


def ask_words(opt):
    """The question's fixed words (None: he words it himself, for a callback or an old question back)."""
    return QUESTIONS[opt["id"]]["ask"] if opt["kind"] in ("fresh", "follow") else None


def reply_words(opt, n):
    if n == 0:
        return SMILE_SAY
    if opt["kind"] == "callback":
        return FAMILIES[opt["family"]]["replies"][n - 1]["say"]
    return QUESTIONS[opt["id"]]["replies"][n - 1]["say"]


def answer_token(opt, n):
    """One answer in the visit item: 'road.from-2', or a callback 'cb-road.from-2-3' (0: just smiled)."""
    return f"cb-{opt['of']}-{opt['or']}-{n}" if opt["kind"] == "callback" else f"{opt['id']}-{n}"


# ---------------------------------------------------------------- his one call
def setting(name):
    who = name or "a visitor"
    return ("Visitors mostly stay outside your walls and look in on you from the road. Now and then one "
            "asks at the gate to come in and sit by your fire a while; whether you let them in is up to you. "
            f"If you do, {who} walks in through the gate and your doorway and sits on the log across the "
            "hearth from you, in your hall, with the fire between you. They say little.")


def known_line(rec):
    """Plain facts about a visitor he has seen before (from known.json; his own private note stays out)."""
    if not rec or len(rec.get("days") or []) < 2:
        return ""
    did = sorted((rec.get("did") or {}).items(), key=lambda kv: -kv[1])[:4]
    return (f"You've seen this visitor before: they've come by on {known.day_count(rec)} different days "
            f"({'; '.join(k + (f' x{v}' if v > 1 else '') for k, v in did)}).")


def to_him(text):
    """A deck note ('handed him a stick') as he hears it ('handed you a stick')."""
    return re.sub(r"\bhim\b", "you", re.sub(r"\bhis\b", "your", text))


def _date_words(day):
    d = _day_of(day)
    return d.strftime("%b %d").replace(" 0", " ") if d else "before"


def past_lines(context):
    """What he remembers of this visitor at his fire: his name for them, what they told him, what they did."""
    context, out = context or {}, []
    call = re.sub(r"\s+", " ", str(context.get("call") or "")).strip()[:40]
    if call:
        out.append(f"You think of this visitor as '{call}' (your own name for them); you may call them that.")
    hist = history(context)
    notes = [n for n in hist["notes"] if n.get("note")][-NOTES_TOLD:]
    if notes:
        out.append("What they've told you by your fire before:\n" + "\n".join(
            f"- {_date_words(n.get('day'))}: {n['note']}" for n in notes))
    told = hist["told"][-2:]
    if told:
        out.append("What they did and asked about when they sat with you before:\n" + "\n".join(
            f"- {_date_words(t.get('day'))}: " + "; ".join(to_him(THINGS[d]["known"]).replace("{", "").replace("}", "")
                                                       for d in t.get("did") or [] if d in THINGS)
            for t in told if any(d in THINGS for d in t.get("did") or [])))
    return "\n".join(out)


def _option_text(opt):
    head = f"[{opt['key']}] "
    if opt["kind"] in ("fresh", "follow"):
        head += f'"{ask_words(opt)}"'
    elif opt["kind"] == "callback":
        fam = FAMILIES[opt["family"]]
        head += (f"(bring back something they told you on {_date_words(opt.get('day'))}: \"{opt['note']}\" "
                 f"({fam['about']}). Word the question yourself, short, the way you'd ask after it)")
    else:
        said = opt["said"]
        head += (f"(you asked them \"{QUESTIONS[opt['id']]['ask']}\" before; on {_date_words(said.get('day'))} they "
                 f"said \"{reply_words(opt, said.get('r', 0))}\". Ask it again in your own words, with that in view)")
    return head + "\n    They might answer: " + "; ".join(f'{i} "{say}"' for i, (_, say) in enumerate(opt["replies"], 1)) \
        + '; or they just smile.'


def sit_prompt(state, name, plan, today, context=None, now=None):
    context = context or {}
    now = now or dt.datetime.now(dt.timezone.utc)
    step = games.doing_now(state, now)
    needs = state.get("needs") or {}
    mood = (state.get("plan") or {}).get("mood", "content")
    sky = weather.words(sky_now(state, now))
    recent = [r for r in (context.get("recent") or []) if r][-2:]
    lines = [f"TASK: a visitor asks to sit by your fire\n",
             f"{name or 'A visitor'} is at your gate and asks if they might come in and sit by your fire with you a while.",
             f"It is {part_of_day(now)}; the weather: {sky}.",
             f"Right now you are: {step.get('note') or step.get('action') or 'about the keep'} (they can see you from the "
             "gate; whatever you say to them stays true to that).",
             f"Your mood: {mood}. How you feel (0-100): rest {round(needs.get('rest', 0))}, warmth "
             f"{round(needs.get('warmth', 0))}, inspiration {round(needs.get('inspiration', 0))}, "
             f"spirit {round(needs.get('spirit', 0))}."]
    out = went_out_today(state, now)
    if out:
        lines.append(f"Earlier today you went out beyond the walls, to the {out}{' to fell trees' if out == 'forest' else ' to fish'}.")
    if context.get("being") and "being_today" in plan["flags"]:
        lines.append(f"A being came to the keep today: the {plan['fill']['being']}.")
    if recent:
        lines.append("Your diary today, most recent last:\n" + "\n".join(f"- {r}" for r in recent))
    if context.get("known"):
        lines.append(context["known"])
    past = past_lines(context)
    if past:
        lines.append(past)
    lines.append("Before this one, " + (f"{today} visitor{'s' if today != 1 else ''} sat by your fire today"
                                        if today else "nobody else has sat by your fire today")
                 + ". That is how it is: if asked, keep to it, and don't make up what anyone did or left.")
    things = plan["things"]
    lines.append("While they sit, they may do or ask one of these at a time (most won't happen; have a short answer "
                 "or reaction ready for each, one or two short sentences, written for that one alone):\n"
                 + "\n".join(f"[{t}] {button(t, plan['fill'])}" for t in things))
    shape = {}
    if plan["q1"]:
        lines.append("Partway through, you may ask them something of your own: choose ONE of these, or none. "
                     "Then they answer with one of the replies shown (or just smile), and you react to that "
                     "answer in your own words (what it makes you think or say back, never just their words again):\n"
                     + "\n".join(_option_text(o) for o in plan["q1"]))
        shape["ask"] = ('{"pick": "the letter you chose, or \\"\\" for none", "say": "the question as you ask it '
                        '(for a question in quotes, those words)", "1": "your reaction if they answer 1", "2": "...", '
                        '"3": "...", "4": "...", "smile": "your reaction if they just smile"}')
    if plan["q2"]:
        lines.append("If they stay a good while and you want to, you may ask ONE more later, only one of these "
                     "(not the one you asked first), or none:\n"
                     + "\n".join(_option_text(o) if o not in plan["q1"] else f"[{o['key']}] (as above)" for o in plan["q2"]))
        shape["ask2"] = '{the same as "ask", or {"pick": ""}}'
    lines.append("Whether you let them in is up to you; either is fine. Answer as JSON:\n"
                 '{"sit": true or false,\n'
                 ' "open": "if you let them in: what you say as they sit down, in your own words for this visitor and this moment, not a stock greeting; if not: what you call back through the gate (one or two short sentences)",\n'
                 ' "things": {' + ", ".join(f'"{t}": "..."' for t in things) + '} (leave out if you don\'t let them in),\n'
                 + "".join(f' "{k}": {v},\n' for k, v in shape.items()) +
                 ' "quiet": "if you both sit a long while without talking: what you say when the quiet ends (\\"\\" if you\'d say nothing)",\n'
                 ' "bye": "what you say as they get up to go, one short sentence"}\n'
                 "Only the words you say out loud to them: no stage directions, no quotes, no asterisks.")
    return "\n".join(lines)


def clean(text, cap=MAX_LINE):
    text = re.sub(r"\s+", " ", str(text or "")).strip().strip('"').strip("“”").strip()
    text = re.sub(r"\*[^*]{0,80}\*", "", text).strip()          # (no *pokes the fire*)
    text = text.replace(" — ", ", ").replace("—", ", ").replace(" - ", ", ")
    if not text or text.lower() in ("(quiet)", "quiet", "...", "…") or len(text) > cap:
        return ""
    return text


def _read_ask(raw, options, exclude=None):
    """His chosen question and his reaction to each reply, or None (none chosen, or any piece missing:
    then no question this sitting rather than half of one)."""
    if not isinstance(raw, dict):
        return None
    m = re.match(r"\W*([a-z])(?![a-z])", str(raw.get("pick") or "").strip().lower())   # ('a', '[a]', 'a)', '(A)')
    opt = next((o for o in options if m and o["key"] == m.group(1)), None)
    if not opt or (exclude and opt is exclude):
        return None
    say = ask_words(opt) or clean(raw.get("say"), 200)
    nested = next((raw[k] for k in ("reacts", "reactions", "replies") if isinstance(raw.get(k), dict)), {})
    got = {**nested, **raw}
    reacts = {n: clean(got.get(str(i))) for i, (n, _) in enumerate(opt["replies"], 1)}
    reacts[0] = clean(got.get(SMILE))
    if not say or not all(reacts.values()):
        return None
    if any(echoes(r, say_r) for (n, say_r), r in zip(opt["replies"], [reacts[n] for n, _ in opt["replies"]])):
        return None                # a reaction that only says their words back: no question rather than a parrot
    return {"opt": opt, "say": say, "reacts": reacts}


def echoes(react, reply):
    """True if his reaction is nothing but their reply said back (case and punctuation aside)."""
    words = lambda t: re.findall(r"[a-z0-9']+", str(t).lower())
    left, theirs = words(react), words(reply)
    for i in range(len(left) - len(theirs) + 1):          # (their words, in order, taken out once)
        if theirs and left[i:i + len(theirs)] == theirs:
            left = left[:i] + left[i + len(theirs):]
            break
    return not left


def read_reply(reply, plan):
    """His JSON, tidied: (sit, {"open", "things", "ask", "ask2", "quiet", "bye"}) or (None, None) if unreadable."""
    try:
        data = json.loads(re.search(r"\{[\s\S]*\}", reply or "").group(0))
    except (AttributeError, ValueError):
        return None, None
    if not isinstance(data, dict):
        return None, None
    sit = games.invitation_choice(data.get("sit"))
    if sit is None:
        return None, None
    things = data.get("things") if isinstance(data.get("things"), dict) else {}
    out = {"open": clean(data.get("open")), "quiet": clean(data.get("quiet")), "bye": clean(data.get("bye"), 160),
           "things": {t: w for t in plan["things"] if (w := clean(things.get(t)))}}
    out["ask"] = _read_ask(data.get("ask"), plan["q1"])
    out["ask2"] = _read_ask(data.get("ask2"), plan["q2"], exclude=(out["ask"] or {}).get("opt")) if out["ask"] else None
    if sit and not (out["open"] and len(out["things"]) >= min(SHOWN, len(plan["things"]))):
        return None, None          # a yes with too little to go on: no sitting rather than a half one
    return sit, out


def public_lines(said):
    out = [said["open"], said["quiet"], said["bye"]] + list(said["things"].values())
    for key in ("ask", "ask2"):
        if said.get(key):
            out += [said[key]["say"]] + list(said[key]["reacts"].values())
    return [t for t in out if t]


# How a visitor chooses to look by the fire (the Visit tab, before they ask; kept only in their own cookie, never in the
# visit's record or on GitHub). Not asked as man or woman: hair, build, cloak colour, each may be left to chance. The
# page (docs/creatures.js GUEST_HAIR / GUEST_CLOAKS / guestChoice) has the same lists in the same order.
LOOK_HAIR = ("long", "tied back", "short", "shaved")
LOOK_BUILD = ("slighter", "taller")
LOOK_CLOAK = ("moss green", "slate grey", "deep blue", "ochre", "plum", "charcoal", "brown", "teal")
CHANCE = "left to chance"


def look_choice(raw):
    """A choice as (hair, build, cloak), each 0 = left to chance or 1.. = that option, from anything (a cookie, a
    tuple): only the listed options pass; anything else is chance. '' when nothing was chosen."""
    if isinstance(raw, str):
        raw = raw.split(".") if re.fullmatch(r"[0-9]\.[0-9]\.[0-9]", raw) else ()
    try:
        vals = [int(v) for v in raw][:3] if raw and len(raw) == 3 else [0, 0, 0]
    except (TypeError, ValueError):
        vals = [0, 0, 0]
    return tuple(v if 0 <= v <= len(opts) else 0 for v, opts in zip(vals, (LOOK_HAIR, LOOK_BUILD, LOOK_CLOAK)))


def look_cookie(choice):
    """The choice as its cookie value ('h.b.c')."""
    return ".".join(str(v) for v in look_choice(choice))


def look_of(who, sid, choice=None):
    """A number the page builds the guest from (face, cloak): the same visitor always looks the same.
    Never the fingerprint itself (every watcher's page gets it). What they chose (look_choice) rides above
    the random part: look = random (< 1e6) + 1e6 * ((hair * 3 + build) * 9 + cloak); nothing chosen = random alone."""
    hair, build, cloak = look_choice(choice)
    base = int(hashlib.sha256(f"fire-look:{who or sid}".encode()).hexdigest()[:8], 16) % 1000000
    return base + 1000000 * ((hair * 3 + build) * 9 + cloak)


class Hearth:
    """The one seat across the hearth. Every method is safe to call from any viewer's thread."""

    def __init__(self, speak=None, check=None, record=None, clock=time.time, rng=None):
        self.lock = threading.Lock()
        self.s = None              # the sitting now (None: the seat is free)
        self.speak = speak         # speak(system, prompt, max_tokens, json_mode) -> text or None
        self.check = check         # check(text) -> True / False / None (couldn't run: treated as no)
        self.record = record       # record(snapshot): the end of a sitting, for his memory
        self.clock = clock
        self.rng = rng or random.Random()
        self.date, self.asks, self.sat, self.today = keeper_date(), {}, 0, {}
        # (today: questions asked each visitor today, which his memory won't hold until his next wake-up)

    # ---------------------------------------------------------------- what every viewer sees
    def view(self, sid):
        with self.lock:
            self._expire()
            s = self.s
            if not s:
                return {"sit": None, "me": "free"}
            now = self.clock()
            mine = sid == s["sid"]
            public = {k: s[k] for k in ("id", "name", "status", "look")}
            public["age"] = round(now - s["since"], 2)
            public["lines"] = [{k: l[k] for k in ("id", "who", "text", "kind", "act")} for l in s["lines"] if l["at"] <= now][-8:]
            if mine:
                if s["status"] == "declined":
                    public["reason"] = s["reason"]
                q = s.get("question")
                if q and q["at"] <= now:
                    public["replies"] = [[f"r{i}", say] for i, (_, say) in enumerate(q["opt"]["replies"], 1)] + [[SMILE, SMILE_SAY]]
                    public["picks"] = []
                else:
                    public["picks"] = [[t, button(t, s["plan"]["fill"])] for t in s["shown"]]
                public["can_pick"] = self._can_pick(s, now)
                public["quiet_done"] = QUIET in s["asked"]
            return {"sit": public, "me": "sitter" if mine else "watcher"}

    def seen(self, sid):
        with self.lock:
            if self.s and self.s["sid"] == sid:
                self.s["seen"] = self.clock()

    def busy(self):
        with self.lock:
            self._expire()
            return self.s is not None

    # ---------------------------------------------------------------- asking
    def invite(self, sid, who, name, state, identity, context=None, game_busy=False, look=None):
        """A visitor asks to sit with him (look: how they chose to look, look_choice). Returns (ok, message for the visitor)."""
        name = name if name and NAME.fullmatch(name) else ""
        no = world_says_no(state, game_busy)
        with self.lock:
            self._expire()
            self._roll_day()
            if self.s:
                return False, NO_LINES["busy"]
            if no:
                return False, NO_LINES[no]
            if sum(self.asks.values()) >= PER_DAY:
                return False, NO_LINES["today"]
            if self.asks.get(who or sid, 0) >= PER_VISITOR:
                return False, NO_LINES["you"]
            self.asks[who or sid] = self.asks.get(who or sid, 0) + 1
            now = self.clock()
            plan = plan_sitting(state, context, self.today.get(who or sid, set()), self.sat, self.rng)
            self.s = {"id": uuid.uuid4().hex[:10], "sid": sid, "who": who, "name": name, "status": "asking",
                      "look": look_of(who, sid, look), "since": now, "seen": now, "lines": [], "asked": [], "plan": plan,
                      "shown": [], "queue": [], "said": {}, "ready_at": 0, "ending": "", "recorded": False,
                      "question": None, "answers": [], "asked_q": 0, "since_answer": 0}
            sitting_id, today = self.s["id"], self.sat
        threading.Thread(target=self._decide, args=(sitting_id, name, plan, today, state, identity, context or {}),
                         daemon=True).start()
        return True, "You knock at the gate and ask. He looks up…"

    def _decide(self, sitting_id, name, plan, today, state, identity, context):
        system = games.persona(identity) + "\n\n" + setting(name)
        reply = self.speak(system, sit_prompt(state, name, plan, today, context), SIT_TOKENS, True) if self.speak else None
        sit, said = read_reply(reply, plan)
        if said is not None and self.check:
            if sit is False:
                # Only the opening can be spoken. Withholding it doesn't undo his no.
                if said["open"] and self.check(f"- {said['open']}") is not True:
                    said["open"] = ""
            elif self.check("\n".join(f"- {t}" for t in public_lines(said))) is not True:
                sit, said = None, None     # the check wouldn't pass it (or couldn't run): no sitting
        with self.lock:
            s = self.s
            if not s or s["id"] != sitting_id or s["status"] != "asking":
                return
            now = self.clock()
            if sit is None:                # no answer could be had: no sitting, no guess at his words
                s.update(status="declined", reason="quiet", since=now)
                return
            if not sit:
                s.update(status="declined", reason="choice", since=now)
                if said["open"]:
                    self._line(s, "rooken", said["open"], "decline", now)
                return
            ready = [t for t in plan["things"] if t in said["things"]]
            s.update(status="coming", since=now, said=said, shown=ready[:SHOWN], queue=ready[SHOWN:])
            self.sat += 1
            self._line(s, "rooken", said["open"], "open", now + WALK_IN + 1.5)
            s["ready_at"] = now + WALK_IN + 1.5 + self._read_time(said["open"])

    # ---------------------------------------------------------------- the sitter's picks
    def pick(self, sid, pid):
        """The sitter does one of the things on offer, answers his question (r1-r4, or SMILE), sits quietly
        (QUIET) or says goodbye (BYE). Anything else, or out of turn, is refused."""
        with self.lock:
            self._expire()
            s = self.s
            if not s or s["sid"] != sid or s["status"] not in ("coming", "sitting"):
                return False
            now = self.clock()
            s["seen"] = now
            if pid == BYE:
                self._goodbye(s, now, "bye")
                return True
            if not self._can_pick(s, now):
                return False
            q = s.get("question")
            if q:                                          # his question waits for its answer, and only that
                if pid == SMILE:
                    n = 0
                elif re.fullmatch(r"r[1-4]", pid or "") and int(pid[1]) <= len(q["opt"]["replies"]):
                    n = q["opt"]["replies"][int(pid[1]) - 1][0]
                else:
                    return False
                said = q["reacts"][n]
                self._line(s, "visitor", reply_words(q["opt"], n) if n else PICK_WORDS[SMILE], "reply", now, act=SMILE if not n else "")
                self._line(s, "rooken", said, "react", now + THINK)
                s["answers"].append(answer_token(q["opt"], n))
                s["question"], s["since_answer"] = None, 0
                s["ready_at"] = now + THINK + self._read_time(said)
                return True
            if pid == QUIET:
                if QUIET in s["asked"]:
                    return False
                s["asked"].append(QUIET)
                self._line(s, "visitor", PICK_WORDS[QUIET], "quiet", now, act=QUIET)
                if s["said"].get("quiet"):
                    self._line(s, "rooken", s["said"]["quiet"], "quiet", now + QUIET_WAIT)
                s["ready_at"] = now + QUIET_WAIT + (self._read_time(s["said"]["quiet"]) if s["said"].get("quiet") else 0)
            elif pid in s["shown"]:
                answer = s["said"]["things"][pid]
                s["asked"].append(pid)
                s["shown"] = [t for t in s["shown"] if t != pid] + s["queue"][:1]
                s["queue"] = s["queue"][1:]
                self._line(s, "visitor", button(pid, s["plan"]["fill"]), "do", now, act=pid)
                self._line(s, "rooken", answer, "answer", now + THINK)
                s["ready_at"] = now + THINK + self._read_time(answer)
            else:
                return False
            s["since_answer"] += 1
            return True

    def leave(self, sid):
        """The sitter's page is closing (or they walked off): he sees them out."""
        with self.lock:
            s = self.s
            if s and s["sid"] == sid and s["status"] in ("coming", "sitting"):
                self._goodbye(s, self.clock(), "bye")

    # ---------------------------------------------------------------- housekeeping
    @staticmethod
    def _read_time(text):
        return max(3.5, min(11, len(text or "") * .06)) + PICK_GAP

    def _can_pick(self, s, now):
        q = s.get("question")
        return s["status"] == "sitting" and now >= s["ready_at"] and (not q or now >= q["at"])

    def _line(self, s, who, text, kind, at, act=""):
        s["lines"].append({"id": uuid.uuid4().hex[:6], "who": who, "text": text, "kind": kind, "at": at, "act": act})

    def _his_turn(self, s, now):
        """Partway through he asks his question; a second one later, only if he chose to and they've stayed."""
        if s["status"] != "sitting" or s.get("question") or now < s["ready_at"]:
            return
        said, sat_for = s["said"], now - s.get("sat_at", s["since"])
        if s["asked_q"] == 0 and said.get("ask") and (s["asked"] or sat_for >= FIRST_ASK):
            nxt = said["ask"]
        elif (s["asked_q"] == 1 and said.get("ask2") and s["answers"] and s["since_answer"] >= SECOND_GAP
              and sat_for >= SECOND_ASK):
            nxt = said["ask2"]
        else:
            return
        s["asked_q"] += 1
        s["question"] = {**nxt, "at": now + 1}
        self._line(s, "rooken", nxt["say"], "ask", now + 1)
        opt = nxt["opt"]
        mark = "cb:" + f"{opt['of']}-{opt['or']}" if opt["kind"] == "callback" else opt["id"]
        self.today.setdefault(s["who"] or s["sid"], set()).add(mark)

    def _goodbye(self, s, now, ending):
        """They get up to go (or are seen off): his goodbye, then they walk out."""
        s["lines"] = [l for l in s["lines"] if l["at"] <= now]   # (going before he spoke: he doesn't say it)
        s["question"] = None
        start = now
        if ending == "bye":
            self._line(s, "visitor", "Goodnight." if dark() else "I should be going.", "bye", start)
        if s["said"].get("bye"):
            self._line(s, "rooken", s["said"]["bye"], "bye", start + 1.5)
        s.update(status="leaving", since=start + 1.5 + 3, ending=ending)
        self._finish(s)

    def _finish(self, s):
        if s["recorded"]:
            return
        s["recorded"] = True
        if self.record:
            snapshot = {k: s[k] for k in ("who", "name", "asked", "answers", "ending")}
            threading.Thread(target=self.record, args=(snapshot,), daemon=True).start()

    def _roll_day(self):
        if self.date != keeper_date():
            self.date, self.asks, self.sat, self.today = keeper_date(), {}, 0, {}

    def _expire(self):
        s = self.s
        if not s:
            return
        now = self.clock()
        status, age = s["status"], now - s["since"]
        if status in LINGER and age > LINGER[status]:
            self.s = None
        elif status == "asking" and age > ASK_GONE:
            self.s = None
        elif status == "coming" and age >= WALK_IN:
            s.update(status="sitting", since=s["since"] + WALK_IN, sat_at=s["since"] + WALK_IN)
        elif status == "leaving" and age >= LEAVE:
            s.update(status="over", since=now)
        elif status in ("coming", "sitting") and now - s["seen"] > GONE:
            self._goodbye(s, now, "left")
        elif status == "sitting" and now - s.get("sat_at", s["since"]) > MAX_SIT:
            self._goodbye(s, now, "long")
        else:
            self._his_turn(s, now)


# ---------------------------------------------------------------- the visit it leaves behind
# "<what they did>:<ending>:<name>:<their answers>", e.g. "stick.hands.quiet:bye:Wren:road.from-2+cb-home.fire-5-1".
# It rides in the Visit run's public title, so it stays short (ids, never words) and the reader is strict: a
# title that ever came back cut short simply doesn't parse, and that sitting is lost rather than misread.
MAX_DID = 7
_Q = r"[a-z0-9]+\.[a-z0-9]+"
ITEM = re.compile(r"^((?:[a-z]{2,10}\.){0,%d}[a-z]{2,10}|-):(bye|left|long):([^\W\d_]{2,16}|-):"
                  r"((?:(?:cb-%s-\d-\d|%s-\d)\+)?(?:cb-%s-\d-\d|%s-\d)|-)$" % (MAX_DID - 1, _Q, _Q, _Q, _Q))


def visit_item(snapshot):
    """The Visit run's item for a sitting: what they did (ids, in order), how it ended, a screened name, and
    their answers to his questions."""
    did = ".".join(p for p in (snapshot.get("asked") or []) if p in THINGS or p == QUIET)
    did = ".".join(did.split(".")[:MAX_DID]) or "-"
    name = snapshot["name"] if NAME.fullmatch(snapshot.get("name") or "") else "-"
    answers = "+".join((snapshot.get("answers") or [])[:2]) or "-"
    return f"{did}:{snapshot.get('ending') or 'bye'}:{name}:{answers}"


def parse_answer(token):
    """'road.from-2' -> {"q", "r"}; 'cb-road.from-2-3' -> {"q": "cb", "of", "or", "r"}; None if not real."""
    m = re.fullmatch(r"cb-(%s)-(\d)-(\d)" % _Q, token) or re.fullmatch(r"(%s)-(\d)" % _Q, token)
    if not m:
        return None
    if token.startswith("cb-"):
        q, n, r = m.group(1), int(m.group(2)), int(m.group(3))
        base = QUESTIONS.get(q)
        if not base or not 0 < n <= len(base["replies"]):
            return None
        fam = base["replies"][n - 1].get("back")
        if fam not in FAMILIES or r > len(FAMILIES[fam]["replies"]):
            return None
        return {"q": "cb", "of": q, "or": n, "r": r, "family": fam}
    q, r = m.group(1), int(m.group(2))
    if q not in QUESTIONS or r > len(QUESTIONS[q]["replies"]):
        return None
    return {"q": q, "r": r}


def parse_item(item):
    m = ITEM.match(item or "")
    if not m:
        return None
    did = [] if m.group(1) == "-" else m.group(1).split(".")
    if any(p not in THINGS and p != QUIET for p in did) or len(set(did)) != len(did):
        return None
    answers = [] if m.group(4) == "-" else [parse_answer(t) for t in m.group(4).split("+")]
    if any(a is None for a in answers) or len({(a["q"], a.get("of")) for a in answers}) != len(answers):
        return None
    return {"asked": did, "ending": m.group(2), "name": "" if m.group(3) == "-" else m.group(3), "answers": answers}


def note_of(answer, old_note=""):
    """What being known keeps from one answer ("" for a smile: nothing is remembered)."""
    if not answer["r"]:
        return ""
    if answer["q"] == "cb":
        base = QUESTIONS[answer["of"]]["replies"][answer["or"] - 1]["known"]
        return FAMILIES[answer["family"]]["replies"][answer["r"] - 1]["known"].replace("{note}", old_note or base)
    return QUESTIONS[answer["q"]]["replies"][answer["r"] - 1]["known"]


def news_line(sits):
    """What he hears at his next wake-up: who sat with him, what they did, and how they answered him."""
    out = []
    for s in sits:
        who = s["name"] or "a visitor"
        bit = f"{who} sat with you by the fire"
        did = [to_him(THINGS[p]["known"]).replace("{", "").replace("}", "") for p in s["asked"] if p in THINGS]
        if did:
            bit += " (they " + ", ".join(did) + ")"
        if QUIET in s["asked"]:
            bit += "; you sat in quiet a while"
        for a in s.get("answers") or []:
            if a["q"] == "cb":
                said = FAMILIES[a["family"]]["replies"][a["r"] - 1]["say"] if a["r"] else ""
                bit += (f"; you asked after something they'd told you before ({QUESTIONS[a['of']]['replies'][a['or'] - 1]['known']})"
                        + (f' and they said "{said}"' if said else " and they just smiled"))
            else:
                said = QUESTIONS[a["q"]]["replies"][a["r"] - 1]["say"] if a["r"] else ""
                bit += f'; you asked them "{QUESTIONS[a["q"]]["ask"]}"' + (f' and they said "{said}"' if said else " and they just smiled")
        bit += {"bye": "", "left": "; they slipped off without a goodbye", "long": "; you saw them off after a long while"}[s["ending"]]
        out.append(bit)
    return ("- By your fire (visitors you let in to sit across the hearth from you): " + "; ".join(out) + ".") if out else ""
