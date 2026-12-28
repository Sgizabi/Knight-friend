"""The Neighbours: folk in Halloween costumes all year round, who say they live "just down the mountain"
(a lie), and the tall one they call their Parent. No AI here: fair rules. Every decision the keeper made
is in docs/dev/neighbours-book.md; this is session A of its build plan (the brain).

They keep a LANE OF THEIR OWN, like the road folk (creatures.road_day): they never take a wild being's day,
and the wild's day limits don't apply to them. Their presence is frequent, the CONTENT varies, and the
escalations stay rare (the book's pacing table):
  plain      a visit with nothing strange: common, and early visits are nearly all plain
  ambient    one small oddity at most a visit (no footprints, never wet, the grin a little wider...)
  story      gifts, the knock in a rhythm, the call from below, the bush left behind, the circle of grass:
             gated by how far the family's story has come (STAGE_AT), each on its own cooldown
  rare       the turn, Rooken counted, the long breath, the puppet shadow: long cooldowns
  once ever  the family drawing, the knock from inside: kept in their state, never repeated

The family's state lives in creatures.json under "neighbours" (family()): how many visits he has seen
(their story's stage), each costume's wear (and the pumpkin's grin), the names they gave, the village they
claim, the last tell shown and every cooldown, what he gave them, and the once-ever beats.

A visit is one appearance of kind "neighbours" (children at his wall, or out where he is) or "parent" (the
Parent walking the old road, or sitting at the forest edge or by the lake). Its plan is in a["nb"], which
the keep page acts out (session B and C) and the encounter reads. Some visits are only seen (a["glance"]):
the Parent walking by or sitting and watching never stops at the wall, so there is no meeting, only a plain
fact for his diary. The rest are met like any being, with two options of their own: give a treat (they hold
a sack over the wall and ask HIM for one) and invite them in (when they ask; invited-in ones stay friendly).

The TURN happens only outside the walls (forest edge or lake, while he is out: come_out), only once the
story has come far enough, under the same hostile caps as every being, and never without at least one
warning sign he can see first (never the same sign as last time). Catching them in their lie (the weakness)
stops it: they go still and leave walking backwards. If the meeting turns out to be at the keep after all,
the turn is dropped: the keep stays safe, always.
"""

import datetime as dt
import random
import re

import creatures
import weather

LANE = "neighbours"
KINDS = ("neighbours", "parent")

# --- how often --------------------------------------------------------------------------------------
NB_CHANCE = .28                   # a visit on a given day (about two a week, a few only seen): their own lane
OUT_CHANCE = .07                  # setting out to fell or fish, some of them come to him out there (~15 a year)
STAGE_AT = [0, 6, 20, 45]         # visits seen before each stage of their story (1: plain, 2: oddities, gifts,
                                  # tells; 3: story beats and rare ones, the turn; 4: the latest once-evers): about
                                  # a month, three months and seven months in, at their pace
VISIT_HOURS = {h: (1.0 if h < 20 else .5) for h in range(9, 22)}   # by day, at dusk, by firelight
PARENT_HOURS = {h: 1.0 for h in range(9, 20)}                       # the Parent walks and sits by daylight and dusk
SPACING = 60                      # minutes kept clear of anyone else planned that day (one at the wall at a time)

# what a visit is: who comes, from which stage, whether he meets them (stop: a share that stop, the rest only seen)
VISITS = {
    "solo":      dict(w=22, stage=1, kids=(1, 1), minutes=(20, 40), spot="wall"),
    "pair":      dict(w=18, stage=1, kids=(2, 2), minutes=(20, 40), spot="wall"),
    "walk":      dict(w=18, stage=1, kids=(1, 1), minutes=(15, 25), spot="road", parent=True, stop=.3),
    "group":     dict(w=14, stage=2, kids=(3, 6), minutes=(25, 45), spot="wall"),
    "supervise": dict(w=9, stage=2, kids=(2, 4), minutes=(30, 50), spot="wall", parent=True),
    "sit":       dict(w=7, stage=2, kids=(0, 2), minutes=(40, 90), spot="trees", parent=True, stop=0),
    "minding":   dict(w=6, stage=2, kids=(1, 3), minutes=(25, 45), spot="wall", sibling=1.0),
    "trip":      dict(w=6, stage=3, kids=(3, 6), minutes=(35, 60), spot="wall", parent=True, sibling=.5),
}
ALLHALLOWS = dict(kids=(15, 15), minutes=(60, 90), spot="wall", parent=True, sibling=1.0)   # October 31: the whole family (all 15, each about its own thing; keeper 12-10)
OUT_VISIT = dict(kids=(1, 3), minutes=(20, 40))
WALL_MOST = 3                     # more than this many at the wall stand along the longer low stretch ("wide")

# --- who they are ---------------------------------------------------------------------------------------
# The fifteen costumes (ids match docs/creatures.js NB_ORDER): eight close regulars, seven rare. What he sees,
# and what they call each other (by costume, never by name).
COSTUMES = {   # (its full look, what the others call it, a short name for a list)
    "ghost": ("a sheet ghost: an old white sheet with two black eye holes", "Sheet", "sheet ghost"),
    "skeleton": ("a skeleton suit, black with white bones painted on", "Bones", "skeleton suit"),
    "pumpkin": ("a pumpkin head with a carved grin", "Pumpkin", "pumpkin head"),
    "mummy": ("mummy wraps, pale bandages wound all over", "Wraps", "mummy"),
    "scarecrow": ("a scarecrow, with a plaid shirt, straw at the cuffs and a stitched sack for a face", "Straw", "scarecrow"),
    "witch": ("a tall crooked witch hat over a black dress", "Hat", "witch"),
    "cat": ("a cat mask with stiff whiskers", "Puss", "cat mask"),
    "robot": ("a cardboard-box robot with taped seams", "Box", "cardboard-box robot"),
    "vampire": ("a vampire cape with a high collar", "Cape", "vampire"),
    "paperbag": ("a paper bag over its head with a face drawn on in crayon", "Bag", "paper-bag head"),
    "bunny": ("a bunny suit with long floppy ears", "Bun", "bunny suit"),
    "oldmask": ("a rubber old-person mask, wrinkled and smiling", "Gran", "old-person mask"),
    "spider": ("a spider costume with stuffed extra legs", "Legs", "spider"),
    "fish": ("a fish costume, its round mouth for a face hole", "Fish", "fish"),
    "bush": ("a bush costume, all leaves and twigs", "Bush", "bush"),
}
REGULARS = ["ghost", "skeleton", "pumpkin", "mummy", "scarecrow", "witch", "cat", "robot"]
RARE = ["vampire", "paperbag", "bunny", "oldmask", "spider", "fish", "bush"]
WEIGHT = {**{c: 10 for c in REGULARS}, **{c: 2 for c in RARE}}
PLACE_COSTUME = {"lake": {"fish": 4.0}, "forest": {"bush": 4.0}}   # the fish by the lake, the bush at the woodline...
AWAY_COSTUME = {"fish": .3, "bush": .3}                              # ...and less often anywhere else
# the older siblings: too tall to fold into a costume (ids match the mockup's tallghost / tallmask)
SIBLINGS = {"tallghost": ("ghost", "in a sheet that ends at its knees"),
            "tallmask": ("oldmask", "with a rubber old-person mask perched on a long head, its sleeves ending at the elbows")}
NAMES = ["Agnes", "Alf", "Bess", "Bramble", "Cuthbert", "Dora", "Edwin", "Florrie", "Hettie", "Ivy", "Jasper", "Kit",
         "Lettice", "Mabel", "Ned", "Orla", "Percy", "Rosalind", "Tabby", "Ursula", "Wilfred", "Winnie", "Clem", "Nell",
         "Pip", "Sukey", "Tam", "Wren", "Hal", "Midge"]
VILLAGES = ["Underbarrow", "Nether Wick", "Hob's End", "Coldhollow", "Little Dimmock", "Lantern Bottom", "Gloaming",
            "Low Stoat", "Mossby", "Ashen Combe"]
WEAR_STEP = (.006, .014)          # a costume wears a little more each visit: a regular's is worn through in about
                                  # two years (mending it in his workshop is a later story beat)
GRIN_STEP = .02                   # the pumpkin's carved grin, a little wider each visit (wide open after ~4 years)
WORN_AT = .5                      # past this a costume looks worn: said now and then (WORN_SAID), not every visit
WORN_SAID = .25
NATURES = {1: {"gentle": 60, "neutral": 40}, 2: {"gentle": 45, "neutral": 35, "nuisance": 20}}
SACK = .75                        # they hold a sack over the wall and ask HIM for a treat (wall visits of children)
ASK_IN = .12                      # from stage 2, they ask to be invited in (never with the Parent there)

