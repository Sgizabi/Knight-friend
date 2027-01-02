"""How living works: waking, choosing, making, resting, meeting what comes, and writing it down.

Shared by everyone who lives here. Nothing in this file says who anyone is: that is in the resident's own
file (knight.py for Rooken), which gives their opening text, where their records are, and anything only
they have (Rooken's gate, letters and visitors).

Each resident reads and writes one folder, self.world, and publishes to one, self.docs. Nothing here may
open another resident's records. brain/same_life.py proves a change here leaves Rooken's life as it was.
"""

import datetime as dt
import json
import os
import random
import re
import time

import craft
import life
import courtyard
import continuity
import field_journal
import visitors as visits
import wake_store
import weather
import animals
import creatures
import encounters
import minds
import kin
import neighbours
import people
import outdoors
import possessions
from llm import PUBLIC_POLICY, TPM_LIMIT, DailyLimit, LLMError, diary_excerpt, parse_json, read_verdict

LONG_ROUNDS = int(os.environ.get("KNIGHT_LONG_ROUNDS", "4"))
ROUND_PAUSE = int(os.environ.get("KNIGHT_ROUND_PAUSE", "180"))
# Workshop pages: what the knight is asked to stay under, and the most that is kept.
# Small enough that rewriting a whole page fits in one request on Groq's free plan.
PAGE_TARGET = 6000
PAGE_LIMIT = 7500
NEWS_CHARS = 2000   # a meeting as he is told it for his next diary entry (his longest so far: about 1,500 of what happened)
CHECK_CHARS = 9000  # existing content limit for the public checker
INVENT = "invent"       # the activity for coming up with a pastime of its own
# The diary (and its reflection) runs a little less random than its creative work, which
# trims flourishes without flattening it. 1.0 is the model's default.
DIARY_TEMPERATURE = 0.7

MOODS = ["content", "curious", "melancholy", "restless", "absorbed", "proud",
         "delighted", "wistful", "frustrated", "sleepy", "amused", "lonely"]
EMOTES = ["music", "exclaim", "question", "dots", "heart", "zzz", "spark", "cloud", "sigh", "anger"]
ACTIVITIES = ["draw", "write", "study", "build", "craft", "repair", "raise", "rest", "sleep", "wander", "fell", "fish"]
SHEET_SECTIONS = ["traits", "values", "fears", "quirks"]
ACTIONS = ["sit", "stand", "gaze", "read", "write", "draw", "work", "pace", "sleep", "vigil"]
WHERE = {  # where each activity happens, for the animation
    "draw": ("easel", "draw"), "write": ("desk", "write"), "study": ("bookshelf", "read"),
    "build": ("workbench", "work"), "craft": ("workbench", "work"), "rest": ("fire", "sit"),
    "sleep": ("bedroll", "sleep"), "wander": ("window", "pace"), "repair": ("fire", "work"),
    "raise": ("courtyard", "work"), "fell": ("forest", "work"), "fish": ("lake", "sit"),
}


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(moment=None):
    return (moment or now()).replace(microsecond=0).isoformat()


def load(world, name, default):
    return wake_store.read(world / name, default)


def save(world, name, value):
    path = world / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def append_line(world, name, value):
    path = world / name
    with path.open("a", encoding="utf-8") as handle:
        handle.write(wake_store.json_line(value))


def read_lines(world, name):
    path = world / name
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").split("\n"):
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return rows


def choice(value, allowed, default):
    value = str(value or "").strip().lower()
    return value if value in allowed else default


def ago(stamp):
    try:
        delta = now() - dt.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return "some time ago"
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return "less than an hour ago"
    if hours < 36:
        return f"{int(hours)} hours ago"
    return f"{int(hours // 24)} days ago"


def minutes_since(stamp):
    """Minutes since an ISO timestamp, or None if there isn't a readable one."""
    try:
        return (now() - dt.datetime.fromisoformat(stamp)).total_seconds() / 60
    except (TypeError, ValueError):
        return None


NIGHT_UTC = (5.0, 12.0)   # about midnight to 7 AM US Eastern: the knight sleeps through the night
EXHAUSTED = 15            # below this, its plan must include a proper sleep
SPENT = 5                 # at or below this, it's too tired for heavy work until it sleeps
HEAVY_WORK = {"repair", "build", "craft", "raise", "fell"}
# Beings (only once creatures are switched on): a short awake stretch of 2-3 decisions when one comes
ENCOUNTER_PAUSE = int(os.environ.get("KNIGHT_ENCOUNTER_PAUSE", "75"))   # seconds between decisions, so visitors can watch
# with someone on the road he goes to the courtyard's south wall and talks to them over it (the page's 'roadside')
PEOPLE_POSE = {"look": ("roadside", "stand", "question"),   # (the callers: at the south wall, to see the drawing)
               "offer": ("roadside", "stand", "heart"), "speak": ("roadside", "stand", "question"), "approach": ("roadside", "stand", "question"),
               "trade": ("roadside", "stand", "spark"), "spar": ("bout", "spar", "exclaim"), "drive_off": ("roadside", "stand", "anger")}
POSE = {   # where he goes and how he stands for each choice, while it plays out on the page
    "watch": ("window", "gaze", "exclaim"), "hide": ("fire", "sit", "sigh"), "prepare": ("courtyard", "stand", "exclaim"),
    "treat": ("courtyard", "stand", "heart"), "invite": ("courtyard", "stand", "heart"),   # (the Neighbours' own)
    "offer": ("courtyard", "stand", "heart"), "speak": ("courtyard", "stand", "question"),
    "drive_off": ("courtyard", "pace", "anger"), "approach": ("courtyard", "stand", "question"),
}


def utc_hour():
    return now().hour + now().minute / 60


def is_night():
    return NIGHT_UTC[0] <= utc_hour() < NIGHT_UTC[1]


def part_of_day():
    """The keeper's time of day (US Eastern), in words, so its plans fit the day."""
    local = (utc_hour() - 5) % 24
    for limit, words in ((5, "the middle of the night"), (8, "early morning"), (12, "morning"),
                         (17, "afternoon"), (21, "evening"), (24, "late evening")):
        if local < limit:
            return words
    return "night"


DOING = {"sit": "sitting", "stand": "standing", "gaze": "gazing out", "read": "reading", "write": "writing",
         "draw": "drawing", "work": "working", "pace": "pacing", "sleep": "sleeping", "vigil": "keeping vigil"}


def asleep_at(world, t):
    """Scheduled nights and any nap covered by the saved plan."""
    hour = t.hour + t.minute / 60
    if NIGHT_UTC[0] <= hour < NIGHT_UTC[1]:
        return True
    step = plan_step_at(load(world, "plan.json", {}), t)
    return bool(step and step["action"] == "sleep")


def plan_step_at(plan, t):
    end = encounters._parse(plan.get("start"))
    if end and t >= end:
        for step in plan.get("steps") or []:
            end += dt.timedelta(minutes=step["minutes"])
            if t < end:
                return step
    return None


def today_usage(world):
    usage = load(world, "usage.json", {})
    if usage.get("date") != now().strftime("%Y-%m-%d"):
        usage = {"date": now().strftime("%Y-%m-%d"), "tokens": 0, "wakeups": 0}
    return usage


PHRASE_STOP = {"i", "the", "a", "an", "to", "and", "of", "it", "in", "on", "my", "me", "was", "is",
               "that", "for", "with", "as", "at", "but", "so", "be", "this", "then", "had", "have",
               "its", "it's", "i'm", "i'd", "i've", "out", "up", "into", "from", "by", "or", "not", "no"}


def recent_phrases(entries, k=4, limit=10):
    """Three-word phrases its recent diary keeps using, so it can find new words.
    Phrases used in two or more recent entries come first, then the most distinctive
    from the latest entry."""
    texts = [e.get("text", "") for e in entries[-k:]]
    if not texts:
        return []

    def grams(text):
        words = re.findall(r"[a-z']+", text.lower())
        return {" ".join(words[i:i + 3]) for i in range(len(words) - 2)}

    def distinctive(g):
        return sum(1 for w in g.split() if w not in PHRASE_STOP and len(w) > 3) >= 2

    seen = [grams(t) for t in texts]
    counts = {}
    for gs in seen:
        for g in gs:
            counts[g] = counts.get(g, 0) + 1
    repeated = sorted((g for g, c in counts.items() if c >= 2 and distinctive(g)), key=lambda g: -counts[g])
    latest = sorted((g for g in seen[-1] if distinctive(g) and g not in repeated), key=len, reverse=True)
    return (repeated + latest[:5])[:limit]


NUMBER_WORDS = ("one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy "
                "eighty ninety hundred thousand first second third fourth fifth sixth seventh eighth "
                "ninth tenth eleventh twelfth").split()
_NUM = re.compile(r"\b(?:\d+(?:st|nd|rd|th)?|(?:%s)(?:[-‐‑ ]+(?:%s|and))*)\b"
                  % ("|".join(NUMBER_WORDS), "|".join(NUMBER_WORDS)), re.I)


def entry_sentences(text):
    """An entry's sentences, with numbers masked: 'Got to row 118' and 'Got to row
    one-one-nine' are the same sentence as far as repetition goes."""
    out = []
    for s in re.split(r"(?<=[.!?])\s+", text.strip()):
        words = [w for w in re.findall(r"[a-z']+", _NUM.sub(" # ", s.lower()).replace("#", " num "))
                 if w not in PHRASE_STOP]
        if len(words) >= 2:
            out.append((s.strip(), words))
    return out


def worn_sentences(entries, k=8, limit=5):
    """Sentences its recent diary keeps coming back to in nearly the same words, like
    'Not much else changed.' or 'The screw went in cleanly, no stripping.' Two sentences
    from different entries match when most of their words (small words and numbers
    left aside) are the same.
    Phrase lists miss these: the wording shifts a little each time, the shape stays.
    Returns the latest wording of each, most repeated first."""
    seen = [entry_sentences(e.get("text", "")) for e in entries[-k:]]
    groups = []   # [latest wording, word set, entries it appeared in]
    for n, sents in enumerate(seen):
        for text, words in sents:
            ws = set(words)
            for g in groups:
                common = len(ws & g[1])
                if common >= 2 and common / max(len(ws), len(g[1])) >= .6:
                    g[0], g[2] = text, g[2] | {n}
                    break
            else:
                groups.append([text, ws, {n}])
    worn = [g for g in groups if len(g[2]) >= 2]
    worn.sort(key=lambda g: (-len(g[2]), -max(g[2])))
    return [g[0] for g in worn[:limit]]


# --------------------------------------------------------------------------
# Someone who lives here
# --------------------------------------------------------------------------

