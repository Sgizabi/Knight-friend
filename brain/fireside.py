"""Sit by the fire: a visitor asks to come in and sit with Rooken a while, across the hearth in his hall
(the Visit tab). Keeper's choices (2026-12-11): inside, by his own hearth (visitors otherwise stay outside
the walls); one AI call per sitting; the visitor never types, only picks.

How a sitting goes:
- A visitor calls at the gate. The limits of his world come first and need no call: asleep, a being about,
  worn right out, out beyond the walls, or busy at the game stone. Then ONE call, in his voice: whether he
  lets them in (his choice), what he says as they sit, his answer ready for each of the three things they
  might ask, something he might say after a long quiet (or nothing), and goodbye. A second, small call is
  the same public check as everything else he publishes; anything it won't pass, and there is no sitting.
- They walk in from the west gate to the log across the hearth, he comes to his seat by the fire, and his
  lines come out one at a time, at the pace of a real talk: everyone on the home page sees it in the keep.
- The visitor picks: one of three things to ask (fixed words, from a deck that fits his day), sit quietly a
  while, or say goodnight. One sitter at a time; a few a day; their own share of the talk allowance.
- When it ends it goes to him as a visit of kind "sit" (the picks, a screened name, and their fingerprint),
  so he hears of it at his next wake-up, and being known (known.py) counts it.

Why one call: no waiting after each pick (his answers are ready), and a sitting costs ~2k tokens. The
trade-off: he can't hear what was just said before answering the next thing (each answer is written for
its question alone).
"""
import datetime as dt
import hashlib
import json
import random
import re
import threading
import time
import uuid

import games
import weather

# The switch: the Visit tab's fire section (and the keep's guest) stay hidden until released (keeper's say).
# Until then it shows with ?fire in the home page's address. Release: True here and FIRE_OPEN in docs/keep.html.
OPEN = False

# What the visitor can ask (the words are these, never theirs). light: small talk about the room or the night.
PICKS = {
    "day":      ("How has your day been?", False),
    "making":   ("What have you been working on?", False),
    "thinking": ("What's on your mind?", False),
    "strange":  ("Seen anything strange lately?", False),
    "before":   ("Do you ever wonder who you were before?", False),
    "fire":     ("It's a good fire.", True),
    "out":      ("How was it out beyond the walls today?", True),    # (only if he went out today)
    "dark":     ("It's dark out there tonight.", True),              # (only after dark)
    "wind":     ("Hear that wind?", True),                           # (only in wind or a gale)
    "rain":     ("Listen to that rain.", True),                      # (only in rain or a storm)
    "snow":     ("It's snowing out there.", True),                   # (only in snow)
}
QUIET, BYE = "quiet", "bye"
PICK_WORDS = {QUIET: "(sits quietly a while)"}

PER_DAY = 14            # asks a day, all visitors together (each costs a call)
PER_VISITOR = 2         # asks a day from any one visitor
SIT_TOKENS = 1800       # his one call (the low thinking counts too)
CHECK_TOKENS = 500
WALK_IN = 20            # seconds from the gate to the log by the hearth (the page walks them at this pace)
THINK = 2.5             # a beat before he answers
QUIET_WAIT = 24         # a long quiet, then maybe a word
PICK_GAP = 4            # after his answer appears, before they can ask the next
LEAVE = 18              # seconds to walk back out of the gate
MAX_SIT = 480           # a sitting ends on its own after this long (he sees them off)
GONE = 45               # seconds without a sign of the sitter: they've slipped away
ASK_GONE = 60           # an answer that never came
LINGER = {"declined": 14, "over": 4}
MAX_LINE = 280
NAME = games.NAME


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