# --- warning signs (tells): seeing = his seeing step needed to notice it -------------------------------
TELLS = {
    "still": (0, "they go too still: no fidgeting, no breath you can see, for far too long"),
    "late": (0, "one of them laughs a beat after the others, at nothing anyone said"),
    "slip": (1, "an edge of a mask lifts for a moment, and under it is only dark; a hand pushes it back"),
    "unison": (1, "they say the same words at the same moment, in the same voice"),
    "village": (2, "they name the place they live, and it isn't the name they gave before"),
    "shadow": (2, "their shadows on the grass are long, thin and many-jointed, nothing like their costumes"),
    "voice": (3, "the tall one speaks once, and it is your own voice"),   # an older sibling's own tell
}
TELL_GAP_DAYS = 10                # a tell isn't shown again this soon
PLAIN_TELL = .12                  # from stage 2, a visit that won't turn still shows a tell this often (unease, no rule)
LANTERN = "a lantern that never needs oil"   # an older sibling's quiet gift: in its light, their true shadows show

# --- small oddities (ambient: one at most a visit) ---------------------------------------------------
AMBIENT = {
    "footprints": "they leave no footprints at all in the wet grass",
    "dry": "the rain falls on them, and they stay perfectly dry",
    "grin": "the pumpkin's carved grin is a little wider than you remember",
    "lights": "later, lights move down the mountainside where there is no path",
}
AMBIENT_CHANCE = {1: .1, 2: .35, 3: .45, 4: .45}
VANISH = "the food goes in at the mouth hole of the costume, and is simply gone"   # (when he gives food)

# --- story, rare and once-ever beats: (stage, chance, cooldown days) ---------------------------------
BEATS = {
    "call": (2, .08, 20),         # a call from below the mountain at dusk: they all leave mid-sentence
    "grass": (2, .15, 14),        # flattened grass where they sat: a circle too big for how many came
    "bush_left": (3, .5, 20),     # the bush stays behind after the others leave; gone by morning
    "knock": (3, .1, 25),         # it begins with a knock at the west gate, in a rhythm (his own hammering's)
    "peoples": (2, .15, 10),      # they mention peoples he hasn't met yet
    "worn": (2, .3, 14),          # one of them wears something he gave them, wrong
    # the Parent
    "count": (1, .6, 0), "dawdle": (1, .25, 0), "listen": (2, .12, 0), "mistake": (2, .1, 10), "pocket": (2, .5, 7),
    "breath": (3, .25, 30), "puppet": (3, .1, 40), "counted": (3, .1, 60),
    # once ever
    "knock_inside": (3, .2, 0),
}
ONCE = {"knock_inside", "drawing"}
POINTS_AT = ["the keep", "the gate", "the lake", "the woodpile", "the tower", "you"]
MISTAKES = ["the old milestone by the road", "a stump at the forest edge", "a sack of grain left by the road",
            "a thorn bush by the barrow"]

# --- what they leave ----------------------------------------------------------------------------------
GIFTS = {
    "useful": ["a whetstone, cold to the touch, that never seems to wear down", "a fishing lure shaped like nothing in the lake"],
    "strange": ["a boiled sweet with your name written on the wrapper", "a candle that burns cold", "a key to no door you have",
                "a cooked fish, still warm, of a kind you can't name", "an armful of logs from a tree that doesn't grow here"],
    "unsettling": ["a drawing of you asleep on your bedroll, dated last night",
                   "a little model of your keep, with a tiny figure standing where you stand", "a jar of teeth, warm to the touch"],
}
DRAWING = "a family drawing in crayon: more figures than have ever come to your wall, and the last one a small knight"
GIFT_TIERS = {1: [], 2: ["useful", "strange"], 3: ["useful", "strange", "unsettling"], 4: ["useful", "strange", "unsettling"]}
GIFT_CHANCE = {1: 0, 2: .2, 3: .25, 4: .25}        # after a good meeting, now and then
TREAT_GIFT = {1: .1, 2: .3, 3: .35, 4: .35}        # after a treat, something back
WRONG = ["a twist of paper with pebbles in it, wrapped like sweets", "an empty sweet wrapper, folded very small",
         "a child's sock, still warm", "a conker on a string"]   # a wrong little gift, when he gave nothing
WRONG_GIFT = .35
LOGS_GIFT = 10                    # the armful of logs goes on the pile
DOES = {"an armful of logs from a tree that doesn't grow here": ("wood", LOGS_GIFT),
        "a cooked fish, still warm, of a kind you can't name": ("need", {"warmth": 3, "spirit": 2})}
USED_UP = {"an armful of logs from a tree that doesn't grow here", "a cooked fish, still warm, of a kind you can't name"}
TOOLS = {LANTERN, "a whetstone, cold to the touch, that never seems to wear down"}   # of use against beings, like what he makes

# --- treats and tricks ------------------------------------------------------------------------------
TREAT_GOOD = {"gentle": .9, "neutral": .8, "nuisance": .65}
TRICK_CHANCE = {"gentle": .25, "neutral": .4, "nuisance": .6}   # when he gave nothing and they asked
TRICK_SENT = .1                   # more, if he sent them off
FOOD = ["bread", "apple", "apples", "honey", "cake", "sweet", "sweets", "biscuit", "biscuits", "cheese", "nuts", "berries",
        "porridge", "fish", "plum", "plums", "pie", "toffee", "fudge", "jam", "egg", "eggs", "carrot", "turnip", "food"]
TRICKS = {   # (what he finds, effects); never harm to the keep; "loss" takes one of the things he made (weekly cap)
    "woodpile": ("the top of your woodpile pulled down and the logs rolled all over the grass", {"spirit": -3, "rest": -3}),
    "fire": ("a handful of wet leaves dropped on your fire: it smokes and sulks for an hour", {"warmth": -6, "spirit": -2}),
    "buckets": ("every bucket in the courtyard turned upside down, and one full of pinecones", {"spirit": -2}),
    "chalk": ("your name chalked on the gate, spelled wrong", {"spirit": -2}),
    "tied": ("the gate tied shut from the outside with costume string, in knots you have to cut", {"spirit": -3, "rest": -2}),
    "loss": ("one of the things you made gone from its place", {"spirit": -4}),
}
TRICK_HOURS = 4                   # how long a trick's mess shows on the page after they go ("fire" and "loss": nothing to draw)
DRAWN_TRICKS = ("woodpile", "buckets", "chalk", "tied")
CAUGHT = "They go very still. Then they leave, walking backwards, without once turning round."

# --- the turn (outside the walls only) ----------------------------------------------------------------
TURN_CHANCE = .4                  # of their visits out there, once the story has come far enough
TURN_GAP_DAYS = 40                # at most one turn in this many days
FRIEND = .4                       # the turned one wears a friend's costume (the tell is then its shadow, if he can see it)
SIBLING_TURN = 1 / 6              # now and then it's an older sibling (its own tell: it speaks once, in his voice)
TURN_TEXT = ("Then one of them goes completely still. The costume is flung off and away across the grass, and what was "
             "folded up inside it unfolds: long and pale and thin, far taller than you, wide and low on long arms, its "
             "head hung on a long neck. It rears up and turns its face to you: under the skin, other faces are pressed up, "
             "and it opens a mouth of teeth. Then it comes toward you, slowly, as if through water.")
AVERTED = "They go very still. Then they go back the way they came, walking backwards, and are gone."

# the same outcomes as encounters.SAYS, said of them (they, wherever it is); "+" adds how they answer (beings.REACTS)
SAYS = {
    ("watch", "good"): "You watch them, and they don't seem to mind. +",
    ("watch", "neutral"): "You watch. They go on with whatever they came for.",
    ("watch", "bad"): "You only watch, and they whisper together behind their hands. +",
    ("approach", "good"): "You go closer, and they come right up to meet you. +",
    ("approach", "neutral"): "You go closer. They stay where they are.",
    ("approach", "bad"): "You go closer. +",
    ("offer", "good"): "They take what you offer, all very polite. +",
    ("offer", "neutral"): "They thank you, but don't take it.",
    ("offer", "bad"): "Your offer doesn't go down well. +",
    ("speak", "good"): "They listen, and answer you readily. +",
    ("speak", "neutral"): "You talk a little; they answer politely, no more.",
    ("speak", "bad"): "They take what you said the wrong way. +",
    ("hide", "good"): "You keep out of sight, and after a while they go off the way they came.",
    ("hide", "neutral"): "You keep out of sight. They wait a long while.",
    ("hide", "bad"): "You keep out of sight. They call your name, sweetly, again and again, then give up. +",
    ("prepare", "good"): "You get ready before they come.",
    ("prepare", "neutral"): "You do what you can before they come.",
    ("prepare", "bad"): "They are there while you are still getting ready.",
    ("drive_off", "good"): "They take the hint, and go off the way they came.",
    ("drive_off", "neutral"): "They step back, but don't leave yet.",
    ("drive_off", "bad"): "They don't move. They just look at you. +",
    ("leave", "good"): "You carry on, and in time they go off the way they came.",
    ("leave", "neutral"): "You carry on; they linger a while.",
    ("leave", "bad"): "You carry on, and they go off whispering. +",
}
OPTIONS = {"treat": "give them a treat: put something of yours in the sack",
           "invite": "invite them in over the wall"}