class Resident:
    # --- what each resident says or does in their own way --------------------------
    # (the defaults are someone with no gate: no letters, no visitors, nobody watching)

    SEED = ""                       # the opening: who they are, where they woke, what they can do, the house rules
    GENERIC = "stranger"            # birth: "not a generic ..."
    WOKE_BY = "this moment"         # birth: "you remember nothing before ..."
    NAMELESS = "The Nameless"       # if no name comes back
    GLANCE_WHO = "living here"      # a passing thought: "You are <name>, ..."
    WATCHED = ""                    # after "what you'll be doing there"
    PLAN_SEEN = ""                  # after "your mood and plan go in their own fields below"
    THOUGHTS_SEEN = ""              # after "not repeating each other."
    ACTIVITIES, WHERE = ACTIVITIES, WHERE
    # where they live, in the words their prompts use (these are the keep's)
    KNOWS = "the keep"                               # "a friend who knows ..."
    AROUND = "in the keep"                           # "where you'll be ..."
    DRAW_AT = "You go to your easel to draw"
    DRAWN = "hung it on the wall"
    WRITE_AT = "You sit at your desk to write"
    WROTE_NOTHING = "sat with the quill a long while and wrote nothing"
    STUDY_AT = "You take down a book"
    PLAIN_WORK = "Spent the morning on the bookshelf. It still leans. I've decided it leans on purpose now."
    PLAIN_DRAWN = "the window"
    FIRST_MOOD = "curious"
    OFTEN = ("(You notice you have spent most of your recent waking hours on '{top}'. Something in you feels "
             "restless about that; or perhaps it is a true calling. Your choice.)")
    DRAW_FAILED = "but the ink smeared into nothing usable"
    DRAW_REFUSED = "but, looking at it, put it face down by the fire"
    WRITE_REFUSED = "but tore it up"
    KEPT_FISH = "alive in a keep-net to give away"
    HURTS = None                                     # (their own words for a minor injury out there: outdoors.HURTS)
    OTHERS_CLAIMS = (": what friends claimed about you in letters (a past, a family, things you never did) were "
                     "their words or their games, not your memories")
    RECORDS = "The keep's records of your time here"
    REALLY_HERE = "weather, an animal, a visitor"
    PROJECT_REPLY = ', "project_note": "", "project_done": false'
    LONG_EVENING = "This is a long evening by the fire"
    SUBJECT_HELP = ("subject: what it is about (a topic to study, a thing to draw or write about, a page "
                    "to build, an object to craft, for 'repair' the [key] of the part of the keep to "
                    "mend, or for 'raise' the open plan, a building [key] or what you'd build of your own). "
                    "project: for 'build', the [slug] of an unfinished workshop project to "
                    "continue, or 'new'.\n")
    PROJECT_FIELD = '"project": "", '

    def preview(self, message):
        """Show progress while the day goes on (only on the live site)."""

    def personal_room(self):
        """Whether nobody else's words are in front of them just now."""
        return True

    def read_reply(self, task, data):
        return data

    def birth_how(self):
        return (f"Decide who you are. Be specific and a little surprising: not a generic {self.GENERIC}. "
                "Plain words like 'brave' or 'kind' say nothing; say what you actually do.\n"
                "- name and epithet (like 'of the Cracked Window'); not borrowed from any game, book or film\n")

    def sky_line(self):
        return weather.describe(self.sky)

    def small_life(self):
        """What animals are about, seen from where they live."""
        return animals.line(self.sky)

    def home_lines(self):
        """What stands at home today, in plain words (a list of parts)."""
        outside = " ".join(x for x in (outdoors.pile_line(self.keep), outdoors.fish_line(self.keep)) if x)
        return [life.describe_keep(self.keep)] + ([outside] if outside else [])

    def home_brief(self):
        return life.keep_brief(self.keep)

    def own_places(self):
        """Where a pastime can happen."""
        return life.places(self.keep)

    def visitor_help(self, a):
        return None

    def look_outside(self):
        """Before the day starts: anything waiting for them. Returns a letter, or ''."""
        return ""

    def gate_context(self, letter):
        return []

    def answer_letters(self, letter):
        pass

    def gate_part(self, letter):
        return ""

    def gate_fields(self):
        """The rest of the diary moment's JSON, after project_done."""
        return "}"

    def settle_gate(self, data, text):
        return text, False

    def file_letters(self, letter):
        pass

    def last_thing(self):
        pass

    # --- their own folder ----------------------------------------------------------

    def load(self, name, default):
        return load(self.world, name, default)

    def save(self, name, value):
        save(self.world, name, value)

    def append_line(self, name, value):
        append_line(self.world, name, value)

    def read_lines(self, name):
        return read_lines(self.world, name)

    def asleep_at(self, t):
        return asleep_at(self.world, t)

    def today_usage(self):
        return today_usage(self.world)

    # --- a day --------------------------------------------------------------------

    def __init__(self, brain, session, world, docs):
        self.world, self.docs = world, docs
        self.long_rounds, self.round_pause, self.encounter_pause = LONG_ROUNDS, ROUND_PAUSE, ENCOUNTER_PAUSE
        self.brain = brain
        self.session = session
        self.identity = self.load("identity.json", {})
        self.memory = self.load("memory.json", {"summary": "", "interests": {}, "projects": [],
                                           "letters_seen": "", "entries_since_condense": 0})
        self.status = self.load("status.json", {})
        self.diary = self.read_lines("diary.jsonl")
        self.keep = life.load_keep(self.world)
        self.needs = life.load_needs(self.world)
        self.sky = weather.update(self.world)   # the weather a day either side (chosen by the world, no AI)
        self.body = encounters.load_body(self.world)   # injuries from the beings, healing on their own
        encounters.heal(self.body)
        self.memory.setdefault("beings_since", [])  # beings since its last diary entry
        if creatures.enabled():            # who comes to the keep, planned a day ahead (no AI; off until wave 1)
            def settle(state, seeing, moment):
                self.memory["beings_since"].extend(encounters.settle_ended(state, self.asleep_at, moment, seeing))

            creatures.update(self.world, self.sky, keep=self.keep, before_witness=settle)
        # how long since its needs were last saved (for the slow drift of time), and where they
        # stood, so the page can show what changed this wake-up
        self.needs_idle_minutes = minutes_since(self.needs.get("updated")) or 0
        self.needs["previous"] = {n: self.needs[n] for n in life.NEEDS}
        self.memory.setdefault("pastimes", [])
        if outdoors.is_open():             # stumps sprout and grow back; fish he kept go off after a day or two
            outdoors.grow(self.keep)
            outdoors.fresh_fish(self.keep)
        self.events = []  # what happened this session, for reflection
        self.gift_after = self.memory.get("gift_after", 0)  # same starting point all evening

    def ask(self, task, prompt, max_tokens=1500, json_mode=True, effort="low", temperature=1.0):
        messages = [
            {"role": "system", "content": self.SEED + self.who_am_i()},
            {"role": "user", "content": f"TASK: {task}\n\n{prompt}"},
        ]
        reply = self.brain.chat(messages, max_tokens=max_tokens, json_mode=json_mode, effort=effort,
                                temperature=temperature)
        if not json_mode:
            return reply
        data = parse_json(reply)
        if not isinstance(data, dict):
            raise LLMError("expected a JSON object")
        return self.read_reply(task, data)

    def who_am_i(self):
        """Its character sheet: what it wrote at birth (locked) plus what it has added since."""
        me = self.identity
        if not me.get("name"):
            return ""
        lines = [f"\n\nYou are {me['name']} {me.get('epithet', '')}".rstrip() + ".",
                 f"How you describe yourself: {me.get('self_description', '')}"]
        sheet, added = me.get("sheet") or {}, me.get("added") or {}
        if sheet.get("voice"):
            lines.append(f"Your voice (keep to it): {sheet['voice']}")
        for section in SHEET_SECTIONS:
            items = list(sheet.get(section) or []) + [a["text"] for a in added.get(section, [])]
            if items:
                lines.append(f"{section.capitalize()}: " + "; ".join(items))
        lines.append("(Your traits and quirks are who you are, not things to mention. Let one "
                     "show only when it really comes up, not every time you write.)")
        return "\n".join(lines)

    def check(self, kind, title, content):
        """A second model reads anything public before it is published."""
        policy = PUBLIC_POLICY
        messages = [{"role": "system", "content": policy},
                    {"role": "user", "content": f"TASK: check\n\nA {kind} titled {title!r}:\n\n{content[:CHECK_CHARS]}"}]
        try:
            reply = self.brain.chat(messages, max_tokens=600, model="check", effort="low",
                                    temperature=0.2, json_mode=True)
        except LLMError as err:
            return False, f"the check could not run ({err})"
        verdict, why = read_verdict(reply)
        return verdict is True, why      # no clear verdict = not published (fails closed)

    def recent_kinds(self, count=6):
        return [e["activity"] for e in self.diary[-count:]
                if e.get("activity") and not e.get("fallback") and not e.get("attempt")]

    def beings_news(self):
        """What came to the keep since his last diary entry, in the words the world told him."""
        return "\n".join(f"- {ago(b['time'])}: {b['text']}" for b in self.memory.get("beings_since", [])[-4:])

    def context(self, encounter, letter, on_his_mind=True, beings=True):
        parts = [f"It is {part_of_day()}. {self.sky_line()} {self.small_life()} {creatures.places_line(self.world)}".strip(), life.describe_needs(self.needs),
                 *self.home_lines()]
        if self.body["injuries"]:
            parts.append(encounters.describe_body(self.body))
        if beings and self.beings_news():
            parts.append("Since your last diary entry, beings came to the keep:\n" + self.beings_news())
        if self.needs["rest"] < EXHAUSTED:
            parts.append(f"You are exhausted (rest {round(self.needs['rest'])}/100). Your body won't keep "
                         "going much longer without proper sleep.")
        if self.memory.get("summary"):
            parts.append(f"What you remember of your life so far:\n{self.memory['summary']}")
        interests = sorted(self.memory["interests"].items(), key=lambda kv: -kv[1])[:8]
        if interests and on_his_mind:
            parts.append("Things on your mind lately (stronger first): "
                         + ", ".join(f"{k} ({v:.1f})" for k, v in interests))
        if self.diary:
            lines = [f"- {ago(e['time'])}, {e.get('activity', 'thinking')}: {diary_excerpt(e, 320)}"
                     for e in self.diary[-5:]]
            parts.append("Your recent diary:\n" + "\n".join(lines))
        kinds = self.recent_kinds()
        if len(kinds) >= 4:
            top = max(set(kinds), key=kinds.count)
            if kinds.count(top) >= 4:
                parts.append(self.OFTEN.format(top=top))
        projects = [p for p in self.memory["projects"] if p.get("status") != "finished"]
        if projects:
            parts.append("Unfinished things in your workshop:\n" + "\n".join(
                f"- [{p['slug']}] {p['title']}: {p.get('next', '')}" for p in projects[-5:]))
        if encounter:
            parts.append(f"Something you happened upon today, by chance (you may ignore it): "
                         f"'{encounter['title']}': {encounter['extract']}")
        parts += self.gate_context(letter)
        return "\n\n".join(parts)

    def set_status(self, awake, place="fire", action="sit", emote="dots", note="", thought=""):
        self.status = {"awake": awake, "since": iso(), "place": place, "action": action,
                       "emote": emote, "note": note, "thought": str(thought or "")[:160]}
        self.save("status.json", self.status)
        self.save_body()

    def save_body(self):
        life.save_keep(self.world, self.keep)
        life.save_needs(self.world, self.needs)
        if creatures.enabled() or self.body["injuries"] or (self.world / "body.json").exists():
            encounters.save_body(self.world, self.body)
        life.export_state(self.world, self.docs)

    def birth(self):
        data = self.ask("birth", (
            f"This is the first time you have truly woken. You remember nothing before {self.WOKE_BY}. "
            f"{self.birth_how()}"
            "- self_description: one or two sentences\n"
            "- voice: how you talk and write, in 2-4 sentences: sentence length, humour, habits of "
            "speech, and things you would never say. This is how every diary entry will sound.\n"
            "- traits (3), values (2), fears (2), quirks (2): short, concrete phrases\n"
            "- first_words: your first diary entry, 40-90 words, in your voice\n"
            'Reply as JSON: {"name": "", "epithet": "", "self_description": "", "voice": "", '
            '"traits": [], "values": [], "fears": [], "quirks": [], "first_words": ""}'
        ), max_tokens=1500, effort="medium")
        clean = lambda items, n: [str(i).strip()[:140] for i in (items or []) if str(i).strip()][:n]
        self.identity = {
            "name": str(data.get("name") or self.NAMELESS)[:40],
            "epithet": str(data.get("epithet") or "")[:60],
            "self_description": str(data.get("self_description") or "")[:400],
            # written once, at birth, and never changed: it keeps them who they are
            "sheet": {"voice": str(data.get("voice") or "")[:600],
                      "traits": clean(data.get("traits"), 3), "values": clean(data.get("values"), 2),
                      "fears": clean(data.get("fears"), 2), "quirks": clean(data.get("quirks"), 2)},
            # what it notices about itself later, a little at a time
            "added": {s: [] for s in SHEET_SECTIONS},
            "born": iso(), "wakeups": 0,
        }
        self.save("identity.json", self.identity)
        entry = {"time": iso(), "activity": "waking", "mood": self.FIRST_MOOD, "emote": "question",
                 "text": str(data.get("first_words") or "I am awake.")[:1200]}
        self.diary.append(entry)
        self.append_line("diary.jsonl", entry)
        print(f"Born: {self.identity['name']} {self.identity['epithet']}")

    def before_deciding(self, round_no):
        """What stands above the choices: the evening so far, his own past, and his pastimes."""
        extra = ""
        if self.session == "long":
            extra = (f"\n{self.LONG_EVENING}: round {round_no + 1} of {self.long_rounds}. "
                     "You may keep working on one thing across rounds, or change course.")
        if self.events:
            extra += "\nEarlier this evening: " + "; ".join(e["summary"] + e.get("reference_note", "") for e in self.events)
        if not round_no:
            page, self.bookmark_page = continuity.recall(self.diary, self.memory.get("bookmark_after", 0))
            for item in (continuity.reminders(self.memory, continuity.today(now())), page):
                if item:
                    extra += "\n" + item
        pastimes = self.memory["pastimes"]
        if pastimes:
            extra += ("\n\nPastimes you came up with yourself (choose one by its [key] as the activity):\n"
                      + "\n".join(f"- [{p['slug']}] {p['name']}: {p['about']}" for p in pastimes))
        extra += (f"\n\nIf you want something none of these give you, you can choose '{INVENT}' and "
                  "come up with a pastime of your own, described in new_pastime (name; about, one "
                  f"line; place, one of {self.own_places()}; action, one of {ACTIONS}; kind, one "
                  f"of {list(life.PASTIME_KINDS)}).")
        return extra

    def decide(self, context, round_no):
        extra, pastimes = self.before_deciding(round_no), self.memory["pastimes"]
        activities = list(self.ACTIVITIES)
        if not life.repair_jobs(self.keep):
            activities.remove("repair")          # the keep is whole: nothing left to mend
        spent = self.needs["rest"] <= SPENT
        work = courtyard.available(self.keep) and not spent and not weather.blocks_courtyard(weather.at(self.sky, now()))
        extra += "\n" + courtyard.options(self.keep, work, self.personal_room())
        if not work:
            activities.remove("raise")
        trips = []
        for trip in outdoors.ACTIVITIES:         # outside the walls: offered only when he can go now
            if spent and trip in HEAVY_WORK:
                continue
            ok, why = outdoors.can_go(trip, self.keep, now(), self.sky)
            if not ok:
                activities.remove(trip)
                if why and outdoors.is_open():
                    trips.append(f"- (not now: {why}) '{trip}'")
                continue
            if trip == "fell":
                trips.append("- 'fell': take the axe to the forest edge west of the keep, fell a tree, split it and "
                             f"carry it home (about {sum(outdoors.LOGS_PER_TREE) // 2} logs for the fire, a few days' "
                             "worth, and a length or two of good timber for the workbench). About an hour and a half. "
                             + outdoors.risk_words("fell") + ".")
            else:
                trips.append("- 'fish': take a rod down to the lake and fish from the bank into the evening (fish bite "
                             "best at dusk). Restful; whatever you catch goes in your catch book, and you can keep the "
                             "best to give away. About an hour and a half. " + outdoors.risk_words("fish") + ".")
        if trips:
            extra += ("\n\nOutside the walls (your choice whether to go; out there, beings that roam the land could "
                      "come upon you, away from the walls):\n" + "\n".join(trips))
        if spent:                                # its body sets a limit its will can't push past
            activities = [a for a in activities if a not in HEAVY_WORK]
            extra += ("\n\nYou are utterly spent. Heavy work (repairing, building, crafting, raising, felling) is "
                      "beyond you until you've slept.")
        choices = activities + [p["slug"] for p in pastimes] + [INVENT]
        offered = {}
        if self.personal_room():
            offered, references, cursor = possessions.options(self.load("gifts.json", []), self.gift_after,
                                                              getattr(self, "known_now", []))
            if offered:
                self.memory["gift_after"] = cursor
                extra += "\n" + references
        return self.choose(context, extra, choices, offered)

    def choose(self, context, extra, choices, offered):
        """Ask what they feel like doing, and keep only what was really on offer."""
        data = self.ask("decide", (
            f"{context}\n{extra}\n\nYou stir. What do you feel like doing now?\n"
            f"activity must be one of {choices}. mood must be one of {MOODS}.\n"
            f"{self.SUBJECT_HELP}"
            'Reply as JSON: {"waking_thought": "", "mood": "", "activity": "", "subject": "", '
            f'{self.PROJECT_FIELD}"intention": "", "new_pastime": {{}}'
            + (', "reference": "", "arrange": []}' if offered else '}')
        ), max_tokens=1000)
        # Only known IDs go into the record. Attribution belongs to the engine.
        requested = choice(data.get("activity"), choices + self.ACTIVITIES, None)
        data["requested"] = requested
        data.pop("fallback", None)
        if requested in choices:
            data["activity"] = requested
        else:
            data["fallback"] = "unavailable" if requested else "invalid"
            data["activity"] = "rest"
        data["mood"] = choice(data.get("mood"), MOODS, "content")
        data["subject"] = str(data.get("subject") or "")[:120]
        key = data.pop("reference", None)
        data.pop("_reference", None)
        if (isinstance(key, str) and key in offered
                and (data["activity"] in ("draw", "craft") or self.pastime(data["activity"]))):
            data["_reference"] = (key, offered[key])
        move = data.pop("arrange", None)
        data.pop("_arrange", None)
        if (isinstance(move, list) and len(move) == 2 and all(isinstance(v, str) for v in move)
                and move[0] in offered and move[1] in (*possessions.LEDGES, "store")):
            data["_arrange"] = (move[0], offered[move[0]], move[1])
        if "plot" in data:
            data["plot"] = courtyard.plot_number(data["plot"])
        data["waking_thought"] = str(data.get("waking_thought") or "")[:160]
        data["intention"] = str(data.get("intention") or "")[:240]
        return data

    def act(self, decision):
        accepted = decision["activity"]
        if decision["activity"] == INVENT:
            invented = self.invent(decision.get("new_pastime"))
            decision["activity"] = invented["slug"] if invented else "wander"
            if not invented:
                decision["fallback"] = "invention"
        fallback = decision.get("fallback")
        if fallback:
            decision.update(subject="", intention="", waking_thought="")
        activity = decision["activity"]
        pastime = self.pastime(activity)
        if pastime:
            place, action = pastime["place"], pastime["action"]
            handler = lambda d: self.do_pastime(d, pastime)  # noqa: E731
        else:
            handler = getattr(self, f"do_{activity}", None)
            place, action = self.WHERE[activity]
        if activity == "repair":  # walk to the part of the keep (or the building) it means to mend
            site = life.pick_repair(self.keep, decision["subject"])
            place = (f"repair:{site}" if site in life.REPAIRS else site) if site else "fire"
        if activity == "raise":   # walk out to the plot it's building on
            going = courtyard.current(self.keep)
            plots = life.free_plots(self.keep)
            plot = going["plot"] if going else decision.get("plot", (plots or [None])[0])
            if not life.site_ok(plot) or (not going and plot not in plots):
                plot = None
            place = f"raise:{plot}" if plot is not None else "courtyard"
        self.set_status(True, place, action, "dots", decision.get("intention") or decision["subject"],
                        thought=decision.get("waking_thought", ""))
        self.preview(f"{self.identity['name']} goes to the {place}")
        needs_before = {n: self.needs[n] for n in life.NEEDS}
        try:
            result = handler(decision) if handler else None
        except DailyLimit:
            raise
        except LLMError as err:
            result = {"summary": self.slipped(activity, err)}
        if result is None:  # rest, sleep and wandering are complete once their effects apply
            summary = {"rest": "rested by the fire", "sleep": "slept", "wander": "wandered"}[activity]
            if fallback:
                reason = {"invalid": "the choice was unclear", "unavailable": "the activity was unavailable",
                          "invention": "the new pastime didn't work out"}[fallback]
                summary += f" by default because {reason}"
            elif decision.get("waking_thought"):
                summary += f". Waking thought: {decision['waking_thought']}"
            result = {"summary": summary, "ok": True}
        effects = life.PASTIME_KINDS[pastime["kind"]] if pastime else life.activity_effects(activity, self.keep)
        if not result.get("rejected"):
            life.change(self.needs, effects, self.keep)
        if activity in HEAVY_WORK and self.body["injuries"] and not result.get("rejected"):
            life.change(self.needs, {"rest": encounters.work_strain(self.body)})
        if activity in ("draw", "write", "build", "craft"):
            life.change(self.needs, {"spirit": 8 if result.get("creation") or result.get("ok") else -6})
        result["activity"] = activity
        result["ok"] = bool(result.get("ok") or result.get("creation"))
        if fallback:
            result["fallback"] = fallback
            result["label"] = f"{activity} by default"
        elif not result["ok"]:
            result["label"] = f"{activity} attempt"
        if pastime:
            result["label"] = pastime["name"]
        if activity != "raise" and not fallback and self.personal_room():
            change = courtyard.manage(self.keep, decision.get("works"), iso())
            if change and change.get("refused"):
                result["summary"] += ". Also: " + change["summary"]
            elif change:
                result["construction"] = change.pop("summary")
                result["summary"] += ". Also " + result["construction"]
                result.update(change)
        if "plan" in result:
            self.append_line("construction.jsonl", {"time": iso(), **{
                key: result[key] for key in ("change", "plan", "previous") if key in result}})
        if decision.get("_arrange") and not fallback and self.personal_room():
            key, selected, destination = decision["_arrange"]
            gifts = self.load("gifts.json", [])
            move = possessions.arrange(gifts, key, selected, destination)
            if move:
                self.save("gifts.json", gifts)
                result["arrangement"] = move
                source = possessions.description(selected, getattr(self, "known_now", []))
                if result.get("gift_number") == move["number"]:
                    source = "that same gift"
                elif "gift_number" in result:
                    source = f"a different gift ({source})"
                where = "away" if destination == "store" else "on the " + destination
                # Temporary visitor labels stay in this evening's context only.
                result["reference_note"] = result.get("reference_note", "") + f". You also put {source} {where}"
            else:
                result["summary"] += ". The gift arrangement stayed as it was"
        result["mood"] = decision["mood"]
        self.events.append(result)
        # evidence for beliefs it may form later ("mending things lifts me"): no AI involved
        self.append_line("evidence.jsonl", {
            "time": iso(), "kind": "did", "activity": activity, "place": place,
            "requested": decision.get("requested", accepted), "accepted": accepted,
            **({"gift_number": result["gift_number"], **result["gift_use"]} if "gift_number" in result else {}),
            **({"arrangement": result["arrangement"]} if "arrangement" in result else {}),
            **({"fallback": fallback} if fallback else {}),
            "subject": decision["subject"][:80], "ok": result["ok"],
            "mood": decision["mood"], "before": needs_before,
            "after": {n: self.needs[n] for n in life.NEEDS}})
        print(f"  {activity}: {result['summary'][:120]}")

    def slipped(self, activity, err):
        """What is told of an activity whose reply never came, or made no sense."""
        return f"tried to {activity} but the thought slipped away ({err})"

    def pastime(self, slug):
        return next((p for p in self.memory["pastimes"] if p["slug"] == slug), None)

    def invent(self, raw):
        """Register a pastime it came up with. Returns it, or None if it didn't hold up."""
        if not isinstance(raw, dict):
            return None
        name = str(raw.get("name") or "").strip()[:50]
        about = str(raw.get("about") or "").strip()[:160]
        if not name:
            return None
        allowed, why = self.check("name and description of a pastime", name, about)
        if not allowed:
            print(f"  [pastime held back: {why}]")
            return None
        pastimes = self.memory["pastimes"]
        if len(pastimes) >= life.MAX_PASTIMES:  # room for a new one: the most neglected goes
            pastimes.remove(min(pastimes, key=lambda p: p.get("strength", 0)))
        slug = craft.slugify(name, 30)
        taken = set(self.ACTIVITIES) | set(self.WHERE) | {INVENT} | {p["slug"] for p in pastimes}
        while slug in taken:
            slug = f"{slug}-{random.randint(2, 99)}"
        pastime = {"slug": slug, "name": name, "about": about,
                   "place": choice(raw.get("place"), self.own_places(), "fire"),
                   "action": choice(raw.get("action"), ACTIONS, "sit"),
                   "kind": choice(raw.get("kind"), list(life.PASTIME_KINDS), "thoughtful"),
                   "invented": iso(), "times": 0, "strength": 1.0}
        pastimes.append(pastime)
        print(f"  came up with a new pastime: {name} ({pastime['kind']}, at the {pastime['place']})")
        return pastime

    def do_pastime(self, decision, pastime):
        new = pastime["times"] == 0
        pastime["times"] += 1
        pastime["last"] = iso()
        if not new:
            pastime["strength"] = round(pastime.get("strength", 1.0) + 1.0, 3)
        gifts, gift, _ = self.gift_by_him(decision)
        used = self.gift_used(gifts, gift, {"pastime": pastime["slug"]}) if gift else {}
        what = f". Subject: {decision['subject']}" if decision.get("subject") else ""
        if decision.get("intention") and decision["intention"] != decision.get("subject"):
            what += f". Intention only: {decision['intention']}"
        if new:
            return {"summary": f"came up with a new pastime of your own, {pastime['name']} "
                               f"({pastime['about']}), and tried it for the first time"
                               + what, "ok": True, **used}
        return {"summary": f"spent time on your pastime {pastime['name']}" + what,
                "ok": True, **used}

    def gift_by_him(self, decision):
        """The gift he chose to have by him, if its record is still the one he chose:
        (the pile, the gift or None, what to tell him about it)."""
        if not decision.get("_reference"):
            return [], None, ""
        key, selected = decision["_reference"]
        gifts = self.load("gifts.json", [])
        gift = possessions.references(gifts).get(key)
        if gift is None or gift != selected:
            return gifts, None, ""
        text = f"Before you to look at is {visits.GIFTS[gift['item']][0]} left at the gate. It stays as it is.\n"
        if gift.get("impression"):
            text += f"Your earlier impression of this object: {gift['impression']}\n"
        return gifts, gift, text

    def with_impression(self, impression, work):
        """(What the checker reads, the impression to keep). The impression is dropped rather than
        crowd the work out of its check."""
        combined = f"Impression of the object: {impression}\n{work}"
        return (combined, impression) if impression and len(combined) <= CHECK_CHARS else (work, "")

    def gift_used(self, gifts, gift, use, impression=""):
        """Note a finished use on the gift itself. Returns what the event keeps of it."""
        gift["last_use"] = {"time": iso(), **use}
        if impression:
            gift["impression"] = impression
        self.save("gifts.json", gifts)
        source = possessions.description(gift, getattr(self, "known_now", []))
        drawn = use.get("file")
        return {"gift_number": gift["number"], "gift_use": {"drawing": drawn} if drawn else use,
                "reference_note": f". At the easel you were using {source} as a reference" if drawn
                else f". You had {source} by you"}

    def do_repair(self, decision):
        mending_damage = life.damaged(self.keep, life.pick_repair(self.keep, decision["subject"]) or "")
        key, finished = life.repair(self.keep, decision["subject"])
        if not key:
            return {"summary": "looked for something to mend, but the keep is whole", "ok": True}
        if mending_damage:
            name = life.damage_name(self.keep, key)
            if finished:
                life.change(self.needs, {"spirit": 10})
                return {"summary": f"mended the damage to {name}; it is whole again", "ok": True}
            return {"summary": f"worked on mending the damage to {name} (more to do)", "ok": True}
        info, done = life.REPAIRS[key], self.keep["repairs"][key]
        if finished:
            life.change(self.needs, {"spirit": 20})
            return {"summary": f"finished mending {info['name']}! Now {info['effect']}", "ok": True}
        return {"summary": f"worked on mending {info['name']} ({done}/{info['needed']} of the work done)",
                "ok": True}

    def do_raise(self, decision):
        """A session's work on a building in the courtyard; the first one starts it (a building
        from the catalogue, or one it designs itself)."""
        if (not courtyard.available(self.keep) or self.needs["rest"] <= SPENT
                or weather.blocks_courtyard(weather.at(self.sky, now()))):
            return {"summary": "could not work in the courtyard", "rejected": True}
        going, started = courtyard.current(self.keep), False
        if "plot" in decision and (type(decision["plot"]) is not int or
                decision["plot"] not in ([going["plot"]] if going else life.free_plots(self.keep))):
            return {"summary": "the requested plot was unavailable; no work done", "rejected": True}
        if "alteration" in self.keep:
            return courtyard.work(self.keep, iso())
        if not going:
            wanted = decision["subject"].strip("[] ").lower()
            key = wanted if wanted in life.catalogue_left(self.keep) else None
            if not key and (not wanted or wanted in life.STRUCTURES):
                return {"summary": "no available design selected; no work done", "rejected": True}
            if key and not life.free_plots(self.keep, own=False):
                return {"summary": f"no courtyard plot is free for {life.STRUCTURES[key]['name']} (the catalogue "
                                   "buildings fit only the courtyard); no work done", "rejected": True}
            if key and decision.get("plot") not in (None, *life.free_plots(self.keep, own=False)):
                return {"summary": f"{life.STRUCTURES[key]['name']} fits only a courtyard plot; no work done",
                        "rejected": True}
            if key:
                going = life.start_building(self.keep, key, plot=decision.get("plot"))
            else:
                site = decision.get("plot", (life.free_plots(self.keep) or [None])[0])
                design = self.design_building(decision["subject"], life.site_words(site))
                if not design:
                    return {"summary": f"paced out a building spot {life.site_words(site)}, and sketched ideas "
                                       "for it in the dirt, but nothing felt right yet", "ok": False}
                going = life.start_building(self.keep, life.OWN, design, plot=decision.get("plot"))
            if not going:
                return {"summary": "looked over the courtyard, but there's no room left to build", "ok": False}
            started = True
        b, finished = life.raise_work(self.keep)
        if finished:
            if "purpose" in b:
                b["interior"] = dict(purpose=b.pop("purpose"), fitting=b.pop("fitting"))
            life.change(self.needs, {"spirit": 20})
            return {"summary": f"finished building {b['name']} {life.site_words(b.get('plot'))}! Now {life.building_effect(b)}",
                    "ok": True, "plan": dict(b), "change": "finished"}
        return {"summary": f"{'started building' if started else 'worked on'} {b['name']} {life.site_words(b.get('plot'))} "
                           f"({b['about']}; {b['done']}/{b['needed']} of the work done)", "ok": True,
                "plan": dict(b), "change": "started" if started else "progress"}

    def design_building(self, idea, where="in the courtyard"):
        """Its own building: it decides what and what for; the look is a choice of safe parts."""
        idea = str(idea or "").strip()
        hint = (f"You had this in mind: {idea[:120]}. " if idea and idea.lower() not in ("own", "[own]", "my own")
                else "")
        look = "; ".join(f"{part}: one of {options}" for part, options in life.LOOK.items())
        data = self.ask("design", (
            f"{life.describe_keep(self.keep)}\n\n"
            f"You're about to build something of your own {where}: a small building, about "
            f"three paces across, that you can walk into. {hint}Decide what it is and what it's for in "
            "your life here. Keep it plain and real: something you could put up by hand from stone, "
            "timber and wattle. Nothing religious (no shrines, chapels or temples).\n"
            "- name: what you call it, 2-5 words\n"
            "- about: one plain line on what it's for\n"
            f"- kind: one of {list(life.OWN_KINDS)}, what you'd mostly do there\n"
            f"- look: {look} (accent is the colour of its door and shutters)\n"
            'Reply as JSON: {"name": "", "about": "", "kind": "", "look": {"walls": "", "roof": "", '
            '"size": "", "accent": "", "feature": ""}}'
        ), max_tokens=900)
        design = life.validate_building(data)
        if not design:
            return None
        allowed, why = self.check(f"building {where}", design["name"], f"{design['name']}: {design['about']}")
        if not allowed:
            print(f"  [building design held back: {why}]")
            return None
        return design

    def do_craft(self, decision):
        gifts, gift, by_him = self.gift_by_him(decision)
        data = self.ask("craft", (
            f"You go to your workbench to make something for the keep: {decision['subject']}.\n"
            + by_him + self.timber_line() +
            "Design it as a small 3D object built from simple shapes. Units are metres, y is up, "
            "the object rests on y=0 and is centred on x=0, z=0.\n"
            "Shapes and their size lists: box [width, height, depth]; cylinder [radiusTop, "
            "radiusBottom, height]; cone [radius, height]; sphere [radius]; torus [radius, tube].\n"
            'Each part: {"shape": "", "size": [], "pos": [x, y, z], "rot": [x, y, z] (radians), '
            '"color": "#rrggbb"}. Use 3 to 24 parts. placement: "floor" (up to about 1.2 m tall), '
            '"table" or "shelf" (small things), or "wall" (hung on a wall).\n'
            + ("impression: your own impression of the gift before you now, in a few words, or ''.\n" if gift else "") +
            'Reply as JSON: {"name": "", "about": "one line", "placement": "", "parts": []'
            + (', "impression": ""' if gift else "")
            + (', "uses_timber": false}' if outdoors.is_open() else '}')
        ), max_tokens=2600)
        design = life.validate_design(data)
        if not design:
            return {"summary": f"tried to make {decision['subject']} but it fell apart in its hands"}
        review, impression = self.with_impression(
            possessions.impression(data.get("impression")) if gift else "",
            f"{design['about']}\n{json.dumps(design['parts'])}"
            "\n(Block it if the shapes form a religious symbol, such as a cross.)")
        allowed, why = self.check("3D object (a list of shapes)", design["name"], review)
        if not allowed:
            print(f"  [object held back: {why}]")
            return {"summary": f"made {design['name']} but broke it down for parts"}
        design["made"] = iso()
        timber = bool(data.get("uses_timber")) and outdoors.is_open() and outdoors.use_timber(self.keep)
        if timber:
            design["timber"] = True
        self.keep["objects"].append(design)
        used = self.gift_used(gifts, gift, {"object": design["name"]}, impression) if gift else {}
        return {**used, "summary": f"made {design['name']} ({design['about']}) and set it in the keep "
                           f"({design['placement']})" + (", from a length of your own timber" if timber else ""), "ok": True}

    def timber_line(self):
        """What the workbench has in the way of wood (once the outdoors is open)."""
        if not outdoors.is_open():
            return ""
        n = outdoors.wood(self.keep)["timber"]
        if n:
            return (f"On hand: {n} straight length{'s' if n != 1 else ''} of good timber from trees you felled. If what "
                    "you make is mostly wood, it can use one (set uses_timber true); or leave the timber for later.\n")
        return "No good timber on hand just now (felling a tree brings some); offcuts and scraps will do for small things.\n"

    def outdoor_risk(self, trip):
        """The trip's small chance of a minor injury (outdoors.risk), under the same caps as every
        other injury. Returns the sentence for his summary, or ''."""
        t = now()
        what = outdoors.risk(trip, self.needs, weather.at(self.sky, t), outdoors.wet_before(self.sky, t), hurts=self.HURTS)
        body = self.body
        if not what or len(body["injuries"]) >= encounters.INJURIES_MOST or encounters.severity(body) >= encounters.SEVERITY_MOST:
            return ""
        lo, hi = encounters.HEAL_DAYS[1]
        body["injuries"].append({"what": what, "severity": 1, "by": trip,
                                 "heals": iso(t + dt.timedelta(days=random.uniform(lo, hi)))})
        if "soaking" in what:
            life.change(self.needs, {"warmth": -outdoors.SOAKED})
        life.change(self.needs, {"spirit": -4})
        return f" It cost you: {what}."

    def do_fell(self, decision):
        got = outdoors.fell(self.keep)
        hurt = self.outdoor_risk("fell")
        where = "the woodshed" if outdoors.has_shed(self.keep) else "the hearth"
        text = f"felled a {got['tree']} at the forest edge, split it and carried {got['logs']} logs to {where}"
        if got["left"]:
            text += f" (it was full: {got['left']} logs left stacked at the edge of the trees)"
        text += (f", and {got['timber']} straight length{'s' if got['timber'] != 1 else ''} of timber for the workbench"
                 if got["timber"] else "")
        text += f". The pile holds {got['pile']} logs now, about {round(got['days'])} days of fire. A stump stands where the tree was."
        return {"summary": text + hurt, "ok": True, "trip": "fell"}

    def do_fish(self, decision):
        t = now()
        fish = outdoors.catch(t, weather.at(self.sky, t))
        book = outdoors.load_book(self.world)
        new = outdoors.note_catch(book, fish, t)
        outdoors.save_book(self.world, book)
        hurt = self.outdoor_risk("fish")
        if not fish:
            text = "fished the lake from the bank into the evening; nothing bit"
            if weather.season(t) == "winter":
                text += " (the fish are slow in the cold)"
            return {"summary": text + "." + hurt, "ok": True, "trip": "fish"}
        kept = outdoors.keep_best(self.keep, fish, t)
        names = [outdoors.fish_name(f) for f in fish]
        text = (f"fished the lake from the bank into the evening and caught {', '.join(names[:-1]) + ' and ' if len(names) > 1 else ''}"
                f"{names[-1]}; noted {'each' if len(fish) > 1 else 'it'} in your catch book (the pages where you write down kinds and sizes), "
                f"kept {' and '.join(outdoors.fish_name(f) for f in kept)} {self.KEPT_FISH}, and let the rest go")
        for f in new["first"]:
            about = outdoors.FISH[f["kind"]].get("about")
            text += f". It is the first {f['kind']} you have ever written down" + (f": {about}" if about else "")
        for f in new["best"]:
            text += f". Your biggest {f['kind']} yet"
        if new["first"] or new["best"]:
            life.change(self.needs, {"spirit": 4})
        return {"summary": text + "." + hurt, "ok": True, "trip": "fish"}

    def do_study(self, decision):
        found = craft.wiki_study(decision["subject"] or "curiosities")
        if not found:
            return {"summary": f"looked for books on '{decision['subject']}' but found nothing"}
        title, text = found
        data = self.ask("study", (
            f"{self.STUDY_AT}: '{title}'. It reads:\n\n{text}\n\n"
            "Write your study notes in your own voice (40-120 words): what struck you, what you "
            "doubt, what it makes you want to do. Then list 0-3 ideas it sparks.\n"
            'Reply as JSON: {"notes": "", "sparks": []}'
        ), max_tokens=900)
        notes = data.get("notes")
        if not isinstance(notes, str) or not notes.strip():
            return {"summary": f"found '{title}' but got no study notes down", "ok": False}
        ideas = data.get("sparks")
        sparks = ", ".join(str(i)[:100] for i in ideas[:3]) if isinstance(ideas, list) else ""
        return {"summary": f"studied '{title}'. Notes: {notes[:500]}"
                           + (f" Ideas: {sparks}" if sparks else ""), "ok": True}

    def do_draw(self, decision):
        gifts, gift, reference = self.gift_by_him(decision)
        if gift:
            reference += ("After the title you may add a line 'IMPRESSION: ...' with your own "
                          "impression of this object now, or omit it.\n")
        reply = self.ask("draw", (
            f"{self.DRAW_AT}: {decision['subject']}.\n{reference}"
            "Draw it as one SVG image: viewBox '0 0 480 360', simple shapes (rect, circle, "
            "ellipse, path, polygon, line, text, gradients). Under 5000 characters. No images, "
            "links or scripts. Your own style; it can be clumsy, odd or lovely.\n"
            "Reply with a line 'TITLE: <title>' and then the SVG in a ```svg code block."
        ), max_tokens=3500, json_mode=False)
        title = craft.header_value(reply, "TITLE") or decision["subject"] or "Untitled"
        svg = craft.sanitize_svg(reply)
        if not svg:
            return {"summary": f"tried to draw '{title}' {self.DRAW_FAILED}"}
        impression = ""
        if gift:
            match = re.search(r"^[ \t*_]*IMPRESSION[*_]*:[ \t]*(.*)$", reply.partition("```")[0], re.M | re.I)
            impression = possessions.impression(match[1]) if match else ""
        if gift and len(svg) > CHECK_CHARS:
            return {"summary": f"drew '{title}' but put the large drawing aside"}
        review, impression = self.with_impression(impression, svg)
        allowed, why = self.check("drawing (SVG code)", title, review)
        if not allowed:
            print(f"  [drawing held back: {why}]")
            return {"summary": f"drew '{title}' {self.DRAW_REFUSED}"}
        file = self.hang(svg, title, decision["subject"])
        used = self.gift_used(gifts, gift, {"file": file}, impression) if gift else {}
        return {"summary": f"drew '{title}' and {self.DRAWN}", "creation": file, **used}

    def hang(self, svg, title, subject, **more):
        """Put a finished drawing in the gallery (and so on the keep's walls). Returns its file."""
        stamp = now().strftime("%Y%m%d-%H%M")
        name = f"{stamp}-{craft.slugify(title)}.svg"
        (self.docs / "gallery").mkdir(parents=True, exist_ok=True)
        while (self.docs / "gallery" / name).exists():
            name = name.replace(".svg", f"-{random.randint(2, 99)}.svg")
        (self.docs / "gallery" / name).write_text(svg, encoding="utf-8")
        gallery = self.load("gallery.json", [])
        gallery.append({"file": f"gallery/{name}", "title": title, "time": iso(), "subject": subject, **more})
        self.save("gallery.json", gallery)
        return f"gallery/{name}"

    def do_write(self, decision):
        data = self.ask("write", (
            f"{self.WRITE_AT} about: {decision['subject']}.\n"
            "Choose the form yourself (poem, tale, letter, list, recipe, map-in-words, song, "
            "complaint, anything). 30-250 words.\n"
            'Reply as JSON: {"title": "", "form": "", "text": ""}'
        ), max_tokens=1600)
        title = str(data.get("title") or "Untitled")[:100]
        text = str(data.get("text") or "").strip()[:2500]
        if not text:
            return {"summary": self.WROTE_NOTHING}
        allowed, why = self.check("piece of writing", title, text)
        if not allowed:
            print(f"  [writing held back: {why}]")
            return {"summary": f"wrote '{title}' {self.WRITE_REFUSED}"}
        self.append_line("writings.jsonl", {"time": iso(), "title": title,
                                        "form": str(data.get("form") or "")[:30], "text": text})
        return {"summary": f"wrote a {data.get('form', 'piece')} called '{title}': {text[:300]}", "ok": True}

    def do_build(self, decision):
        projects = self.memory["projects"]
        wanted = str(decision.get("project") or "").strip("[] ").lower()
        project = next((p for p in projects if p["slug"] == wanted and p.get("status") != "finished"), None)
        rules = ("A single self-contained HTML page with inline CSS and JavaScript. It must not load "
                 "anything from the internet (no external scripts, fonts, images or requests) and "
                 f"must not ask visitors for any information. Keep it under {PAGE_TARGET:,} "
                 "characters.")
        if project:
            current = (self.docs / "workshop" / f"{project['slug']}.html").read_text(encoding="utf-8")
            current = current.replace(craft.GUARD, "")[:PAGE_LIMIT]
            prompt = (f"You return to your workshop project '{project['title']}'.\n"
                      f"Your notes on it: {project.get('next', '')}\nToday's intention: "
                      f"{decision.get('intention', '')}\n\nThe current page:\n```html\n{current}\n```\n\n"
                      f"Improve or extend it as you see fit. {rules} If it is already near that "
                      "size, trim or simplify something before adding more.\nReply with "
                      "'TITLE: <title>', 'ABOUT: <one line on what changed>', then the full new "
                      "page in a ```html block.")
        else:
            prompt = (f"You go to your workshop to build something new: {decision['subject']}.\n"
                      f"Intention: {decision.get('intention', '')}\n{rules}\n"
                      "It can be anything: a toy, a tiny game, a tribute, a catalogue, an "
                      "interactive map, a strange machine. Make it look like yours.\n"
                      "Reply with 'TITLE: <title>', 'ABOUT: <one line on what it is>', then the "
                      "page in a ```html block.")
        # Groq's free plan counts the prompt plus max_tokens against ~8,000 tokens a minute,
        # so give the reply all the room that's left (the model's hidden thinking uses some).
        prompt_estimate = (len(self.SEED) + len(self.who_am_i()) + len(prompt)) // 3 + 50
        tpm = self.brain.tpm.get(self.brain.models["main"], TPM_LIMIT)
        room = max(2500, min(7000, tpm - prompt_estimate))
        reply = self.ask("build", prompt, max_tokens=room, json_mode=False)
        title = craft.header_value(reply, "TITLE") or (project or {}).get("title") or decision["subject"]
        about = craft.header_value(reply, "ABOUT")
        if self.brain.last_finish == "length":  # cut off mid-page: keep what was there before
            return {"summary": f"ran out of time before '{title}' was finished, so left it as it was"
                               + ("; it may need to be simpler" if project else "")}
        page = craft.sanitize_html(reply)
        if not page:
            return {"summary": f"hammered at '{title}' but it would not hold together"}
        if len(page) > PAGE_LIMIT + len(craft.GUARD):
            return {"summary": f"built '{title}' but it grew too big for the shelf; "
                               "kept the old version and will need to make it smaller"}
        allowed, why = self.check("web page (HTML code)", title, page)
        if not allowed:
            print(f"  [page held back: {why}]")
            return {"summary": f"built '{title}' but took it apart again, unsatisfied"}
        if not project:
            slug = craft.slugify(title)
            taken = {p["slug"] for p in projects}
            while slug in taken:
                slug = f"{slug}-{random.randint(2, 99)}"
            project = {"slug": slug, "title": title, "started": iso(), "status": "in progress",
                       "versions": 0}
            projects.append(project)
        project.update({"title": title, "about": about, "updated": iso(),
                        "versions": project.get("versions", 0) + 1})
        (self.docs / "workshop").mkdir(parents=True, exist_ok=True)
        (self.docs / "workshop" / f"{project['slug']}.html").write_text(page, encoding="utf-8")
        self.last_project = project
        return {"summary": f"worked on the page '{title}' ({about})",
                "creation": f"workshop/{project['slug']}.html"}

    def no_diary(self):
        """The entry when the reply had none in it."""
        return "A quiet hour."

    def reflect(self, decision, letter):
        happened = "\n".join(f"- {e['summary']}{e.get('reference_note', '')}" for e in self.events)
        visitors = getattr(self, "visitors", None) or []
        letter_part = self.gate_part(letter)
        # What came by stands next to what he did, with the same choice his letters get. Higher up, among
        # the weather and his needs, it reached about a third of his entries (28 meetings to 2026-12-23).
        beings_part = (f"\nSince your last diary entry, beings came to the keep:\n{self.beings_news()}\n"
                       "Your diary can mention this or not, as you like.\n") if self.beings_news() else ""
        worn = recent_phrases(self.diary)
        worn_part = ("\nWords your recent entries keep using (find new ones this time): "
                     + "; ".join(f"'{p}'" for p in worn) + ".") if worn else ""
        # The wording shifts a little each time but the same sentences come back ("Got to row
        # 118." / "Got to row 119.", "Not much else changed."): name them, whatever the numbers.
        stale = worn_sentences(self.diary)
        if stale:
            worn_part += ("\nSentences your recent entries keep coming back to, in nearly the same words "
                          "(don't reuse them, even with new numbers; you can still say what you did, "
                          "just in other words): "
                          + " / ".join(f"\"{s[:140]}\"" for s in stale) + ".")
        if self.diary:   # a quiet hour tempts it to retell the last entry; it shouldn't
            worn_part += (f"\nYour previous entry, already written (do not retell or rephrase it): "
                          f"\"{diary_excerpt(self.diary[-1], 320)}\"")
            # the same job again (the courtyard wall, a lantern guard, over and over) tempts it to
            # retell those entries: show it what it wrote the last two times, and let it move on
            last = self.events[-1] if self.events else {}
            doing = last.get("activity") if last.get("ok") and not last.get("fallback") else None
            before = [e for e in reversed(self.diary[-12:-1])
                      if doing and e.get("activity") == doing and not e.get("fallback") and not e.get("attempt")][:2]
            for e in before:
                worn_part += (f"\nYou did this before too ({doing}, {ago(e['time'])}) and wrote: "
                              f"\"{e['text'][:260]}\"")
            if before or (doing and doing in self.recent_kinds(1)):
                worn_part += ("\nYou've done this before, so don't retell those entries or follow their "
                              "pattern (same opening, same kind of progress report, same closing line). "
                              "Say what was different this time, if anything was. If the work went much "
                              "the same, a single short line about it is enough, and the rest can be about "
                              "something else that is really here: a thought, something you wondered, the "
                              f"{self.REALLY_HERE}. Stay true to what you did just now (above): "
                              "never add things you didn't do just to seem new.")
        if self.events and all(e.get("activity") in ("sleep", "rest") for e in self.events):
            worn_part += ("\nYou mostly slept or rested this time. One or two lines about that (how "
                          "you slept, what you woke up thinking, how it feels to stop) is plenty.")
        exhausted = self.needs["rest"] < EXHAUSTED
        sleep_part = (f"\nYou are exhausted (rest {round(self.needs['rest'])}/100). Your body won't take "
                      "more: your plan must include proper sleep on the bedroll, an hour or more.") if exhausted else ""
        if self.trip():                        # the time out there opens its plan, however it words it
            out = outdoors.STRETCH[self.trip()]
            sleep_part += (f"\nYour plan starts out at the {out[0]['place']} ({out[0]['note']}, about "
                           f"{sum(x['minutes'] for x in out)} minutes): make that your first step, then plan what comes after.")
        project_part = ("\nYou worked on a workshop project; say in project_note what you'd like to "
                        "do next with it, and set project_done true if you consider it finished."
                        ) if getattr(self, "last_project", None) else ""
        length = ("40-160 words; it was a long evening, so there may be more to say"
                  if self.session == "long" else
                  "15-90 words; one or two lines is fine when not much happened")
        day = continuity.today(now())
        # Don't turn incoming correspondence into persistent goals or anniversaries.
        personal = not letter and self.personal_room()
        data = self.ask("reflect", (
            f"{self.context(None, letter, on_his_mind=False, beings=False)}\n\nWhat you did just now:\n{happened}\n{beings_part}{letter_part}"
            f"{project_part}\n\nBefore you settle, write in your diary (first person, honest, "
            f"in your own voice, {length}). Write only about what is new since your last entry: "
            "what you did, noticed, thought or changed your mind about. Let the length follow "
            "what happened; do not pad a quiet hour.\n"
            "Look at your recent diary above first. Do not reuse its images, comparisons or "
            "phrases, and do not open the same way it did. A running joke may come back once in "
            f"a while, not in back-to-back entries.{worn_part}\n"
            "It need not all be about work: what you noticed, wondered, liked or disliked counts "
            "as much as what you got done.\n"
            "Keep the diary to what happened. Do not end it with how you feel or what you will "
            f"do next: your mood and plan go in their own fields below{self.PLAN_SEEN}.\n"
            "Write it the way you described your own voice: like talking to a friend who knows "
            f"{self.KNOWS}, not like a storyteller. Say what you thought about it, not only what "
            "happened: an opinion, a small complaint, something that went wrong, something you "
            "found funny. Keep your own humour; plain is not the same as dull.\n"
            "Habits to drop, because they make it sound like a book instead of a person: "
            "objects acting like people (a fire that approves, a stone that resists), "
            "describing light, dust, shadows or sounds to set a mood, and ending on a neat image.\n"
            "Only to show what plain sounds like (tone only; these are not yours, do not reuse "
            "their subjects, words or jokes, and your own voice comes first):\n"
            f"  \"{self.PLAIN_WORK}\"\n"
            "  \"Didn't get much done. Read for a bit, got bored, read something else. Not every "
            "day has to count.\"\n"
            f"  \"Tried to draw {self.PLAIN_DRAWN} three times. Gave up. Will try again when I'm less "
            "annoyed with it.\"\n"
            "Then give your mood, what has been on your mind, and plan the next two "
            f"hours or so: 3-6 steps of where you'll be {self.AROUND} and what you'll be doing "
            f"there{self.WATCHED}. It is {part_of_day()}. {self.sky_line()} Let the plan fit the "
            "time of day. Mind how you feel: sleeping restores rest, the fire restores warmth."
            f"{sleep_part}\n"
            "For each step, give one or two passing thoughts: what goes through your head while "
            "you're there, in your voice and in English, under 15 words each. Small and in the moment (a "
            "complaint, a joke, something you notice or wonder), not a summary of the diary, and "
            f"not repeating each other.{self.THOUGHTS_SEEN}\n"
            f"mood: one of {MOODS}. emote: one of {EMOTES}. place: one of {self.plan_places(self.trip())}. "
            f"action: one of {ACTIONS}.\n"
            "interests: what has been on your mind these days, up to five, a few words each; [] if nothing has.\n"
            "self_description: rewrite it only if you feel you have changed; else ''.\n"
            f"{continuity.prompt(self.memory, day) if personal else ''}\n"
            'Reply as JSON: {"diary": "", "mood": "", "emote": "", "interests": [""], '
            '"self_description": "", "plan": [{"place": "", "action": "", "minutes": 20, '
            '"emote": "", "note": "", "thoughts": [""]}]'
            f"{self.PROJECT_REPLY}"
            f"{self.gate_fields()}"
        # With friends' letters to answer it thinks a little harder: at the lightest setting it
        # sometimes took a writer's story for its own or misremembered its own keep.
        ), max_tokens=3100 if visitors else 2800, temperature=DIARY_TEMPERATURE,
            effort="medium" if visitors else "low")
        mood = choice(data.get("mood"), MOODS, decision["mood"])
        emote = choice(data.get("emote"), EMOTES, "dots")
        label = self.events[0].get("label") if len(self.events) == 1 else None
        text = str(data.get("diary") or "").strip()[:2000] or self.no_diary()

        text, held = self.settle_gate(data, text)

        defaults = any(e.get("fallback") for e in self.events)
        attempts = any(not e["ok"] for e in self.events)
        if (defaults or attempts) and len(self.events) > 1:
            label = "evening (" + ", ".join(e.get("label") or e["activity"] for e in self.events) + ")"
        entry = {"time": iso(), "activity": decision["activity"] if len(self.events) == 1 else "evening",
                 **({"fallback": True} if defaults else {}),
                 **({"attempt": True} if attempts else {}),
                 **({"label": label} if label else {}),
                 "mood": mood, "emote": emote, "text": text,
                 "creations": [e["creation"] for e in self.events if e.get("creation")]}
        work = [e.get("construction", e["summary"]) for e in self.events if "plan" in e]
        if work:
            entry["construction"] = work
        if personal and not held and not defaults and isinstance(data.get("diary"), str) and data["diary"].strip():
            continuity.update(self.memory, entry, data, day)
        if getattr(self, "bookmark_page", 0):
            self.memory["bookmark_after"] = self.bookmark_page
        self.diary.append(entry)
        self.append_line("diary.jsonl", entry)

        # Interests fade unless touched again; this is what grows (and retires) hobbies.
        # At ~12 wake-ups a day: a passing curiosity fades in ~3 days, a real hobby
        # survives about a week of neglect, a long-held passion nearly two.
        # (He isn't shown the list while he writes: with it in view he gave back the same two topics every
        # time for five weeks, and without it neither, 2026-12-24. He still sees it when he decides.)
        interests = {k: v * 0.96 for k, v in self.memory["interests"].items()}
        topics = data.get("interests")
        topics = [t.strip().lower()[:40] for t in (topics if isinstance(topics, list) else [])[:5] if isinstance(t, str)]
        named = sorted(set(topics) - {""})
        continuity.notice_echo(self.memory, "interests", self.memory.get("last_interests", []), named)
        self.memory["last_interests"] = named
        for topic in dict.fromkeys(topics):           # (named twice in one answer counts once)
            if topic:
                interests[topic] = interests.get(topic, 0) + 1.0
        self.memory["interests"] = dict(sorted(
            ((k, round(v, 3)) for k, v in interests.items() if v >= 0.25), key=lambda kv: -kv[1])[:14])

        new_self = str(data.get("self_description") or "").strip()
        if new_self and new_self != self.identity.get("self_description"):
            self.identity["self_description"] = new_self[:400]

        project = getattr(self, "last_project", None)
        if project:
            project["next"] = str(data.get("project_note") or "")[:300]
            if data.get("project_done"):
                project["status"] = "finished"

        self.file_letters(letter)

        # Its own pastimes fade like interests: a habit stays, a passing fancy is forgotten.
        kept = []
        for p in self.memory["pastimes"]:
            p["strength"] = round(p.get("strength", 1.0) * 0.96, 3)
            if p["strength"] >= 0.25:
                kept.append(p)
            else:
                print(f"  let a pastime go: {p['name']}")
        self.memory["pastimes"] = kept

        steps = self.clean_plan(data.get("plan"), emote, held, trip=self.trip())
        if not steps:
            steps = [{"place": "fire", "action": "sit", "minutes": 60, "emote": emote, "note": "resting", "thoughts": []}]
        steps = self.body_limits(self.trip_first(steps))
        self.save("plan.json", {"start": iso(), "mood": mood, "steps": steps})
        self.draw_out(steps)
        self.memory["entries_since_condense"] = self.memory.get("entries_since_condense", 0) + 1

    def draw_out(self, steps):
        """Setting out: a being due later today that suits the place may come to it out there instead,
        or now and then one turns up there (outdoors.come_out)."""
        trip = self.trip()
        if not trip or not creatures.enabled() or not steps or steps[0]["place"] != outdoors.PLACES[trip]:
            return
        t0 = now()
        state = creatures.load(self.world)
        t1, step = t0 + dt.timedelta(minutes=steps[0]["minutes"]), creatures.load_bestiary(self.world)["step"]
        a = (outdoors.come_out(state, steps[0]["place"], t0, t1, self.sky, step, keep=self.keep)
             or neighbours.come_out(state, steps[0]["place"], t0, t1, self.sky, step, keep=self.keep))   # (or some of the Neighbours)
        if a:
            (self.world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
            print(f"  out there, {'it finds' if a.get('found') else 'it draws'} {a['kind']}: at the {a['drawn']} at {a['start']}")

    def trip(self):
        """The trip outside the walls it made this wake (the last one), if any."""
        return next((e["trip"] for e in reversed(self.events) if e.get("trip")), None)

    def trip_first(self, steps):
        """A trip this wake: its plan opens with the time out there (outdoors.STRETCH), as long as the
        trip takes, whatever it wrote; it can't wander out there again later in the same plan."""
        trip = self.trip()
        if not trip:
            return steps
        stretch = [dict(x, thoughts=[]) for x in outdoors.STRETCH[trip]]
        if not outdoors.has_shed(self.keep):
            stretch = [dict(x, place="fire") if x["place"] == "woodshed" else x for x in stretch]
        out_place = outdoors.PLACES[trip]
        mine = next((x for x in steps if x["place"] == out_place), None)
        if mine:                                # its own words for the time out there: its thoughts and note
            stretch[0]["thoughts"] = mine["thoughts"]
            stretch[0]["note"] = mine["note"] or stretch[0]["note"]
            stretch[0]["emote"] = mine["emote"]
        rest = [x for x in steps if x["place"] not in outdoors.OUT]
        return (stretch + rest)[:6]

    def clean_plan(self, raw, emote, held=False, trip=None):
        """Its plan, checked: known places and actions, sensible lengths, a few short thoughts."""
        steps = []
        for step in (raw or [])[:6]:
            if not isinstance(step, dict):
                continue
            minutes = step.get("minutes")
            action = choice(step.get("action"), ACTIONS, "sit")
            longest = 150 if action == "sleep" else 90
            thoughts = [] if held else [str(t).strip()[:140] for t in (step.get("thoughts") or [])
                                        if isinstance(t, str) and t.strip()][:2]
            steps.append({
                "place": choice(step.get("place"), self.plan_places(trip), "fire"),
                "action": action,
                "minutes": max(5, min(longest, int(minutes))) if isinstance(minutes, (int, float)) else 20,
                "emote": choice(step.get("emote"), EMOTES, emote),
                "note": "" if held else str(step.get("note") or "")[:100],
                "thoughts": thoughts,
            })
        return steps

    def body_limits(self, steps):
        """However determined it is, an exhausted body sleeps. Below EXHAUSTED its plan gets
        at least an hour on the bedroll; when it's completely spent, that comes first."""
        rest = min(self.needs["rest"], getattr(self, "rest_on_waking", 100))   # how tired it woke up
        if rest >= EXHAUSTED:
            return steps
        asleep = sum(s["minutes"] for s in steps if s["action"] == "sleep")
        if asleep >= 60:
            return steps
        nap = {"place": "bedroll", "action": "sleep", "minutes": 90 if rest <= SPENT else 60,
               "emote": "zzz", "note": "too tired to keep going", "thoughts": []}
        steps = [s for s in steps if s["action"] != "sleep"]
        if rest <= SPENT:
            steps = [nap] + steps
        else:
            steps = steps[:1] + [nap] + steps[1:]
        print(f"  [its body takes over: sleeps {nap['minutes']} minutes (rest {round(rest)})]")
        return steps[:6]

    def plan_places(self, trip=None):
        """Where it can be in its plan: its places, plus the unmended parts of the keep (and, after a
        trip outside the walls this wake, the place it went)."""
        return life.places(self.keep) + [f"repair:{k}" for k in life.repair_jobs(self.keep) if k in life.REPAIRS] + (
            [outdoors.PLACES[trip]] if trip else [])

    def condense(self):
        """Fold old diary entries into a short life story, so memory fades gracefully,
        and let it add to its character sheet what it has noticed about itself."""
        count = self.memory.get("entries_since_condense", 0)
        if not self.memory.get("summary") and len(self.diary) == count + 1 and self.diary[0].get("activity") == "waking":
            count += 1  # the first words precede the first reflection
        recent, remaining = continuity.pending(self.diary, count)
        if not recent:
            return
        added = self.identity.get("added", {})
        mine = [a["text"] for s in SHEET_SECTIONS for a in added.get(s, [])]
        told = self.memory.get("summary") or ""
        kept = pages = ""
        if continuity.RECORDS:
            turn = len(self.diary) // 8     # (moves on even if he tells the same story again)
            pages = continuity.older(self.diary, count, turn)
            try:
                kept = continuity.records(self.keep, self.load("bestiary.json", {}), self.memory,
                                          self.read_lines("writings.jsonl"), turn)
            except (AttributeError, KeyError, TypeError, ValueError) as err:   # (an odd record never costs him the wake)
                print(f"::warning::Life story written without the records list ({type(err).__name__})")
        # Shown his last version, he copies it word for word, whatever else is beside it (tried on his own
        # model, 2026-12-22). So he tells it from his pages and records; the last version is kept in stories.jsonl.
        sources = ([f"{self.RECORDS} (use or pass over any of it):\n{kept}"] if kept else []) + (
            [f"Some older pages of your diary:\n{pages}"] if pages else
            [f"Your life story so far, as you last wrote it:\n{told or '(none yet)'}"]) + [f"Your recent diary:\n{recent}"]
        data = self.ask("condense", (
            "\n\n".join(sources) +
            f"\n\n{'Write' if pages else 'Rewrite'} your life story in 120-220 words, first "
            "person. Keep what matters to you: your habits, loves, grudges, unfinished business, "
            f"running jokes. Let small things fall away. Your story is only what you actually lived{self.OTHERS_CLAIMS}. Keep guesses tentative and distinguish "
            "plans, failed attempts and finished work. If nothing above shows a detail, leave it out.\n"
            "Then look at your recent days: have you noticed something new about yourself, a habit, "
            "quirk, value, fear or trait that is not on your sheet yet? Add at most two, only if "
            "they are really true (none is fine). In seen, copy the few words from a diary page above that "
            "show it. Things you added before that no longer feel true "
            f"can be dropped. Things you added before: {mine or 'none'}.\n"
            f'section must be one of {SHEET_SECTIONS}.\n'
            'Reply as JSON: {"summary": "", "add": [{"section": "", "text": "", "seen": ""}], "drop": []}'
        ), max_tokens=1600)
        if not isinstance(data.get("summary", ""), str) or any(
                not isinstance(data.get(key, []), list) for key in ("add", "drop")):
            raise LLMError("incomplete condensation reply")
        summary = data.get("summary", "").strip()
        if not summary:
            raise LLMError("empty condensation reply")
        if len(summary.split()) < continuity.STORY_WORDS:     # (his last one stays, and he tries again next wake)
            raise LLMError("condensation reply too short for a life story")
        summary = continuity.whole(summary)
        if told and told != summary:                  # (nothing he wrote is lost)
            self.append_line("stories.jsonl", {"until": iso(), "text": told})
        continuity.notice_echo(self.memory, "story", told, summary)
        self.memory["summary"] = summary
        self.memory["entries_since_condense"] = remaining
        self.identity["added"] = added
        drop = {str(d).strip().lower() for d in (data.get("drop") or [])}
        for section in SHEET_SECTIONS:
            added[section] = [a for a in added.get(section, []) if a["text"].lower() not in drop]
        for item in (data.get("add") or [])[:2]:
            if not isinstance(item, dict) or not isinstance(item.get("text"), str):
                continue
            section, text = str(item.get("section", "")).lower(), str(item.get("text", "")).strip()[:140]
            if text and not continuity.shown(item.get("seen"), recent + "\n" + pages):   # (it stays on his sheet, so it needs a page)
                print("  [a new trait left out: no diary page shows it]")
                continue
            if (section in SHEET_SECTIONS and text and len(added[section]) < 6
                    and not any(a["text"].casefold() == text.casefold() for a in added[section])):
                added[section].append({"text": text, "since": iso()})
                print(f"  noticed about itself ({section}): {text}")

    def live_out(self, plan):
        """What the hours since it was last counted did to its needs."""
        life.live_out_plan(self.needs, plan, self.keep, self.sky)

    def catch_up(self):
        """Bring its needs up to now: time passing, and the plan it has been living out."""
        before = {n: self.needs[n] for n in life.NEEDS}
        life.drift(self.needs, self.needs_idle_minutes)
        last_plan = self.load("plan.json", {})
        self.live_out(last_plan)
        if last_plan.get("steps"):
            self.append_line("evidence.jsonl", {
                "time": iso(), "kind": "lived", "plan": [[s["place"], s["action"], s["minutes"]] for s in last_plan["steps"]],
                "since": last_plan.get("applied_until") or last_plan.get("start"), "mood": last_plan.get("mood"),
                "before": before, "after": {n: self.needs[n] for n in life.NEEDS}})
            # A failed glance still saves its needs. Keep the matching time boundary.
            last_plan["applied_until"] = iso()
            self.save("plan.json", last_plan)
        return last_plan

    def sleep_on(self, last_plan, early=False):
        """At night a tired knight simply sleeps: no thinking, no diary, just rest.
        (No AI is used. Letters wait at the gate until morning.) early: its mind's allowance ran
        out for the day, so it turns in early instead."""
        plan = {"start": iso(), "mood": last_plan.get("mood") or "sleepy", "applied_until": iso(),
                "steps": [{"place": "bedroll", "action": "sleep", "minutes": 120, "emote": "zzz",
                           "note": "turned in early" if early else "asleep for the night"}]}
        self.save("plan.json", plan)
        self.identity["last_wake"] = iso()   # so the next check comes about two hours later
        if not early:
            self.identity["nights_slept_through"] = self.identity.get("nights_slept_through", 0) + 1

    def place_at(self, plan, t):
        """Where its plan had it at time t (None outside the plan)."""
        step = plan_step_at(plan, t)
        return step["place"] if step else None

    def doing_now(self, plan):
        """What it is doing in its plan right now, and what's still to come."""
        steps = plan.get("steps") or []
        elapsed, t, current, later = minutes_since(plan.get("start")) or 0, 0, None, []
        for s in steps:
            if current is None and elapsed < t + s["minutes"]:
                current = s
            elif current is not None:
                later.append(s)
            t += s["minutes"]
        return current, later

    def encounter(self, a):
        """A being has come. A short awake stretch: what it notices, then 2-3 quick decisions, each
        its own; fair rules (encounters.py) settle what comes of them. If another being is here
        too and has already arrived, the two get one bounded exchange at arrival only — the
        first reacts, the second replies — and then it is back to Rooken. It writes about it in
        its diary at its next full wake-up, with everything in front of it."""
        plan = self.catch_up()
        plan["applied_until"] = iso()
        self.save("plan.json", plan)
        kind, start = a["kind"], now()
        state, best = creatures.load(self.world), creatures.load_bestiary(self.world)
        person = (a.get("person") or {}).get("id")           # someone on the road: what he knows is of them, not their kind
        group = best.setdefault("people", {}).setdefault(person, {}) if person else best["kinds"].setdefault(kind, {})
        entry = encounters.meeting_entry(a, group, state)
        known = encounters.knowledge(entry, bool(person), group=group)
        nb = encounters.is_neighbour(a)
        if nb and neighbours.known_line(best, kind):
            known += " " + neighbours.known_line(best, kind)   # (who he has seen most, by costume)
        caller = kin.is_kin(a)
        if caller:                                  # one of the six callers: what is true as they meet, and what he knows of last time
            kin.prepare(a, state, self.keep, self.sky, start)
            known = (known + " " + kin.known_line(state, kind, self.keep)).strip()
        woke = is_night()
        if woke:
            life.change(self.needs, {"rest": -6})
        current, _ = self.doing_now(plan)
        # A daytime check can interrupt a nap without counting against the weekly night cap.
        nap = not woke and current and current["action"] == "sleep"
        doing = ("asleep on your bedroll, until it woke you" if woke else
                 "napping until it woke you" if nap else
                 f"{DOING.get(current['action'], current['action'])} at the {current['place']}" if current else
                 "dozing by the fire")
        # out at the forest edge or the lake: a being that suits the outdoors and arrived while he was
        # out meets him there; anything else, he sees the signs and comes back to the keep (outdoors.where_met)
        out_place = current["place"] if current and current["place"] in outdoors.OUT and not woke else None
        arrived = encounters._parse(a.get("start")) or now()
        if not out_place and a.get("drawn") and self.place_at(plan, arrived) == a["drawn"]:
            out_place = a["drawn"]                  # (drawn to him out there; the check-in only came after he was home)
        where = outdoors.where_met(kind, out_place, bool(out_place) and self.place_at(plan, arrived) == out_place)
        if nb:                                      # the Neighbours: out there only if they came to him out there
            where = neighbours.where(a, out_place, bool(out_place) and self.place_at(plan, arrived) == out_place)
        if out_place:
            doing = {"forest": "felling a tree at the forest edge", "lake": "fishing at the lake"}[out_place]
            if where == "keep":
                doing += ", until the signs from the keep drew you back"
        a["where"] = where
        history, prepared, shown, shown_exchange = [], False, "", False

        def recount(h):
            if h.get("fallback"):
                return f"You watched by default when the choice was unclear. {h['happened']}"
            return f"You chose to {h['choice'].replace('_', ' ')}: {h['how']} What happened: {h['happened']}"

        a["seeing"] = best["step"]                                # (its mind describes only what he can see)
        partner = next((x for x in state["appearances"] if x.get("id") == a.get("with")), None)
        # Independent visits can overlap later. Only a present partner belongs in this
        # meeting's scene, reactions, odds or record. Leave the saved schedule linked.
        if a.get("with_kind") and not encounters.partner_present(a, partner, start):
            a = a.copy()
            for key in ("with", "with_kind", "with_met", "stance", "prevails"):
                a.pop(key, None)
            partner = None
        if partner and partner.get("met"):
            a["with_met"] = True                                  # the other one was already met, earlier
        for x in filter(None, (a, partner)):                      # (before either mind, or he, hears why it came)
            encounters.recall_reason(x, self.read_lines("encounters.jsonl"))
        exchange = []
        if partner and not a.get("reacted") and not partner.get("reacted"):
            # the later-arriving of the pair has to have arrived by now, or there is nothing to react to
            later = a if encounters._parse(a["start"]) >= encounters._parse(partner["start"]) else partner
            earlier = partner if later is a else a
            # arrived by now — or, for a companion, arriving within minutes, during this meeting
            if encounters._parse(later["start"]) <= now() or a.get("companion") or partner.get("companion"):
                mode = minds.mind_mode()
                if mode == "full":
                    print("  [full mind mode is not built yet: using the arrival exchange]")
                if minds.can_think(self.brain, self.today_usage(), self.world):
                    r = minds.react(self.brain, earlier, later, self.world,
                                    f"It is {part_of_day()}. {weather.describe(self.sky)}")
                    if r:
                        exchange.append({"kind": earlier["kind"], **r})
                        if mode != "medium" and minds.can_think(self.brain, self.today_usage(), self.world):
                            rp = minds.reply(self.brain, later, earlier, r, self.world,
                                             f"It is {part_of_day()}. {weather.describe(self.sky)}")
                            if rp:
                                exchange.append({"kind": later["kind"], **rp})
                if exchange:
                    a["reacted"] = True
                    partner["reacted"] = True
                    print(f"  arrival exchange: {exchange[0]['kind']} reacts"
                          + (f", {exchange[1]['kind']} replies" if len(exchange) > 1 else ", no reply"))
        # (the callers' reasons and ways are the rules' own, and the four who talk have a voice of their own: kin.py)
        if not caller and minds.can_think(self.brain, self.today_usage(), self.world):   # the being's own mind: why it came, how it goes about it
            m = minds.arrive(self.brain, a, self.world, f"It is {part_of_day()}. {weather.describe(self.sky)} "
                             f"The knight is {'asleep' if woke else doing}."
                             + (" You come upon him out there, away from his keep." if where in outdoors.OUT else ""))
            if m:
                minds.settle_in(a, m, entry)
                print(f"  its mind: {m['approach']}: {m['why']}")
        helped = {"count": 0, "names": [], "unnamed": 0}
        journal_prompt = ""
        helpable = creatures.nature_of(a) in visits.HELP_NATURES   # (help counts from its signs on)
        arrived = False      # (it came into sight during the meeting, after a step of its signs: keeper, 12-20)
        for step in range(1, encounters.STEPS_MOST + 1):
            ph = "here" if arrived else encounters.phase(a)
            prior = ""
            if ph == "here" and field_journal.JOURNAL and not journal_prompt:
                rows = self.read_lines("encounters.jsonl")
                others = []
                if kind in creatures.LOCAL_SEASON:
                    others = [r for r in rows if a.get("individual") and r.get("individual") != a["individual"]]
                    rows = [r for r in rows if r.get("individual") == a.get("individual")]
                latest, guess = field_journal.previous(rows, kind, person)
                told = field_journal.last_report(rows, kind, person)
                journal_prompt = field_journal.prompt(latest, guess, individual=bool(a.get("individual")))
                if guess:
                    prior = f"\nYour earlier guess ({guess['time'][:10]} UTC, still uncertain): {guess['theory']}"
                if told:
                    prior += (f"\nAn earlier report ({told['time'][:10]} UTC; what you were told, not something "
                              f"you saw): {told['report']}")
                if others and not guess and (g := field_journal.previous(others, kind)[1]):
                    prior += f"\nYour guess about others of its kind ({g['time'][:10]} UTC, still uncertain): {g['theory']}"
                if others and not told and (r := field_journal.last_report(others, kind)):
                    prior += (f"\nA report about others of its kind ({r['time'][:10]} UTC; what you were told, not something "
                              f"you saw): {r['report']}")
            opts = encounters.options(ph, kind, a, where)
            sc = encounters.scene(a, entry, best["step"], ph, history, best)
            if not history and outdoors.where_words(where, out_place):
                sc = outdoors.where_words(where, out_place) + " " + sc
            if helpable:                                          # visitors helping drive it off (a plain fact)
                h = self.visitor_help(a)
                if h and h["count"] > helped["count"]:
                    helped = h
            if ph == "here" and a.get("mind") and not shown:     # what it does first, once it is in sight
                shown = minds.told(a["mind"]["doing"], a["mind"]["says"], people.short(a["person"]) if person else "It")
                sc += " " + shown
            if ph == "here" and exchange and not shown_exchange:   # the arrival exchange, once, as quoted lines
                sc += " " + " ".join(f"{creatures.KINDS[e['kind']]['name']}: {minds.told(e['does'], e['says'])}"
                                     for e in exchange)
                shown_exchange = True
            if helpable and helped["count"]:
                sc += (f" From outside the walls, visitors are trying to help drive it off: "
                       f"{visits.helpers_line(helped)}.")
            so_far = "\n".join(f"- {recount(h)}" for h in history)
            # At the signs he can know the kind, but not yet which one is coming.
            recalled = encounters.knowledge(None, group=group) if ph == "signs" and a.get("individual") else known
            prompt = (
                f"It is {part_of_day()}. {weather.describe(self.sky)} You were {doing}.\n"
                f"{life.describe_needs(self.needs)}\n{encounters.describe_body(self.body)}\n\n"
                f"{sc}\n{recalled}{prior}\n" + (f"\nSo far:\n{so_far}\n" if so_far else "") +
                (f"\nThings you have made, if any are of use: {', '.join(o['name'] for o in self.keep['objects'][-8:])}.\n"
                 if self.keep.get("objects") else "") +
                (f"Things you were given or traded for: {', '.join(f['what'] for f in self.keep['finds'][-6:])}.\n"
                 if person and self.keep.get("finds") else "") +
                (outdoors.fish_line(self.keep) + "\n" if outdoors.is_open() and outdoors.fish_line(self.keep) else "") +
                ("\nIt hasn't reached you yet; it will be here in a moment. What do you do first? It is yours to "
                 "decide; no option is the right one:\n" if ph == "signs" else
                 "\nWhat do you do? It is yours to decide; no option is the right one, and each has its "
                 "own risks and rewards:\n") + "\n".join(f"- [{k}] {v}" for k, v in opts.items()) +
                "\nOr something of your own: describe it in how, and put in choice the option above it is closest to.\n"
                'Reply as JSON: {"thought": "what goes through your head, under 15 words, in your voice", '
                f'"choice": "one of {list(opts)}", "how": "what you do, one or two plain sentences, first person"}}')
            first_sight = ph == "here" and all(h.get("signs") for h in history)   # (more thought where it counts)
            data = self.ask("encounter", prompt, max_tokens=1400, effort="medium" if first_sight else "low",
                            temperature=0.9)
            choice = str(data.get("choice") or "").strip().lower().replace(" ", "_").strip("[]")
            fallback = choice not in opts
            if fallback:
                choice = "watch"
            how = "" if fallback else re.sub(r"\s+", " ", str(data.get("how") or "")).strip()[:240]
            thought = re.sub(r"\s+", " ", str(data.get("thought") or "")).strip()[:140]
            place, action, emote = (PEOPLE_POSE.get(choice) if person or caller else None) or POSE.get(choice) or (
                (current["place"], current["action"], "dots") if current else ("fire", "sit", "dots"))
            if place in ("courtyard", "roadside", "bout") and "courtyard" not in life.places(self.keep):
                place = "window"
            if where in outdoors.OUT:                              # out there, he stays out there
                place = where
            for x in state["appearances"]:                         # what he chose: his body on the page acts it out
                if x.get("id") == a["id"]:                         # (watching it, keeping back, a hand on his hilt)
                    x["chose"] = {"choice": choice, "at": iso()}
                    x["where"] = where
            (self.world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
            self.set_status(True, place, action, emote, how[:100], thought=thought)
            self.preview(f"{self.identity['name']} faces something")
            if ph == "signs":
                # Not here yet: a plain outcome, nothing for it to react to (no caption: the page's caption
                # is what the being did). Then it is here, and the meeting goes on.
                prepared = prepared or choice == "prepare"
                history.append({"choice": choice, "how": how, "thought": thought, "signs": True,
                                "happened": encounters.signs_done(choice, where) + " Then it is here.",
                                **({"fallback": "invalid"} if fallback else {}), "result": "neutral"})
                print(f"  encounter {step} (its signs): {choice}: {how[:80]}")
                arrived = True
                if self.encounter_pause:
                    time.sleep(self.encounter_pause)
                continue
            out = encounters.resolve(a, choice, how, {
                "needs": self.needs, "body": self.body, "keep": self.keep, "entry": entry, "group": group, "prepared": prepared,
                "step": step, "week": encounters.recent(self.world), "now": now(), "said": [h["happened"] for h in history],
                "sky": (weather.at(self.sky, now()) or {}).get("kind", ""), "help": helped["count"],
                "bouts": people.bouts(encounters._lines(self.world / "encounters.jsonl")) if kind == "knight" else 0,
                "where": where, **({"family": neighbours.family(state)} if nb else {})})
            encounters.apply(out, a, self.needs, self.body, self.keep, entry, how)
            if entry is not group:
                encounters.observation(group, how, out)
            if choice in ("offer", "treat") and outdoors.is_open():   # a fish he kept, offered: it leaves his keeping
                given = outdoors.give_fish(self.keep, how)
                if given:
                    out["text"] = (out["text"] + f" (You gave {outdoors.fish_name(given)}.)").strip()
            did = ""
            if a.get("mind") and minds.can_think(self.brain, self.today_usage(), self.world):   # its answer, within the outcome
                t = minds.turn(self.brain, a, choice, how, out,      # (the time, the sky and where, as at its arrival)
                               f"It is {part_of_day()}. {weather.describe(self.sky)}"
                               + (" You meet him out there, away from his keep." if where in outdoors.OUT else ""))
                if t:
                    did = t["does"]
                    out["text"] = " ".join([out["said"], minds.told(t["does"], t["says"], people.short(a["person"]) if person else "It")] + out["extra"]).strip()
            if caller and kin.may_speak(a, choice, out) and minds.can_think(self.brain, self.today_usage(), self.world):
                line = minds.kin_line(self.brain, a, choice, how, out, kin.memory(state, kind)["said"],
                                      f"It is {part_of_day()}. {weather.describe(self.sky)}")
                if line:                            # (a few words: told after what it did, and screened like any being's)
                    out["line"], out["text"] = line, minds.told(out["said"], "") + f" It says: {line} " + " ".join(out["extra"])
                    out["text"] = out["text"].strip()
            if caller:
                out["caption"] = kin.caption(out)   # (the drawing in words is for him; a caption has less room)
            if out["turned_back"]:
                creatures.turn_back(state, kind)
            creatures.note_arc(state, kind, out["regard"])
            prepared = prepared or choice == "prepare"
            history.append({"choice": choice, "how": how, "thought": thought, "happened": out["text"],
                            **({"fallback": "invalid"} if fallback else {}),
                            "result": out["result"], **{k: out[k] for k in ("injury", "loss", "gift", "trade") if out.get(k)},
                            **({"did": did} if did and a.get("individual") else {}),   # (it may come back: minds.history)
                            **({"damage": out.get("damage_text")} if out.get("damage") else {})})
            print(f"  encounter {step}: {choice}: {how[:80]} -> {out['result']}: {out['text'][:100]}")
            self.publish_caption(state, a, out)                    # visitors see it as it happens
            if out["ends"]:
                break
            if self.encounter_pause:
                time.sleep(self.encounter_pause)
        exchange_text = " ".join(f"{creatures.KINDS[e['kind']]['name']}: {minds.told(e['does'], e['says'])}"
                                 for e in exchange if shown_exchange)
        observed = encounters.scene(a, entry, best["step"], ph, [], best)
        # What it did first, in the words he saw then (or he guesses where it settled when he writes his note).
        story = observed + (" " + shown if shown else "") + "\n" + (
            exchange_text + "\n" if exchange_text else "") + "\n".join(
            f"- {recount(h)}" for h in history)
        subject = "this kind" if a.get("individual") else "it"
        try:
            after = self.ask("encounter_after", (
                f"{story}\n\nIt is over, for now.\n{encounters.which_one(a, best['step'])}{journal_prompt}\n"
                'Reply as JSON: {"thought": "under 15 words, in your voice", ' +
                (f'"name": "who they are to you, a few words (their name, if they gave it){" (you have called them " + entry["name"] + "; keep it unless you have a reason)" if entry.get("name") else ""}", '
                 '"note": "one or two plain sentences for your own record of the people you meet on the road: who they are, '
                 + ('and what you saw of them yourself (what they told you goes in report)' if journal_prompt else
                    'and anything you learned about them') +
                 '. Only what happened above; add nothing that did not."}' if person else
                 f'"name": "what you call {subject}, a few words{" (you have called " + subject + " " + group["name"] + "; keep it unless you have a reason)" if group.get("name") else ""}", '
                 '"note": "one or two plain sentences for your own record of the beings you meet: what it is like, '
                 + ('and what you saw of it yourself' if journal_prompt else 'and anything you learned about it') +
                 '. Only what happened above; add nothing that did not.'
                 + (neighbours.CORRECT if nb and entry.get("note") else "") + '"}')), max_tokens=700, temperature=0.8)
        except LLMError as err:
            if isinstance(err, DailyLimit):
                self.note_limit = err  # finish recording the encounter before marking the day spent
            print(f"  [no note this time: {err}]")
            after = {}
        journal = field_journal.page_for(after, latest, guess) if journal_prompt else {}
        raw_name = after.get("name")
        name = (re.sub(r"\s+", " ", raw_name).strip(" .\"")[:50]
                if ph == "here" and isinstance(raw_name, str) else "")
        raw_note = journal.get("observation") if journal_prompt else after.get("note")
        note = re.sub(r"\s+", " ", raw_note).strip()[:300] if ph == "here" and isinstance(raw_note, str) else ""
        if name:
            group["name"] = name
        if note:
            entry["note"] = note
            group["note"] = note
        if ph == "here":
            encounters.remember_meeting(a, state, entry)
        final = history[-1]["result"] if history else "neutral"
        creatures.remember(state, kind, [(h["choice"], h["result"]) for h in history])   # (a people may remember this one)
        for x in state["appearances"]:
            if x.get("id") == a["id"]:
                if nb:                              # (what came of it: the treat, the trick, the turn, for the page and after)
                    x["nb"], x["nature"] = a["nb"], a.get("nature", x.get("nature"))
                if caller:                          # (what happened, for what it keeps of the visit, and the page)
                    x["kin"] = a["kin"]
                    x["end"] = iso(min(encounters._parse(x["end"]), now() + dt.timedelta(minutes=kin.stays(a))))   # (it goes, as he was told)
                x["met"] = {"outcome": final, "steps": len(history), "time": iso()}
                x["seen"] = ph == "here"
                if a.get("mind"):
                    x["mind"] = a["mind"]
                if exchange:
                    x["reacted"] = True
                if helped["count"]:
                    x["help"] = helped
            if a.get("with") and x.get("id") == a["with"] and (x.get("companion") or a.get("companion")):
                # the one it came with was met too (a companion pair only; an independent
                # second gets its own encounter, in its turn, and is never stamped "with")
                x["met"] = {"outcome": "with", "time": iso()}
                x["seen"] = ph == "here"
                x["with_met"] = ph == "here"
                if exchange:
                    x["reacted"] = True
        partner_stance = partner.get("stance", "") if partner else ""
        if a.get("with_kind"):
            creatures.note_relation(state, kind, a["with_kind"], a.get("stance", ""), partner_stance)
            if ph == "here" and partner and partner.get("met", {}).get("outcome") == "with":
                # a bestiary note for the partner, only when Rooken actually saw it with the lead
                pentry = best["kinds"].setdefault(partner["kind"], {})
                if not pentry.get("note"):
                    pentry["note"] = encounters.partner_note(kind, entry, partner["kind"], a.get("stance"))
        (self.world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        (self.world / "bestiary.json").write_text(json.dumps(best, indent=2, ensure_ascii=False), encoding="utf-8")
        encounters.record(self.world, {"time": iso(start), "id": a["id"], "kind": kind, "woke": woke, "steps": history,
                                  **({"individual": a["individual"]} if ph == "here" and a.get("individual") else {}),
                                  **({"age": encounters.age_of(a)} if ph == "here" and not person and encounters.age_of(a) else {}),
                                  **({"mood": a["variant"]["kind"]} if ph == "here" and creatures.KINDS.get(kind, {}).get("form_natures")
                                     and (a.get("variant") or {}).get("kind") else {}),
                                  **({"journal": journal} if journal else {}),
                                  **({"where": where} if where != "keep" or out_place else {}),
                                  **({"person": person} if person else {}),
                                  "injury": any(h.get("injury") for h in history),
                                  "damage": any(h.get("damage") for h in history),
                                  "loss": any(h.get("loss") for h in history), "note": note,
                                  "why": (a.get("mind") or {}).get("why", a.get("drive", "")),
                                  **({"exchange": exchange} if exchange else {}),
                                  **({"helped_by": helped} if helped["count"] else {}),
                                  **({"with": a["with_kind"], "stance": a.get("stance")} if a.get("with_kind") else {})})
        # What happened comes first when room is short: cut from the end at 900, 20 of his first 28 accounts
        # stopped before it did (his diary was never told the glassbeak left a pebble, though his own note was). The scene gives way.
        told = " ".join(recount(h) for h in history)[:NEWS_CHARS]
        seen = (("It woke you in the night. " if woke else "It interrupted your nap. " if nap else "")
                + (outdoors.where_words(where, out_place) + " " if out_place else "")
                + observed
                + (f" Visitors outside the walls tried to help drive it off: {visits.helpers_line(helped)}." if helped["count"] else "")
                + (" " + exchange_text if exchange_text else ""))
        room = NEWS_CHARS - len(told) - 1
        if len(seen) > room:
            seen = seen[:max(0, room - 3)].rsplit(" ", 1)[0] + "..."
        self.memory["beings_since"].append({"time": iso(start), "kind": kind, "text": f"{seen} {told}".strip()})
        if after.get("thought"):
            thought = str(after["thought"]).strip()[:140]
            self.memory["recent_thoughts"] = (self.memory.get("recent_thoughts", []) + [thought])[-12:]
            plan["live_thought"] = {"text": thought, "time": iso()}
            self.save("plan.json", plan)
        self.memory["last_encounter"] = iso()
        return history

    def publish_caption(self, state, a, out):
        """A line for the keep page about what the being just did. Anything a mind wrote is screened
        first, like everything public; if it is held back, the rules' own plain words stand in."""
        text = re.sub(r"\s+", " ", out.get("caption") or out["text"]).strip()
        if a.get("mind") or out.get("line"):
            ok, why = self.check("caption", a["kind"], text)
            if not ok:
                print(f"  [caption held back: {why}]")
                text = kin.caption({**out, "line": ""}) if a.get("kin") else out.get("said") or ""
        for x in state["appearances"]:
            if x.get("id") == a["id"] and out.get("choice") == "spar":   # how a bout went: the page plays its ending
                x["bout"] = {"result": out["result"], "at": iso()}
        if not text and out.get("choice") != "spar":
            return
        for x in state["appearances"]:
            if x.get("id") == a["id"] and a.get("nb"):   # (the Neighbours: the page follows the turn, the treat, live)
                x["nb"], x["nature"] = a["nb"], a.get("nature", x.get("nature"))
            if x.get("id") == a["id"] and a.get("kin"):
                x["kin"] = a["kin"]
            if x.get("id") == a["id"] and text:
                x["caption"], x["caption_at"] = text[:240], iso()
        (self.world / "creatures.json").write_text(json.dumps(state, indent=2), encoding="utf-8")
        life.export_state(self.world, self.docs)
        self.preview(f"{self.identity.get('name', 'The knight')} and something at the keep")

    def glance(self):
        """A light check-in between wake-ups: one passing thought, and a chance to change the
        rest of its plan if how it feels calls for it. A small prompt: no diary, no making."""
        plan = self.catch_up()
        current, later = self.doing_now(plan)
        doing = (f"{DOING.get(current['action'], current['action'])} at the {current['place']}"
                 + (f" ({current['note']})" if current.get("note") else "")) if current else \
            "dozing by the fire, your plan for now done"
        coming = ", ".join(f"{DOING.get(s['action'], s['action'])} at the {s['place']}" for s in later) or "nothing planned"
        me, sheet = self.identity, self.identity.get("sheet") or {}
        lately = self.memory.get("recent_thoughts", [])[-8:]
        system = (f"You are {me['name']} {me.get('epithet', '')}, {self.GLANCE_WHO}. "
                  f"Your voice: {sheet.get('voice', '')}\nWrite like yourself: plain and specific; no "
                  "narrator, no fantasy flourishes, no objects acting like people.")
        prompt = (
            f"TASK: glance\n\nIt is {part_of_day()}. {self.sky_line()} {self.small_life()} {creatures.places_line(self.world)} Right now you're {doing}. Still to come: {coming}.\n"
            f"{life.describe_needs(self.needs)}\n{encounters.describe_body(self.body)}\nYour mood: {plan.get('mood', '')}.\n"
            f"{self.home_brief()}\n"
            f"The last thing you wrote in your diary: {diary_excerpt(self.diary[-1], 300) if self.diary else ''}\n"
            + (f"Thoughts you've had lately (don't repeat them): {'; '.join(lately)}\n" if lately else "")
            + "\nOne passing thought, right now: under 15 words, in your voice and in English, about what's in front "
            "of you or on your mind. If how you feel calls for it (cold, exhausted, bored), you may "
            "change the rest of your plan; otherwise keep it.\n"
            f"place: one of {self.plan_places()}. action: one of {ACTIONS}.\n"
            'Reply as JSON: {"thought": "", "change_plan": false, '
            '"plan": [{"place": "", "action": "", "minutes": 20, "note": "", "thoughts": []}]}')
        data = self.read_reply("glance", parse_json(self.brain.chat([{"role": "system", "content": system},
                                                                     {"role": "user", "content": prompt}],
                                                                    max_tokens=500, json_mode=True, effort="low", temperature=0.9)))
        thought = str(data.get("thought") or "").strip()[:140]
        changed = False
        if data.get("change_plan"):
            new_steps = self.clean_plan(data.get("plan"), (current or {}).get("emote", "dots"))
            if new_steps:
                plan = {"start": iso(), "mood": plan.get("mood"), "steps": self.body_limits(new_steps)}
                changed = True
        plan["applied_until"] = iso()   # its needs are counted up to now
        if thought:
            plan["live_thought"] = {"text": thought, "time": iso()}
            self.memory["recent_thoughts"] = (self.memory.get("recent_thoughts", []) + [thought])[-12:]
        self.save("plan.json", plan)
        self.memory["last_glance"] = iso()
        print(f"  glance: {thought}" + ("  [changed its plan]" if changed else ""))
        return thought

    def live(self):
        if not self.identity.get("name"):
            self.birth()
        self.catch_up()
        self.rest_on_waking = self.needs["rest"]
        letter = self.look_outside()                     # (Rooken: letters, knocks and gifts at his gate)
        encounter = craft.wiki_random()
        rounds = self.long_rounds if self.session == "long" else 1
        decision = None
        for round_no in range(rounds):
            decision = self.decide(self.context(encounter, letter), round_no)
            print(f"Round {round_no + 1}: {decision.get('waking_thought', '')[:140]}")
            self.act(decision)
            encounter = None
            if round_no < rounds - 1:
                time.sleep(self.round_pause)
        self.answer_letters(letter)
        self.reflect(decision, letter)
        self.reflected = True
        self.memory["beings_since"] = []             # written about now (or passed over, as it chose)
        if self.memory.get("entries_since_condense", 0) >= 8:
            try:
                self.condense()
            except DailyLimit:
                raise
            except LLMError as err:
                # The reflection is complete. Keep it and try condensation next wake.
                print(f"[condensation deferred: {err}]")
        self.last_thing()
        self.identity["wakeups"] = self.identity.get("wakeups", 0) + 1
        self.identity["last_wake"] = iso()