def choose_picks(state, rng=random, now=None):
    """Three things the visitor might ask: two from the deeper ones, one small (fits the hour and sky)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    sky = (sky_now(state, now) or {}).get("kind", "clear")
    light = ["fire"]
    if went_out_today(state, now):
        light.append("out")
    if dark(now):
        light.append("dark")
    if sky in ("wind", "gale"):
        light.append("wind")
    elif sky in ("rain", "storm"):
        light.append("rain")
    elif sky == "snow":
        light.append("snow")
    deep = [p for p, (_, small) in PICKS.items() if not small]
    return rng.sample(deep, 2) + [rng.choice(light)]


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
    return (f"You've seen this visitor before: they've come by on {len(rec['days'])} different days "
            f"({'; '.join(k + (f' x{v}' if v > 1 else '') for k, v in did)}).")


def sit_prompt(state, name, picks, today, context=None, now=None):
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
    if recent:
        lines.append("Your diary today, most recent last:\n" + "\n".join(f"- {r}" for r in recent))
    if context.get("known"):
        lines.append(context["known"])
    lines.append(f"Visitors who sat by your fire today before this one: {today}.")
    lines.append("If you let them in, they may ask you one of these (they choose one, or none; have an answer "
                 "ready for each, written for that question alone):\n"
                 + "\n".join(f'[{p}] "{PICKS[p][0]}"' for p in picks))
    lines.append("Whether you let them in is up to you; either is fine. Answer as JSON:\n"
                 '{"sit": true or false,\n'
                 ' "open": "if you let them in: what you say as they sit down; if not: what you call back through the gate (one or two short sentences)",\n'
                 ' "answers": {' + ", ".join(f'"{p}": "..."' for p in picks) + '} (your answer to each, one to three short sentences, true to your day; leave out if you don\'t let them in),\n'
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


def read_reply(reply, picks):
    """His JSON, tidied: (sit, {"open", "answers", "quiet", "bye"}) or (None, None) if unreadable."""
    try:
        data = json.loads(re.search(r"\{[\s\S]*\}", reply or "").group(0))
    except (AttributeError, ValueError):
        return None, None
    if not isinstance(data, dict):
        return None, None
    sit = data.get("sit") is True or str(data.get("sit")).lower() == "true"
    answers = data.get("answers") if isinstance(data.get("answers"), dict) else {}
    out = {"open": clean(data.get("open")), "quiet": clean(data.get("quiet")), "bye": clean(data.get("bye"), 160),
           "answers": {p: clean(answers.get(p)) for p in picks}}
    if sit and not (out["open"] and all(out["answers"].values())):
        return None, None          # a yes with missing pieces: no sitting rather than a half one
    return sit, out


def look_of(who, sid):
    """A number the page builds the guest from (face, cloak): the same visitor always looks the same.
    Never the fingerprint itself (every watcher's page gets it)."""
    return int(hashlib.sha256(f"fire-look:{who or sid}".encode()).hexdigest()[:8], 16) % 1000000


class Hearth:
    """The one seat across the hearth. Every method is safe to call from any viewer's thread."""

    def __init__(self, speak=None, check=None, record=None, clock=time.time):
        self.lock = threading.Lock()
        self.s = None              # the sitting now (None: the seat is free)
        self.speak = speak         # speak(system, prompt, max_tokens, json_mode) -> text or None
        self.check = check         # check(text) -> True / False / None (couldn't run: treated as no)
        self.record = record       # record(snapshot): the end of a sitting, for his memory
        self.clock = clock
        self.date, self.asks, self.sat = keeper_date(), {}, 0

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
            public["lines"] = [{k: l[k] for k in ("id", "who", "text", "kind")} for l in s["lines"] if l["at"] <= now][-8:]
            if mine:
                public["picks"] = [[p, PICKS[p][0]] for p in s["picks"] if p not in s["asked"]]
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
    def invite(self, sid, who, name, state, identity, context=None, game_busy=False):
        """A visitor asks to sit with him. Returns (ok, message for the visitor)."""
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
            self.s = {"id": uuid.uuid4().hex[:10], "sid": sid, "who": who, "name": name, "status": "asking",
                      "look": look_of(who, sid), "since": now, "seen": now, "lines": [], "asked": [],
                      "picks": choose_picks(state), "said": {}, "ready_at": 0, "ending": "", "recorded": False}
            sitting_id, picks, today = self.s["id"], list(self.s["picks"]), self.sat
        threading.Thread(target=self._decide, args=(sitting_id, name, picks, today, state, identity, context or {}),
                         daemon=True).start()
        return True, "You knock at the gate and ask. He looks up…"

    def _decide(self, sitting_id, name, picks, today, state, identity, context):
        system = games.persona(identity) + "\n\n" + setting(name)
        reply = self.speak(system, sit_prompt(state, name, picks, today, context), SIT_TOKENS, True) if self.speak else None
        sit, said = read_reply(reply, picks)
        if said is not None and self.check:
            public = [said["open"], said["quiet"], said["bye"]] + list(said["answers"].values())
            if self.check("\n".join(f"- {t}" for t in public if t)) is not True:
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
            s.update(status="coming", since=now, said=said)
            self.sat += 1
            self._line(s, "rooken", said["open"], "open", now + WALK_IN + 1.5)
            s["ready_at"] = now + WALK_IN + 1.5 + self._read_time(said["open"])

    # ---------------------------------------------------------------- the sitter's picks
    def pick(self, sid, pid):
        """The sitter asks something (a PICKS id), sits quietly (QUIET) or says goodbye (BYE)."""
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
            if not self._can_pick(s, now) or pid in s["asked"] or (pid != QUIET and pid not in s["picks"]):
                return False
            s["asked"].append(pid)
            if pid == QUIET:
                self._line(s, "visitor", PICK_WORDS[QUIET], "quiet", now)
                if s["said"].get("quiet"):
                    self._line(s, "rooken", s["said"]["quiet"], "quiet", now + QUIET_WAIT)
                s["ready_at"] = now + QUIET_WAIT + (self._read_time(s["said"]["quiet"]) if s["said"].get("quiet") else 0)
            else:
                answer = s["said"]["answers"][pid]
                self._line(s, "visitor", PICKS[pid][0], "ask", now)
                self._line(s, "rooken", answer, "answer", now + THINK)
                s["ready_at"] = now + THINK + self._read_time(answer)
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
        return s["status"] == "sitting" and now >= s["ready_at"]

    def _line(self, s, who, text, kind, at):
        s["lines"].append({"id": uuid.uuid4().hex[:6], "who": who, "text": text, "kind": kind, "at": at})

    def _goodbye(self, s, now, ending):
        """They get up to go (or are seen off): his goodbye, then they walk out."""
        s["lines"] = [l for l in s["lines"] if l["at"] <= now]   # (going before he spoke: he doesn't say it)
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
            snapshot = {k: s[k] for k in ("who", "name", "asked", "ending")}
            threading.Thread(target=self.record, args=(snapshot,), daemon=True).start()

    def _roll_day(self):
        if self.date != keeper_date():
            self.date, self.asks, self.sat = keeper_date(), {}, 0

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


# ---------------------------------------------------------------- the visit it leaves behind
def visit_item(snapshot):
    """The Visit run's item for a sitting: what they asked (ids, in order), how it ended, a screened name."""
    asked = ".".join(p for p in snapshot.get("asked") or [] if p in PICKS or p == QUIET) or "-"
    name = snapshot["name"] if NAME.fullmatch(snapshot.get("name") or "") else "-"
    return f"{asked}:{snapshot.get('ending') or 'bye'}:{name}"


ITEM = re.compile(r"^((?:[a-z]{2,10}\.){0,7}[a-z]{2,10}|-):(bye|left|long):([^\W\d_]{2,16}|-)$")


def parse_item(item):
    m = ITEM.match(item or "")
    if not m:
        return None
    asked = [] if m.group(1) == "-" else m.group(1).split(".")
    if any(p not in PICKS and p != QUIET for p in asked) or len(set(asked)) != len(asked):
        return None
    return {"asked": asked, "ending": m.group(2), "name": "" if m.group(3) == "-" else m.group(3)}


def news_line(sits):
    """What he hears at his next wake-up: who sat with him, and what they asked."""
    out = []
    for s in sits:
        who = s["name"] or "a visitor"
        asks = [PICKS[p][0] for p in s["asked"] if p in PICKS]
        bit = f"{who} sat with you by the fire"
        if asks:
            bit += " and asked " + " / ".join(f'"{a}"' for a in asks)
        if QUIET in s["asked"]:
            bit += "; you sat in quiet a while"
        bit += {"bye": "", "left": "; they slipped off without a goodbye", "long": "; you saw them off after a long while"}[s["ending"]]
        out.append(bit)
    return ("- By your fire (visitors you let in to sit across the hearth from you): " + "; ".join(out) + ".") if out else ""