# --- small helpers -------------------------------------------------------------------------------------
def _iso(t):
    return t.replace(microsecond=0).isoformat()


def _parse(s):
    return creatures._parse(s)


def is_nb(a):
    return creatures.KINDS.get((a or {}).get("kind"), {}).get("lane") == LANE


def released():
    return creatures.released("neighbours")


def family(state):
    """Their family's state (made on first use)."""
    f = state.setdefault("neighbours", {})
    f.setdefault("seen", 0)
    f.setdefault("costumes", {})
    f.setdefault("village", None)
    f.setdefault("tells", {})
    f.setdefault("last_tell", None)
    f.setdefault("beats", {})
    f.setdefault("once", {})
    f.setdefault("given", [])
    f.setdefault("gifts", [])
    f.setdefault("turns", [])
    f.setdefault("later", [])
    f.setdefault("counts", {})
    return f


def stage(fam):
    return max(i + 1 for i, need in enumerate(STAGE_AT) if fam.get("seen", 0) >= need)


def costume_state(fam, c):
    return fam["costumes"].setdefault(c, {"visits": 0, "wear": 0.0, "names": []})


def _ago_ok(stamp, at, days):
    t = _parse(stamp)
    return not t or at - t >= dt.timedelta(days=days)


def _beat_ok(fam, beat, at, st, rng):
    need, chance, gap = BEATS[beat]
    if st < need or (beat in ONCE and fam["once"].get(beat)):
        return False
    if gap and not _ago_ok(fam["beats"].get(beat), at, gap):
        return False
    return rng.random() < chance


def _pick_hour(hours, rng):
    hs = list(hours)
    return rng.choices(hs, [hours[h] for h in hs])[0]


def _keeper_hour(t):
    return weather.keeper_time(t).hour


def _busy(state, t, minutes):
    """Someone else is planned near this time (one at the wall at a time; leave room for the rest)."""
    lo, hi = t - dt.timedelta(minutes=SPACING), t + dt.timedelta(minutes=minutes + SPACING)
    for a in state.get("appearances", []):
        s, e = _parse(a.get("start")), _parse(a.get("end"))
        if s and e and not a.get("cancelled") and s < hi and lo < e:
            return True
    return False


def _peoples_day(state, day):
    """A visiting people is planned that day: the Neighbours keep away (and the peoples from them)."""
    return any(a.get("day") == day.isoformat() and creatures.KINDS.get(a["kind"], {}).get("arc") in ("tidekin", "burrow", "kite")
               for a in state.get("appearances", []))


def _costume_weight(c, place):
    """Regulars ten times as likely as the rare ones; the fish by the lake, the bush at the woodline."""
    if c in PLACE_COSTUME.get(place, {}):
        return WEIGHT[c] * PLACE_COSTUME[place][c]
    return WEIGHT[c] * AWAY_COSTUME.get(c, 1.0)


def _costumes(fam, n, rng, place=None, avoid=()):
    pool = {c: _costume_weight(c, place) for c in COSTUMES if c not in avoid}
    out = []
    for _ in range(min(n, len(pool))):
        c = rng.choices(list(pool), list(pool.values()))[0]
        out.append(c)
        pool.pop(c)
    return out


def _member(fam, c, rng, used_names, sib=None):
    cs = costume_state(fam, c)
    old = set(cs.get("names", [])[-2:]) | used_names
    name = rng.choice([n for n in NAMES if n not in old])   # a new name every visit (they never keep one)
    used_names.add(name)
    m = {"costume": c, "name": name, "wear": round(cs.get("wear", 0.0), 2)}
    if m["wear"] >= WORN_AT and rng.random() < WORN_SAID:
        m["worn"] = True                              # (said this time: frayed, patched, faded)
    if c == "pumpkin":
        m["grin"] = round(min(1.0, cs.get("visits", 0) * GRIN_STEP), 2)
    if sib:
        m["sib"] = sib
    return m


# --- planning ---------------------------------------------------------------------------------------
def plan_day(state, day, sched, step=0, rng=None, keep=None):
    """A visit from the Neighbours on this keeper's day, on their own lane, or None."""
    if not released():
        return None
    rng = rng or random.Random(day.toordinal() * 29 + 7)
    fam = family(state)
    if day.month == 10 and day.day == 31 and fam.get("allhallows") != day.year:
        fam["allhallows"] = day.year                  # the October 31 all-family night: every year, at dusk
        t = creatures._day_start(day) + dt.timedelta(hours=rng.choice([18, 19]))
        if creatures._possible("neighbours", t, sched):
            return make(state, "allhallows", t, rng, sched, step, keep)
    if rng.random() >= NB_CHANCE or _peoples_day(state, day):
        return None
    st = stage(fam)
    kinds = {k: v["w"] for k, v in VISITS.items() if v["stage"] <= st}
    visit = rng.choices(list(kinds), list(kinds.values()))[0]
    hours = PARENT_HOURS if VISITS[visit].get("parent") else VISIT_HOURS
    for _ in range(8):
        t = creatures._day_start(day) + dt.timedelta(hours=_pick_hour(hours, rng), minutes=rng.randint(0, 45))
        if creatures._possible("parent" if visit in ("walk", "sit") else "neighbours", t, sched) and \
                not _busy(state, t, VISITS[visit]["minutes"][1]):
            return make(state, visit, t, rng, sched, step, keep)
    return None                                       # (no room today, or nobody sets out in this weather)


def _seeing_ok(tell, step, lantern):
    need = TELLS[tell][0]
    return step >= need or (tell == "shadow" and lantern)


def _choose_tells(fam, at, step, lantern, rng, members, turn=None):
    """Warning signs he can see, never the last one shown, none shown too lately; a turn gets at least one."""
    sib = any(m.get("sib") for m in members)
    pool = [t for t in TELLS if _seeing_ok(t, step, lantern) and t != fam.get("last_tell")
            and (t != "voice" or (turn and members[turn["who"]].get("sib")))
            and (t != "village" or fam.get("village"))]
    fresh = [t for t in pool if _ago_ok(fam["tells"].get(t), at, TELL_GAP_DAYS)] or pool
    if turn:
        want = []
        if turn.get("friend") and "shadow" in fresh:
            want.append("shadow")                     # wearing a friend's costume: the shadow gives it away
        if members[turn["who"]].get("sib") and "voice" in fresh:
            want.append("voice")
        rest = [t for t in fresh if t not in want and t != "voice"]
        if not want or rng.random() < .4:
            want += rng.sample(rest, min(len(rest), 1))
        tells = want[:2] or fresh[:1]
    else:
        tells = [rng.choice([t for t in fresh if t != "voice"])] if fresh and [t for t in fresh if t != "voice"] else []
    who = turn["who"] if turn else 0
    return [{"tell": t, "who": who if t in ("slip", "voice", "shadow") else None, "at": round(rng.uniform(.25, .5), 2)}
            for t in tells]


def make(state, visit, t, rng, sched=None, step=0, keep=None, place=None, turn=False):
    """One visit, planned in full (who, where, what they ask, which signs and beats); added to nothing."""
    fam = family(state)
    st = stage(fam)
    spec = ALLHALLOWS if visit == "allhallows" else OUT_VISIT if visit == "out" else VISITS[visit]
    kind = "parent" if visit in ("walk", "sit") else "neighbours"
    day = creatures._keeper_day(t)
    a = creatures._appearance(kind, day, t, rng, state)
    a["start"] = _iso(t)
    a["end"] = _iso(t + dt.timedelta(minutes=rng.randint(*spec["minutes"])))
    a["variant"] = {**a["variant"], "kind": visit, "mark": "", "age": ""}
    lantern = bool(keep) and any(f.get("what") == LANTERN for f in (keep.get("finds") or []))
    if not fam.get("village"):
        fam["village"] = rng.choice(VILLAGES)
    # who comes
    spot = place or spec["spot"]
    if spot == "trees":
        spot = rng.choice(["forest", "lake"])        # the Parent sits and watches at the forest edge or by the lake
    lo, hi = spec["kids"]
    n = rng.randint(lo, hi)
    used = set()
    members = []
    sib = None
    if rng.random() < spec.get("sibling", 0):
        sib = rng.choice(list(SIBLINGS))
        members.append(_member(fam, SIBLINGS[sib][0], rng, used, sib))
    for c in _costumes(fam, n, rng, spot if spot in ("lake", "forest") else None,
                       avoid={SIBLINGS[sib][0]} if sib and visit != "allhallows" else ()):
        members.append(_member(fam, c, rng, used))
    if spot == "wall" and len(members) > WALL_MOST:
        spot = "wide"                                 # the longer low stretch (x -14.85..-12.85), or standing back
    nb = {"visit": visit, "spot": spot, "members": members, "parent": bool(spec.get("parent")), "stage": st,
          "village": fam["village"], "tells": [], "ambient": None, "beats": []}
    # what they ask
    kids_at_wall = kind == "neighbours" and spot in ("wall", "wide") and any(not m.get("sib") for m in members)
    nb["sack"] = kids_at_wall and rng.random() < SACK
    nb["asks_in"] = kids_at_wall and not nb["parent"] and st >= 2 and rng.random() < ASK_IN
    # the turn (out there only; planned by come_out)
    if turn:
        who = rng.randrange(len(members))
        if rng.random() < SIBLING_TURN and not members[who].get("sib"):
            sname = rng.choice(list(SIBLINGS))
            members[who] = _member(fam, SIBLINGS[sname][0], rng, used, sname)
        nb["turn"] = {"who": who, "at": round(rng.uniform(.55, .7), 2)}
        friend = [c for c in REGULARS if fam["costumes"].get(c, {}).get("visits")]
        if not members[who].get("sib") and friend and rng.random() < FRIEND:
            members[who] = {**members[who], "costume": rng.choice(friend), "not_them": True}
            nb["turn"]["friend"] = members[who]["costume"]
        nb["sack"] = False
    # warning signs: a turn always shows one he can see; plain visits now and then (from stage 2)
    if turn or (kind == "neighbours" and st >= 2 and rng.random() < PLAIN_TELL):
        nb["tells"] = _choose_tells(fam, t, step, lantern, rng, members, nb.get("turn"))
        if any(x["tell"] == "village" for x in nb["tells"]):
            nb["village_said"] = rng.choice([v for v in VILLAGES if v != fam["village"]])
    # one small oddity at most
    if rng.random() < AMBIENT_CHANCE[st] and kind == "neighbours":
        nb["ambient"] = _ambient(fam, members, t, sched, st, rng)
    # story beats, the Parent's moments, rare and once-ever ones
    nb["beats"] = _beats(fam, nb, t, st, step, lantern, rng, keep, state)
    a["nb"] = nb
    a["nature"] = "neutral" if (kind == "parent" or turn) else \
        rng.choices(list(NATURES[min(st, 2)]), list(NATURES[min(st, 2)].values()))[0]
    a["drive"] = _drive(nb, rng)
    stop = spec.get("stop")
    if stop is not None and rng.random() >= stop:
        a["glance"] = True                            # only seen: the Parent walks by, or sits and watches
    if place:
        a["drawn"], a["found"] = place, True
    return a


def _ambient(fam, members, t, sched, st, rng):
    now_kind = ((weather.at(sched, t) or {}).get("kind") if sched else "") or ""
    wet = sched and any((weather.at(sched, t - dt.timedelta(hours=h)) or {}).get("kind") in ("rain", "storm", "snow")
                        for h in (0, 2, 5))
    options = {}
    if wet:
        options["footprints"] = 2
    if now_kind in ("rain", "storm"):
        options["dry"] = 2
    if any(m["costume"] == "pumpkin" and costume_state(fam, "pumpkin").get("visits", 0) >= 2 for m in members):
        options["grin"] = 2
    if st >= 2 and _keeper_hour(t) >= 17:
        options["lights"] = 1                         # (walking away "never any smaller": cut, keeper 12-10)
    return rng.choices(list(options), list(options.values()))[0] if options else None


def _beats(fam, nb, t, st, step, lantern, rng, keep, state=None):
    out = []
    visit, members = nb["visit"], nb["members"]
    kids = [i for i, m in enumerate(members) if not m.get("sib")]
    hour = _keeper_hour(t)

    def add(beat, **kw):
        out.append({"beat": beat, **kw})

    if nb["parent"]:
        add("point", at=rng.sample(POINTS_AT, 2 if visit == "walk" else 1))
        if visit in ("walk", "supervise", "trip", "allhallows") and _beat_ok(fam, "count", t, st, rng):
            really = len(kids) or 1
            right = rng.random() < .4
            says = really if right else max(1, really + rng.choice([-1, 1, 1, 2]))
            add("count", really=really, says=says)
            if visit in ("walk", "supervise") and _beat_ok(fam, "counted", t, st, rng):
                add("counted")                        # it counts him too: one more finger, toward the keep
        if visit == "walk" and kids and _beat_ok(fam, "dawdle", t, st, rng):
            add("dawdle", who=kids[0])
            add("straighten", who=kids[0])
        for beat in ("listen", "mistake", "breath"):
            if (beat != "breath" or visit in ("walk", "sit")) and _beat_ok(fam, beat, t, st, rng):
                add(beat, **({"thing": rng.choice(MISTAKES)} if beat == "mistake" else {}))
        if hour >= 17 and (step >= 2 or lantern) and _beat_ok(fam, "puppet", t, st, rng):
            add("puppet")
        lost = [x["name"] for x in (keep or {}).get("lost") or [] if x.get("by") == "neighbours"]
        if lost and _beat_ok(fam, "pocket", t, st, rng):
            add("pocket", thing=lost[-1])             # what went missing, seen in its coat pocket
    if visit in ("walk", "sit"):
        return out
    if hour in range(17, 20) and _beat_ok(fam, "call", t, st, rng):
        add("call", at=round(rng.uniform(.4, .7), 2))
    if any(m["costume"] == "bush" for m in members) and _beat_ok(fam, "bush_left", t, st, rng):
        add("bush_left")
    if (visit in ("group", "trip", "allhallows") or nb["spot"] in ("forest", "lake")) and _beat_ok(fam, "grass", t, st, rng):
        add("grass")
    if nb["spot"] in ("wall", "wide") and hour in range(17, 22) and _beat_ok(fam, "knock", t, st, rng):
        add("knock")                                  # (it copies his hammering: the page's rhythm)
    unmet = unmet_peoples(state) if state is not None else []
    if unmet and _beat_ok(fam, "peoples", t, st, rng):
        add("peoples", who=unmet)                     # (peoples he hasn't met yet: they mention them)
    given = [g for g in fam.get("given", []) if g.get("kind") in ("object", "find") and not g.get("worn")]
    if given and kids and _beat_ok(fam, "worn", t, st, rng):
        add("worn", who=rng.choice(kids), thing=given[-1]["name"],
            how=rng.choice(["upside down, as a hat", "on a string round its neck, back to front", "tied to its ankle",
                            "pinned to its costume, inside out"]))
    if nb.get("sack") and _beat_ok(fam, "knock_inside", t, st, rng):
        nb["may_knock"] = True                        # (the knock from inside: only if he gives them nothing, decided after)
    return out


def _drive(nb, rng):
    if nb["visit"] in ("walk", "sit"):
        return rng.choice(["showing a child round the neighbourhood", "looking the keep over, as if weighing what it's worth",
                           "out for a walk with one of the little ones", "to sit and watch, as a grown-up does"])
    if nb.get("turn"):
        return rng.choice(["to see the knight out on his own", "a game the knight isn't told the rules of"])
    return rng.choice(["to ask the knight for a treat", "out for a walk, they say", "to see the knight in the ruin",
                       "a game the knight isn't told the rules of", "because the grown-up said they could",
                       "to stand at his wall and be polite"] if nb.get("sack") else
                      ["out for a walk, they say", "to see the knight in the ruin", "because the grown-up said they could",
                       "to stand at his wall and be polite", "a game the knight isn't told the rules of"])


def come_out(state, place, t0, t1, sched, step=0, rng=None, keep=None):
    """Setting out to fell or fish: now and then some of them come to him out there, at the woodline or on the
    shore (outdoors.come_out's partner, after it: one being at a time out there). Only out there can one turn,
    under the hostile caps, once their story has come far enough, never too soon after the last. Changes state."""
    if not released():
        return None
    rng = rng or random
    if rng.random() >= OUT_CHANCE:
        return None
    soon = t1 + dt.timedelta(hours=1)
    if any(not a.get("met") and not a.get("cancelled") and _parse(a["start"]) < soon and t0 < _parse(a["end"])
           for a in state["appearances"]):
        return None                                   # something is about already
    latest = t1 - dt.timedelta(minutes=40)
    times = [t0 + dt.timedelta(minutes=m) for m in range(10, int((latest - t0).total_seconds() // 60) + 1, 5)]
    times = [t for t in times if _keeper_hour(t) in VISIT_HOURS and creatures._possible("neighbours", t, sched)]
    if not times:
        return None
    t = rng.choice(times)
    fam = family(state)
    turn = (stage(fam) >= 3 and rng.random() < TURN_CHANCE and not _turn_near(state, fam, t)
            and creatures.hostile_allowed(state, t))
    a = make(state, "out", t, rng, sched, step, keep, place=place, turn=turn)
    state["appearances"].append(a)
    return a


def _turn_near(state, fam, t):
    """A turn already happened, or is planned, within the gap."""
    times = [_parse(x.get("at")) for x in fam.get("turns", [])]
    times += [_parse(a["start"]) for a in state.get("appearances", []) if (a.get("nb") or {}).get("turn")]
    return any(x and abs((t - x).total_seconds()) < TURN_GAP_DAYS * 86400 for x in times)


def where(a, out_place, arrived_out):
    """Where he meets them: out there if they came to him out there and he was there when they came;
    anything planned at the wall or on the road, at the keep (he sees them and comes back)."""
    spot = (a.get("nb") or {}).get("spot")
    if out_place and arrived_out and spot == out_place:
        return out_place
    return "keep"


# --- what he sees ------------------------------------------------------------------------------------
def _cost(c):
    return COSTUMES[c][0]


def _short(c):
    return COSTUMES[c][2]


DRESSED = {"ghost": "under a sheet", "skeleton": "in a skeleton suit", "pumpkin": "in a pumpkin head",
           "mummy": "wrapped as a mummy", "scarecrow": "dressed as a scarecrow", "witch": "dressed as a witch",
           "cat": "in a cat mask", "robot": "dressed as a cardboard-box robot", "vampire": "in a vampire cape",
           "paperbag": "with a paper bag over its head", "bunny": "in a bunny suit", "oldmask": "in a rubber old-person mask",
           "spider": "dressed as a spider", "fish": "dressed as a fish", "bush": "dressed as a bush"}


def dressed(c):
    """A child in its costume, as it reads after a name or 'a child': 'dressed as a witch', 'under a sheet'."""
    return DRESSED[c]


def _a(name):
    return ("an " if name[0] in "aeiou" else "a ") + name


def _sib_look(m):
    return SIBLINGS[m["sib"]][1]


WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]


def _n(k):
    return WORDS[k] if 0 <= k < len(WORDS) else str(k)


def _list(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def who_short(a):
    """How a group is spoken of in a line: 'the pumpkin head', 'the two of them', 'the children'."""
    if a["kind"] == "parent":
        return "the tall one"
    ms = [m for m in (a.get("nb") or {}).get("members", []) if not m.get("sib")]
    return "the children" if len(ms) != 1 else "the " + _short(ms[0]["costume"])


PARENT_LOOKS = ("more than twice your height, with a bleached bull's skull for a head: one long sweeping horn and one "
                "broken to a jagged stump, a flat cap hung on the stump, a long waxed coat, a crossed wool shawl, a cowbell "
                "at its belt and a shepherd's crook in its free hand")
PARENT_SEEING = "; the stump of the broken horn glows faintly, and a slow mist comes from it, and from its nostrils"


def parent_looks(seeing):
    return PARENT_LOOKS + (PARENT_SEEING if seeing >= 2 else "")


def beat_lines(nb, seeing=0, a=None):
    """The Parent's moments and the family's beats in plain words (what he would see)."""
    lines = []
    ms = nb.get("members", [])
    for b in nb.get("beats", []):
        k = b["beat"]
        if k == "point":
            kids = [m for m in ms if not m.get("sib")]
            lines.append(f"Now and then it points something out with its crook: {_list(b['at'])}"
                         + ("; the child looks where it points." if len(kids) == 1 else
                            "; the children look where it points." if kids else "."))
        elif k == "count":
            lines.append(f"It taps {'each child' if b['really'] > 1 else 'the child'} on the head, then the empty air "
                         f"beside {'them' if b['really'] > 1 else 'it'}, and holds up {_n(b['says'])} finger{'s' if b['says'] != 1 else ''}"
                         + ("." if b["says"] == b["really"] else f", though there {'are' if b['really'] != 1 else 'is'} "
                            f"{_n(b['really'])}."))
        elif k == "counted":
            lines.append("Then it turns its skull toward the keep, toward you, and holds up one more.")
        elif k == "dawdle":
            lines.append("The child stops and lets go, staring off the road; the tall one walks on a few paces, stops, "
                         "and waits with its big hand held out until the child trots back and takes it.")
        elif k == "straighten":
            lines.append(f"It straightens the child's {_short(ms[b['who']]['costume'])} costume, carefully.")
        elif k == "listen":
            lines.append("Once it stops dead and tilts its skull up, as if listening to something far above.")
        elif k == "mistake":
            lines.append(f"For a moment it takes {b['thing']} by the hand, as if it were one of the children, then lets go.")
        elif k == "breath":
            lines.append("It lowers its great head over the child and lets out one long breath: the mist rolls slowly "
                         "over the wall toward the keep, and the broken horn's stump glows brighter, then fades.")
        elif k == "puppet":
            lines.append("In the low light its shadow on the grass has hands in it, holding it up from above, like a puppet's.")
        elif k == "pocket":
            lines.append(f"Something sticks out of its coat pocket: {b['thing']}, the one that went missing from the keep.")
        elif k == "worn":
            lines.append(f"The {_short(ms[b['who']]['costume'])} is wearing {b['thing']}, the one you gave "
                         f"them, {b['how']}.")
        elif k == "knock":
            lines.append("It began with a knock at the west gate, in a rhythm, like your own hammering; then they came "
                         "round to the wall.")
        elif k == "call":
            lines.append("Then, from somewhere below the mountain, something calls, and they all turn and go at once, "
                         "in the middle of a word.")
    return lines


def scene(a, entry, seeing, ph, history, best=None):
    """What he notices, in plain words (encounters.scene for the Neighbours and their Parent)."""
    nb = a.get("nb") or {}
    ms = nb.get("members", [])
    kids = [m for m in ms if not m.get("sib")]
    sibs = [m for m in ms if m.get("sib")]
    known = ((best or {}).get("neighbours") or {}).get("costumes", {})
    lines = []
    if ph != "here":
        if a["kind"] == "parent":
            return "A cowbell, slow, somewhere along the old road. Whatever it is hasn't come into sight yet."
        if "knock" in [b["beat"] for b in nb.get("beats", [])]:
            return "A knock at the west gate: a rhythm, three and two, like your own hammering. Nobody is there when you look."
        return "Giggling, somewhere out past the south wall; small figures in costumes coming up the old road."
    if a["kind"] == "parent":
        child = kids[0] if kids else None
        if nb["spot"] in ("forest", "lake"):
            lines.append(f"{'At the forest edge' if nb['spot'] == 'forest' else 'By the lake'}, something very tall sits "
                         f"watching the keep, {parent_looks(seeing)}."
                         + (f" Beside it sits a child {dressed(kids[0]['costume'])}." if len(kids) == 1 else
                            f" Beside it sit children in costumes: {_list(_a(_short(m['costume'])) for m in kids)}." if kids else ""))
        else:
            lines.append(f"Out on the old road something very tall is walking by, {parent_looks(seeing)}."
                         + (f" It holds a child in a costume by the hand ({_cost(child['costume'])}), the child's arm raised "
                            "straight up to reach." if child else ""))
            if not a.get("glance"):
                lines.append("It stops on the road and turns to look the keep over, slowly, as if weighing what it's worth.")
        if len(kids) == 1:
            lines.append("The child goes very still whenever the tall one turns its head toward it.")
        elif kids:
            lines.append("The children go very still whenever the tall one turns its head toward them.")
    else:
        out = nb["spot"] in ("forest", "lake")
        where_ = ("at the forest edge, close behind you" if nb["spot"] == "forest" else
                  "on the shore, close behind you" if nb["spot"] == "lake" else "at the low end of your south wall")
        if len(kids) == 1:
            lines.append(f"Someone in a costume stands {where_}, about your height: {_cost(kids[0]['costume'])}.")
        elif kids:
            lines.append(f"{['', '', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight'][min(len(kids), 8)]} figures in "
                         f"costumes stand {where_}, about your height: {_list(_a(_short(m['costume'])) for m in kids)}.")
        if sibs:
            lines.append(f"With them is a taller one, much taller than you, {_sib_look(sibs[0])}; it minds the little ones.")
        if nb.get("parent"):
            lines.append(f"Back on the road stands something very tall, watching them, {parent_looks(seeing)}. "
                         "The children glance back at it now and then, and go still when it moves.")
        if not out and seeing >= 2:
            lines.append("They stand a little wrong, and the costumes hang on them as if on something folded up much longer.")
        knew = [m for m in kids if known.get(m["costume"], {}).get("count")]
        if knew:
            lines.append("You know " + _list(f"the {_short(m['costume'])} ({known[m['costume']]['count']} "
                                              f"time{'s' if known[m['costume']]['count'] != 1 else ''} before)" for m in knew)
                         + (", but the name they give is a new one: " if len(kids) == 1 else
                            ", but the names they give are new ones: ") + _list(m["name"] for m in kids) + ".")
        elif len(kids) == 1:
            lines.append(f"They give their name as {kids[0]['name']}.")
        elif kids:
            lines.append("They give their names as " + _list(m["name"] for m in kids) + ", and call each other by their "
                         "costumes: " + _list(f"'{COSTUMES[m['costume']][1]}'" for m in kids) + ".")
        worn = [m for m in kids if m.get("worn")]
        if worn:
            lines.append(f"The {_short(worn[0]['costume'])} costume is getting worn: frayed, patched, faded.")
        said = nb.get("village_said") or nb.get("village")
        if not (entry or {}).get("count") or nb.get("village_said"):
            lines.append(f"They say they live just down the mountain, in {said}.")
        if nb.get("sack"):
            lines.append(("One of them holds" if len(kids) > 1 else "They hold") + " a sack up over the wall: they want a "
                         "treat from YOU.")
        if nb.get("asks_in"):
            lines.append("They ask, very politely, whether they may come in.")
    for t in nb.get("tells", []):
        lines.append(f"{TELLS[t['tell']][1][0].upper()}{TELLS[t['tell']][1][1:]}.")
    if nb.get("ambient") and nb["ambient"] != "lights":
        lines.append(f"{AMBIENT[nb['ambient']][0].upper()}{AMBIENT[nb['ambient']][1:]}.")
    lines += [x for x in beat_lines(nb, seeing, a) if not x.startswith("Then, from somewhere below")]
    if nb.get("turned"):
        lines.append(TURN_TEXT)
    return " ".join(lines)


def sighting_text(a, seeing=0):
    """The plain fact he'll know when he only saw them (no meeting): for his diary."""
    nb = a.get("nb") or {}
    return scene(a, {}, seeing, "here", []) + (" Then it walked on along the road." if nb.get("spot") == "road" else
                                               " After a long while, it got up and went.")


def options(a, ph):
    """Their own options, added to his usual ones (never instead)."""
    nb = (a or {}).get("nb") or {}
    if ph != "here" or nb.get("turned"):
        return {}
    out = {}
    if nb.get("sack") and not nb.get("treated"):
        out["treat"] = OPTIONS["treat"]
    if nb.get("asks_in") and not nb.get("invited"):
        out["invite"] = OPTIONS["invite"]
    return out


# --- the rules -------------------------------------------------------------------------------------
def _given(how, keep):
    """What he put in the sack: one of his things (object or find), food, a fish he kept, or 'something'."""
    text = " " + re.sub(r"[^a-z' ]+", " ", (how or "").lower()) + " "
    for o in reversed(keep.get("objects") or []):
        words = [w for w in re.findall(r"[a-z]{5,}", o.get("name", "").lower())]
        if words and all(f" {w} " in text for w in words[:2]):
            return {"kind": "object", "name": o["name"]}
    for f in reversed(keep.get("finds") or []):
        words = [w for w in re.findall(r"[a-z]{5,}", f.get("what", "").lower())][:2]
        if words and all(f" {w} " in text for w in words):
            return {"kind": "find", "name": f["what"]}
    food = next((w for w in FOOD if f" {w} " in text), None)
    if food:
        return {"kind": "food", "name": food}
    return {"kind": "thing", "name": "something"}


def _gift(fam, st, rng, sibling=False):
    """A gift by the story's stage (the lantern only from an older sibling, once; the family drawing once, late)."""
    if st >= 4 and not fam["once"].get("drawing") and rng.random() < .2:
        return DRAWING
    if sibling and not fam.get("lantern") and rng.random() < .5:
        return LANTERN
    tiers = GIFT_TIERS[st]
    if not tiers:
        return None
    tier = rng.choice(tiers)
    had = {g.get("what") for g in fam.get("gifts", [])}
    pool = [g for g in GIFTS[tier] if g not in had or g in USED_UP] or GIFTS[tier]
    return rng.choice(pool)


def resolve(a, choice, how, ctx, rng):
    """What comes of what he chose, for the Neighbours and their Parent (encounters.resolve hands them here).
    The usual rules settle the usual choices (their odds, their weakness, his state, out there or not);
    these add the treat, the invitation, the tricks and gifts, catching them in their lie, and the turn."""
    import encounters                                 # (here: encounters imports this module)
    nb = a.setdefault("nb", {})
    st = nb.get("stage", 1)
    step = ctx.get("step", 1)
    away = ctx.get("where") in ("forest", "lake")
    if nb.get("turn") and not away:
        nb["turn"] = None                             # met at the keep after all: no turn here, ever
        nb["tells"] = [x for x in nb.get("tells", []) if x["tell"] != "voice"]
    turned = bool(nb.get("turned"))
    core = dict(ctx, _nb=True, says=None if turned or a["kind"] == "parent" else SAYS, danger=2 if turned else 0)
    if choice == "treat" and not turned and nb.get("sack") and not nb.get("treated"):
        out = _treat(a, how, ctx, rng, st)
    elif choice == "invite" and not turned and nb.get("asks_in") and not nb.get("invited"):
        out = _invite(a, ctx, st)
    else:
        if choice in OPTIONS:
            choice = "offer" if choice == "treat" else "speak"   # (asked for what wasn't on offer: as near as there is)
        out = encounters.resolve(a, choice, how, core, rng)
        out["text"] = (out["text"].replace("In its own time, it goes.", "In their own time, they go off the way they came."
                                           if a["kind"] == "neighbours" and not turned else "In its own time, it goes.")
                       .replace("What it seems to want:", "What they seem to want:" if a["kind"] == "neighbours" and not turned
                                else "What it seems to want:"))
        caught = out.get("used") == "main" and out["result"] == "good" and out.get("strength", 0) >= .5
        if a["kind"] == "neighbours" and caught:      # caught in their lie: they go still, and leave walking backwards
            out["text"] = CAUGHT if not turned else ("It stops. It folds itself back down, gathers up the costume, and goes "
                                                     "back the way it came, walking backwards, its faces still on you.")
            out["said"], out["extra"], out["ends"] = out["text"], [], True
            out["regard"] = 0 if turned else -1
            nb["caught"] = True
        if nb.get("turn") and not turned:            # the moment before the turn
            if out["result"] == "good" and (caught or choice in ("drive_off", "hide")):
                nb["averted"] = True
                if not caught:
                    out["text"] = AVERTED
                    out["said"], out["extra"] = AVERTED, []
                out["ends"] = True
            else:
                nb["turned"] = True
                a["nature"] = "hostile"
                out["text"] = (out["text"] + " " + TURN_TEXT).strip()
                out["extra"] = out.get("extra", []) + [TURN_TEXT]
                out["ends"] = False
                out["turn"] = True
    if out["ends"]:
        _ending(a, out, choice, ctx, rng, st)
    return out


def _blank(choice, result, ctx):
    import encounters
    out = encounters._blank(choice, result, ctx)
    out["dropped"] = None
    return out


def _treat(a, how, ctx, rng, st):
    nb = a["nb"]
    nature = creatures.nature_of(a)
    good = TREAT_GOOD.get(nature, .8)
    roll = rng.random()
    result = "good" if roll < good else "neutral" if roll < good + (1 - good) * .6 else "bad"
    out = _blank("treat", result, ctx)
    given = _given(how, ctx["keep"])
    out["given"] = given
    nb["treated"] = True
    nb["given"] = given
    text = []
    if result == "good":
        text.append("They hold the sack open, and you drop it in. One of them says thank you, very politely, and the "
                    "others say it after, one by one.")
        out["effects"], out["regard"] = {"spirit": 6}, 1
        if given["kind"] == "food":
            text.append(f"Then {VANISH}.")
            nb["ambient"] = nb.get("ambient") or "vanish"
        if rng.random() < TREAT_GIFT[st]:
            g = _gift(family_of(ctx), st, rng, any(m.get("sib") for m in nb.get("members", [])))
            if g:
                out["gift"] = g
                text.append(f"And one of them hands you something back over the wall: {g}.")
    elif result == "neutral":
        text.append("They look into the sack, then at each other, and say nothing.")
        out["effects"] = {"spirit": 1}
    else:
        text.append("They look into the sack. Then they hand it back over the wall, very politely, with your treat still in it.")
        out["effects"], nb["treated"], out["given"], nb["given"] = {"spirit": -2}, True, None, None
    out["ends"] = result != "neutral" and not (nb.get("asks_in") and not nb.get("invited")) or ctx.get("step", 1) >= 2
    out["text"] = " ".join(text)
    out["said"], out["extra"] = text[0], text[1:]
    return out


def _invite(a, ctx, st):
    nb = a["nb"]
    out = _blank("invite", "good", ctx)
    nb["invited"] = True
    a["nature"] = "gentle"                            # invited in, they stay friendly: the keep stays safe, always
    out["effects"], out["regard"] = {"spirit": 5, "inspiration": 4}, 1
    text = ("They climb over the low wall one by one, carefully, and sit in a row by your fire, very straight. They don't "
            "touch anything. They don't warm their hands.")
    out["text"] = out["said"] = text
    out["extra"] = []
    out["ends"] = ctx.get("step", 1) >= 2
    return out


def family_of(ctx):
    return ctx.get("family") or {"once": {}, "gifts": []}


def _ending(a, out, choice, ctx, rng, st):
    """As the meeting ends: a trick or a wrong little gift if they asked and he gave nothing; now and then a gift
    after a good meeting; and what is left after they go (the knock from inside, the bush, the lights)."""
    nb = a["nb"]
    fam = family_of(ctx)
    nature = creatures.nature_of(a)
    if nb.get("turned") or a["kind"] == "parent":
        return
    gave = nb.get("treated") or (choice == "offer" and out["result"] == "good")
    if nb.get("sack") and not gave and not nb.get("invited") and not nb.get("caught"):
        p = TRICK_CHANCE.get(nature, .4) + (TRICK_SENT if choice == "drive_off" else 0)
        if rng.random() < p:
            week = ctx.get("week", [])
            import encounters
            keys = [k for k in TRICKS if k != "loss" or (sum(1 for e in week if e.get("loss")) < encounters.LOSSES_PER_WEEK
                                                         and len(ctx["keep"].get("objects") or []) > 1)]
            key = rng.choice(keys)
            what, fx = TRICKS[key]
            out["trick"] = key
            nb["trick"] = key
            for k, v in fx.items():
                out["effects"][k] = out["effects"].get(k, 0) + v
            if key == "loss":
                obj = encounters._takeable(ctx["keep"], rng)
                if obj:
                    out["taken_object"] = obj
                    out["loss"] = {"name": obj["name"], "by": "neighbours"}
                    what = f"{obj['name']} gone from its place"
            out["text"] = (out["text"] + f" After they've gone you find {what}.").strip()
            out["extra"] = out.get("extra", []) + [f"After they've gone you find {what}."]
            if nb.get("may_knock"):
                nb["knock_inside"] = True             # (that night, after he locks up: harmless; told then)
        elif rng.random() < WRONG_GIFT:
            g = rng.choice(WRONG + (GIFTS["strange"] + GIFTS["unsettling"] if st >= 3 else []))
            out["gift"], nb["left"] = g, g
            out["text"] = (out["text"] + f" When they've gone, there is something left on the wall: {g}.").strip()
            out["extra"] = out.get("extra", []) + [f"When they've gone, there is something left on the wall: {g}."]
    elif out["result"] == "good" and not out.get("gift") and choice in ("speak", "approach", "watch", "offer", "invite") \
            and rng.random() < GIFT_CHANCE[st]:
        g = _gift(fam, st, rng, any(m.get("sib") for m in nb.get("members", [])))
        if g:
            out["gift"] = g
            out["text"] = (out["text"] + f" One of them leaves you something: {g}.").strip()
            out["extra"] = out.get("extra", []) + [f"One of them leaves you something: {g}."]
    if out.get("gift"):
        nb["gift"] = out["gift"]
    if any(b["beat"] == "call" for b in nb.get("beats", [])):
        line = ("Then, from somewhere below the mountain, something calls, and they all turn and go at once, in the "
                "middle of a word.")
        out["text"] = (out["text"] + " " + line).strip()
        out["extra"] = out.get("extra", []) + [line]


def apply(out, a, needs, body, keep, now):
    """Their part of making an outcome so (after encounters.apply): what he gave goes from his things, and the
    gifts that do something do it (logs onto the pile, a cooked fish eaten)."""
    import life
    import outdoors
    does = DOES.get(out.get("gift"))
    if does and does[0] == "need":
        life.change(needs, does[1], keep)
    elif does and does[0] == "wood" and outdoors.is_open():
        w = outdoors.settle_pile(keep, now)
        w["logs"] = round(min(outdoors.pile_most(keep), w["logs"] + does[1]), 2)
    g = out.get("given")
    if g and g["kind"] == "object":
        obj = next((o for o in keep.get("objects") or [] if o.get("name") == g["name"]), None)
        if obj:
            keep["objects"].remove(obj)
    elif g and g["kind"] == "find":
        f = next((f for f in keep.get("finds") or [] if f.get("what") == g["name"]), None)
        if f:
            keep["finds"].remove(f)


# --- after a visit ----------------------------------------------------------------------------------
def witnessed(state, best, a):
    """A visit that has ended (seen, met or glimpsed): the family's story moves on, costumes wear, the pumpkin
    grins wider, names, tells and beats are remembered (cooldowns, once-ever), what he gave is kept. He knows
    each regular by its costume (best["neighbours"]). No seeing points: they are regulars, not uncanny visitors
    (the tells he notices go into his bestiary entry instead)."""
    fam = family(state)
    nb = a.get("nb") or {}
    start = a["start"]
    fam["seen"] += 1
    rng = random.Random(a["id"])
    seen = best.setdefault("neighbours", {"costumes": {}})
    seen.setdefault("costumes", {})
    for m in nb.get("members", []):
        cs = costume_state(fam, m["costume"])
        cs["visits"] = cs.get("visits", 0) + 1
        cs["wear"] = round(min(1.0, cs.get("wear", 0.0) + rng.uniform(*WEAR_STEP)), 3)
        cs["names"] = (cs.get("names", []) + [m["name"]])[-4:]
        if not m.get("sib") and not m.get("not_them"):
            k = seen["costumes"].setdefault(m["costume"], {})
            k["count"] = k.get("count", 0) + 1
            k["last"] = start
    for t in nb.get("tells", []):
        fam["tells"][t["tell"]] = start
        fam["last_tell"] = t["tell"]
    for b in nb.get("beats", []):
        fam["beats"][b["beat"]] = start
        if b["beat"] == "worn":
            for g in fam.get("given", []):
                if g.get("name") == b.get("thing"):
                    g["worn"] = start
    if nb.get("knock_inside") and not fam["once"].get("knock_inside"):
        fam["once"]["knock_inside"] = start
        fam["later"].append({"at": _iso(_parse(a["end"]) + dt.timedelta(hours=3)),
                             "text": "Late that night, after you had barred the gate, there was a knock on it: from the "
                                     "INSIDE, the courtyard side. When you looked, there was nothing there."})
    if nb.get("gift") == DRAWING:
        fam["once"]["drawing"] = start
    if nb.get("gift") == LANTERN:
        fam["lantern"] = start
    if nb.get("gift"):
        fam["gifts"] = (fam["gifts"] + [{"what": nb["gift"], "at": start}])[-30:]
    if nb.get("given") and nb["given"].get("kind") in ("object", "find", "food", "thing"):
        fam["given"] = (fam["given"] + [{**nb["given"], "at": start}])[-12:]
    if nb.get("trick"):
        fam["counts"]["tricks"] = fam["counts"].get("tricks", 0) + 1
    if nb.get("turned"):
        who = nb["members"][nb["turn"]["who"]] if nb.get("turn") else {}
        fam["turns"] = (fam["turns"] + [{"at": start, "costume": who.get("costume"), "sib": who.get("sib")}])[-10:]
    for flag in ("invited", "caught", "averted"):
        if nb.get(flag):
            fam["counts"][flag] = fam["counts"].get(flag, 0) + 1
    if nb.get("ambient") == "lights":
        fam["later"].append({"at": _iso(_parse(a["end"]) + dt.timedelta(minutes=50)), "text": AMBIENT["lights"][0].upper()
                             + AMBIENT["lights"][1:] + "."})
    if any(b["beat"] == "bush_left" for b in nb.get("beats", [])):
        fam["later"].append({"at": _iso(_parse(a["end"]) + dt.timedelta(hours=10)),
                             "text": "The bush they came with stayed behind by the wall when the others left. By morning it was gone."})
    if any(b["beat"] == "grass" for b in nb.get("beats", [])):
        fam["later"].append({"at": _iso(_parse(a["end"]) + dt.timedelta(minutes=20)),
                             "text": "Where they had been, the grass is flattened in a circle, far too big for how many came."})
    entry = best["kinds"].setdefault(a["kind"], {})
    entry.setdefault("first", start)
    entry["count"] = entry.get("count", 0) + 1
    entry["last"] = start
    if a.get("seen", True):                          # what he noticed goes into his bestiary (corrected as he learns)
        for t in nb.get("tells", []):
            line = TELLS[t["tell"]][1]
            if line not in entry.setdefault("tells", []):
                entry["tells"] = (entry["tells"] + [line])[-6:]
        if nb.get("turned") and "under the costume, something long and pale was folded up" not in entry.get("tells", []):
            entry["tells"] = (entry.get("tells", []) + ["under the costume, something long and pale was folded up"])[-6:]


def later_news(state, now):
    """What happened after they left that he only finds out now (the knock from inside, the bush gone, the
    lights down the mountain, the circle of grass): [{time, kind, text}], taken off the list."""
    fam = state.get("neighbours") or {}
    due, keep = [], []
    for x in fam.get("later", []):
        (due if _parse(x["at"]) and _parse(x["at"]) <= now else keep).append(x)
    if due:
        fam["later"] = keep
    return [{"time": x["at"], "kind": "neighbours", "text": x["text"]} for x in due]


def known_line(best, kind):
    """What he knows of them besides his note: who he has seen most (by costume)."""
    if kind != "neighbours":
        return ""
    cs = ((best or {}).get("neighbours") or {}).get("costumes", {})
    if not cs:
        return ""
    top = sorted(cs.items(), key=lambda kv: -kv[1].get("count", 0))[:5]
    return ("The ones you have seen most, by their costumes (their names change every time): "
            + _list(f"the {_short(c)} ({v.get('count', 0)})" for c, v in top) + ".")


CORRECT = (" If anything today doesn't fit what you wrote before, correct it: write what you now believe about them, "
           "plainly, from what you saw.")


# --- their minds -------------------------------------------------------------------------------------
STANDS = {"wall": "You stand outside the knight's keep, at the west end of its low south wall.",
          "wide": "You stand outside the knight's keep, along the low stretch of its south wall, or a little way back from it.",
          "road": "You are on the old road that runs past the south side of the knight's keep.",
          "lake": "You are by the lake, a walk from the knight's keep, where he fishes.",
          "forest": "You are at the edge of the forest, west of the knight's keep, where he fells trees."}


def mind_who(a):
    """Who they are, for their own mind (minds._who). The children speak; the Parent never does."""
    nb = a.get("nb") or {}
    ms = nb.get("members", [])
    where = STANDS.get(nb.get("spot"), "")
    if a["kind"] == "parent":
        kids = [m for m in ms if not m.get("sib")]
        lines = [f"You are something very tall: {PARENT_LOOKS}.",
                 "The children in costumes call you their Parent. Nobody asked you whether you were; it was decided for you, "
                 "from far above, and you do it as well as you can, a little wrong: you count them, hold their hands at the "
                 "wrong height, wait for the slow ones, straighten their costumes.",
                 "You never talk: no words, ever. Only slow breaths that come out as mist. You never hurry, and you never "
                 "come to the wall. You look at far things side-on, with one eye; at near things, face-on.",
                 "You are curious about the keep and the knight in it, the way a grown-up looks a house over and weighs its worth."]
        if kids:
            lines.append(f"With you: a child in {_cost(kids[0]['costume'])}" + (" and others" if len(kids) > 1 else "") + ".")
        if where:
            lines.append(where)
        lines.append(f"Your nature: {creatures.nature_of(a)}. This time you came: {a.get('drive', '')}.")
        lines.append("You cannot talk.")
        return "\n".join(lines)
    if nb.get("turned"):
        who = ms[nb["turn"]["who"]] if nb.get("turn") else {}
        return "\n".join([
            "You were one of the Neighbours, in a costume, and now you have stopped pretending: the costume is flung off "
            f"({_cost(who.get('costume', 'ghost'))}), and you are unfolded: long, pale and thin, wide and low on long arms, a "
            "bowed spine, your head hung low on a long neck, faces pressed up under your skin. You rear up when you stop.",
            *([where] if where else []),
            "Your nature now: hostile. You come on slowly, as if through water. You do not speak. Peril, never gore.",
            "You cannot talk."])
    kids = [m for m in ms if not m.get("sib")]
    sib = next((m for m in ms if m.get("sib")), None)
    lines = [("You are one of the Neighbours: " if len(ms) == 1 else
              f"You are {['', '', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'][min(len(ms), 9)]} of the "
              "Neighbours, together: ")
             + _list(f"{m['name']}, {dressed(m['costume'])}" if not m.get("sib") else
                     f"{m['name']}, an older one, far taller than the knight, {_sib_look(m)}" for m in ms) + ".",
             "You look like children in Halloween costumes, about the knight's height. You are not children, and you never "
             "say so or show it. You have done this countless times, to other people in other worlds.",
             f"You say you live just down the mountain, in {nb.get('village_said') or nb.get('village', 'the village')}. That "
             "is a lie, and you never admit it.",
             "Your names this visit are the ones above. Last time you had other names; if he uses an old one, you don't know it. "
             "You call each other by your costumes (" + _list(f"'{COSTUMES[m['costume']][1]}'" for m in ms) + "), never by name.",
             "You are polite, a little too polite."]
    if sib:
        lines.append(f"{sib['name']} minds the little ones: it pulls a younger one back by the collar if it goes too far.")
    if nb.get("parent"):
        lines.append("Your Parent stands back on the road. When it moves, you go still.")
    if where:
        lines.append(where)
    if nb.get("spot") in ("wall", "wide"):
        lines.append("You stay outside his wall: you never climb over it or come in at the gate unless he invites you in.")
    if nb.get("sack"):
        lines.append("You hold a sack over the wall and ask the knight for a treat (the other way round from what he'd expect).")
    if nb.get("asks_in"):
        lines.append("You ask, politely, to be invited in.")
    for t in nb.get("tells", []):
        if t["tell"] == "unison":
            lines.append("Whatever you say aloud, you all say together, the same words at the same moment, in one voice.")
        elif t["tell"] == "village":
            lines.append(f"If anyone asks where you live, today it is {nb.get('village_said')}.")
        elif t["tell"] == "late":
            lines.append("One of you laughs a beat after the others, at nothing.")
        elif t["tell"] == "still":
            lines.append("At one point you all go completely still, for far too long.")
    peoples = next((b.get("who") for b in nb.get("beats", []) if b["beat"] == "peoples"), None)
    if peoples:
        lines.append(f"You mention, as if it were nothing, people he hasn't met yet: {_list(peoples)}.")
    lines.append(f"Your nature this time: {creatures.nature_of(a)}. This time you came: {a.get('drive', '')}.")
    lines.append("You care for: treats, sweets, small made things, games, stories. You never eat what you're given where "
                 "he can see it go down.")
    lines.append("You can talk, in your own manner; you need not. Only one of you speaks in a line: say which one in what "
                 "you do (by costume: 'the sheet ghost says'), and put only its words in says, with no name or label in front "
                 "of them" + (" (or, when you all speak together, the words you all say)." if any(t["tell"] == "unison" for t in nb.get("tells", [])) else "."))
    return "\n".join(lines)


UNMET_PEOPLES = {"tidekin": "the people of the lake reeds", "burrow": "the people under the plain",
                 "kite": "the people of the wind"}


def unmet_peoples(state):
    met = {creatures.KINDS[a["kind"]].get("arc") for a in state.get("appearances", []) if a.get("seen") and a.get("met")
           and creatures.KINDS.get(a["kind"], {}).get("arc")}
    for name, arc in (state.get("arcs") or {}).items():
        if arc.get("met"):
            met.add(name)
    return [v for k, v in UNMET_PEOPLES.items() if k not in met]


QUIET = ("The children in costumes are about today, the ones who say they live down the mountain. You don't joke about "
         "them, or near them: your bells go quiet when they look your way.")


def about(state, now):
    return any(is_nb(a) for a in creatures.current(state, now, ahead_minutes=0))


# --- what the page reads ------------------------------------------------------------------------------
def has_lantern(fam, keep):
    """The sibling's lantern: in its light their true shadows show (while he still has it)."""
    finds = (keep or {}).get("finds")
    if finds is not None:
        return any(f.get("what") == LANTERN for f in finds)
    return bool(fam.get("lantern"))


def traces(state, now):
    """The mess a trick leaves, for the page to draw for a few hours after they have gone."""
    out = []
    for a in state.get("appearances", []):
        nb = a.get("nb") or {}
        end = _parse(a.get("end"))
        if nb.get("trick") in DRAWN_TRICKS and not a.get("cancelled") and end and end <= now < end + dt.timedelta(hours=TRICK_HOURS):
            out.append({"kind": "trick", "id": a["id"], "since": a["end"], "trick": nb["trick"], "hours": TRICK_HOURS})
    return out


def export(state, now, keep=None):
    """For the keep page: whether they come soon (animals stare at the woodline the day before), and each
    costume's wear and the pumpkin's grin (also in each visit's members); whether he has the lantern."""
    fam = state.get("neighbours") or {}
    soon = any(is_nb(a) and not a.get("cancelled") and now < _parse(a["start"]) <= now + dt.timedelta(hours=30)
               for a in state.get("appearances", []))
    return {"soon": soon, "stage": stage(fam) if fam else 1, **({"lantern": True} if has_lantern(fam, keep) else {}),
            "costumes": {c: {"wear": round(v.get("wear", 0), 2), **({"grin": round(min(1.0, v.get("visits", 0) * GRIN_STEP), 2)}
                                                                      if c == "pumpkin" else {})}
                         for c, v in (fam.get("costumes") or {}).items()}}
