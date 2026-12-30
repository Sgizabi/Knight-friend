"""The six callers: beings who come by day, one at a time, because of a child's drawing (keeper, 12-24).

Each of them has a child that draws Rooken. It has come to see who he is: it stops outside the low wall, holds
the drawing out in both hands, and looks from the drawing to him. None of them means him any harm, ever. If he
is uneasy they go further off and make themselves small. They never say how the child knows of him, and nothing
he is told explains it (minds never hears of it either, so it can't slip).

HOW A VISIT GOES. Fair rules here, like the Neighbours; a lane of their own, so they never take a wild being's
day. He has one option besides his usual ones: go and look at the drawing (OPTIONS).

WHAT IS REMEMBERED, and what it does (state["kin"][kind], in creatures.json). Only what happened, never what was
said: whether he looked, whether he sent it off, what it left him, what he gave it, which drawings it brought.
Ordinary rules read that before the next visit (manner): sent off or hidden from, it stops further away and makes
itself small; a few good visits, and it comes straight to its usual place with the paper already out. It never
leaves the same thing twice while there is anything else, and never brings the same drawing.

THE DRAWING is put together from parts (draw): what he is doing, where, what the child got wrong (each kind of
child gets wrong what is true of its own family), what else is in it. The page paints the same parts.

THE VOICES. Two of them never speak (SILENT). The other four say a few words now and then, through the beings'
shared allowance (minds.kin_line): what they are given is the facts above, something real to notice (notices) and
one thing on their mind (TOPICS, each a while apart). Code, not the model, then does two things: gives the words
their own way of being said (voice), and keeps each kind from saying what it has said lately (too_close). If a
second try is still too close, it says nothing. No brain and no allowance left: it says nothing, and the visit is
otherwise the same.
"""

import datetime as dt
import random
import re
from difflib import SequenceMatcher

import creatures
import neighbours
import weather

LANE = "kin"
KINDS = ("kinhair", "kintrio", "kinwax", "kincoil", "kinpit", "kinblade")
SILENT = {"kincoil", "kinblade"}

CHANCE = .2                       # a visit on a day that could have one: about forty a year, all six together
GAP_DAYS = 3                      # between any two of them
OWN_DAYS = 24                     # before the same one comes again; a third longer if it was sent off
HOURS = range(9, 16)              # by day only (their start hours)
KEPT_DRAWINGS, KEPT_SAID, KEPT_GIFTS, KEPT_TOPICS = 24, 30, 30, 8
GIFT_CHANCE = .5

OPTIONS = {"look": "go to the wall and look at the paper it is holding out"}

# --- the drawing -------------------------------------------------------------------------------------
DOING = {"stand": "standing up very straight", "wave": "waving", "fish": "fishing", "log": "carrying a log",
         "read": "reading a book", "mug": "holding a mug with steam coming off it", "flower": "holding a flower",
         "work": "mending a wall with a hammer"}
PLACE = {"keep": "in front of the keep", "tree": "under a tree", "lake": "beside a lake", "hill": "on top of a round hill",
         "rain": "in the rain", "road": "on a long road"}
EXTRA = {"sun": "There is a sun with far too many rays", "birds": "There are three birds", "heart": "There is a heart in one corner",
         "flowers": "There are flowers as high as his knees", "child": "Next to him, very small, is whoever drew it",
         "name": "Along the bottom is a word that is nearly his name: ROKEN", "cat": "There is an animal that might be a cat",
         "": ""}
WRONG = {   # what each child gets wrong is what is ordinary at home
    "kinhair": {"hairy": "a great deal of hair coming out of the armour", "short": "legs that are much too short",
                "curtain": "hair where the face should be", "half": "only one arm, as if there hadn't been time for the other"},
    "kintrio": {"three": "three heads", "arms": "four arms", "twice": "a second one of him, nearly the same, just behind",
                "tall": "a head higher than the keep"},
    "kinwax": {"drip": "drips running off him all the way down", "flame": "a small flame on his helm where the plume goes",
               "puddle": "no feet, only a puddle he is standing in", "lean": "a lean to one side, like a candle left in the sun"},
    "kincoil": {"neck": "a neck as long as the rest of him", "legs": "legs like stilts", "rings": "rings drawn round him from top to bottom",
                "curl": "a plume that curls over and over like a fern"},
    "kinpit": {"hole": "a round hole right through the middle of him", "wide": "a body as wide as it is tall",
               "moss": "green growing all over him", "face": "a round hole where the front of the helm should be"},
    "kinblade": {"flat": "a body as wide and flat as a tablecloth", "nolegs": "no legs at all", "wet": "water dripping off him into a pool",
                 "feelers": "two long feelers coming out of the helm"},
}


def draw(kind, mem, rng):
    """A new drawing: parts no child of this kind has put together before (as far back as is kept), and never the
    same mistake twice running, nor him doing the same thing."""
    had = mem.get("drawings", [])
    last = had[-1] if had else {}
    tried = {drawing_key(d) for d in had}
    d = None
    for _ in range(40):
        doing = rng.choice([k for k in DOING if k != last.get("doing")])
        place = "lake" if doing == "fish" else "keep" if doing == "work" else rng.choice([k for k in PLACE if k != last.get("place")])
        d = {"doing": doing, "place": place, "wrong": rng.choice([k for k in WRONG[kind] if k != last.get("wrong")]),
             "extra": rng.choice([k for k in EXTRA if k != last.get("extra") and not (k == "sun" and place == "rain")]),
             "seed": rng.randint(1, 9999)}
        if drawing_key(d) not in tried:
            break
    d["skill"] = round(min(1.0, .1 + .11 * len(had)), 2)   # (the child gets steadier: the page draws with a surer hand)
    return d


def drawing_key(d):
    return tuple(d.get(k, "") for k in ("doing", "place", "wrong", "extra"))


def drawing_text(kind, d):
    """The drawing in plain words, for him."""
    extra = EXTRA.get(d.get("extra", ""), "")
    about = f"Whoever drew it has given him {WRONG[kind][d['wrong']]}." + (f" {extra}." if extra else "")
    for his, your in ((r"\bhe is\b", "you are"), (r"\bhim\b", "you"), (r"\bhis\b", "your")):
        about = re.sub(his, your, about)
    return f"a child's drawing of you, {DOING[d['doing']]} {PLACE[d['place']]}. {about}"


# --- what each of them leaves (small things, each its own) -----------------------------------------------
GIFTS = {
    "kinhair": ["a small brass bell with a long hair tied round it", "a spoon worn thin at one side", "a yellow pencil, bitten at the end",
                "half a comb made of horn", "a blue-green eggshell, empty and whole", "a key that is too small for any lock here",
                "a twist of red wool", "a wooden whistle that only breathes"],
    "kintrio": ["a dark red button", "a dented thimble", "a pair of odd dice", "a bead with eight sides", "a chess piece, a knight, with its ear gone",
                "a coin with a head on both sides", "a bent hatpin", "two halves of two different walnuts"],
    "kinwax": ["a stub of pale candle in a wooden dish", "a seal pressed with a small thumb", "a lump of beeswax that smells of summer",
               "a wax bird, a little melted on one side", "a brass snuffer, the size of a thimble", "a wick, plaited very neatly",
               "a wax pear with the stalk still in"],
    "kincoil": ["a green fern frond, still rolled up", "a ring of plaited grass", "a snail shell as wide as a cup", "a long seed pod that rattles",
                "a smooth hoop of willow", "a spiral of birch bark", "a stone with rings all through it"],
    "kinpit": ["a cushion of moss with white flowers in it", "an acorn that has just split", "a round stone with a hole through it",
               "a small brown mushroom, dried hard", "a piece of root shaped like a hand", "a clod with a snowdrop in it", "a hazel twig in bud"],
    "kinblade": ["a grey stone ring, worn smooth by water", "a shell that is still wet", "a piece of green glass with no sharp edges",
                 "a black, square egg case with a horn at each corner", "a bit of driftwood like a boat", "a white pebble with one line round it",
                 "a sprig of red weed, pressed flat"],
}

# --- what he sees ------------------------------------------------------------------------------------------
COMES = {   # how it comes to the wall, by how things stand between them
    "shy": ["It stops a long way off first, and only comes nearer when nothing happens.",
            "It comes a few steps, waits, and comes a few steps more, until it is on the grass outside the low wall."],
    "careful": ["It stops well short of where it stood last time, and has made itself as small as it can.",
                "It keeps a long way back from the wall this time, low to the ground, and waits to see how you take it."],
    "usual": ["It comes over the grass and stops outside the low wall.",
              "It stops on the grass outside the wall, a little closer than a stranger would."],
    "known": ["It comes straight over the grass to where it always stands, outside the low wall.",
              "It goes to its usual place outside the wall without stopping on the way.",
              "It is quicker over the grass than it used to be, and stops where the last visit left the grass flat.",
              "It stops outside the low wall, closer than it once dared.",
              "It has come round by the road this time, and stops outside the wall as if it had never been away."],
}
HOLDS = {"shy": "It has a folded paper held against itself.", "careful": "It has a folded paper, and holds it low.",
         "usual": "It unfolds a paper and holds it out toward you: a drawing, though you can't make it out from where you are.",
         "known": "It already has the paper open and held out to you: another drawing."}

LOOKED = {   # as he looks at the drawing: what each does
    "kinhair": ["It leans round the paper to see you, then goes back behind it.", "The hair parts a little, and a pale face looks from the paper to you.",
                "It turns the paper the right way up. It had been holding it upside down."],
    "kintrio": ["Four of the heads look at the paper and four look at you. Then they change over.", "One head nods. The one beside it shakes itself.",
                "All eight heads tip to the same side, and then, one by one, back."],
    "kinwax": ["It holds the paper well away from its own flame.", "The flame in it burns a little taller while you look.",
               "A drop of wax falls on the corner of the paper, and it moves the paper, too late."],
    "kincoil": ["Its neck lets itself out, ring by ring, until the end of it hangs over the top of the paper, pointing at you.",
                "The end of its neck goes from the paper to you, and back, and back again.", "It holds the paper up beside you, at arm's length, as if to match the two."],
    "kinpit": ["It sits down, carefully, so that the paper is level with you. The ground gives a little.",
               "Wind goes through the hole in it, one low note, and stops.", "It holds the paper by the very edges, in hands that could lift a cart."],
    "kinblade": ["It holds the paper as far from its own wet as its feelers will reach.", "Its edges stir, all the way round, slowly, the way they would in water.",
                 "It tips itself to one side to see you, then to the other."],
}
SMALL = {   # when he is uneasy
    "kinhair": "It says nothing, sinks down into its own hair until it is a heap on the grass, and shuffles back.",
    "kintrio": "All eight heads duck at once. It folds its long legs and backs away, crouching.",
    "kinwax": "It settles lower, its flame no bigger than a seed, and slides backward over the grass.",
    "kincoil": "Its neck rolls up tight. It bends its knees and goes backward, a step at a time.",
    "kinpit": "It crouches as low as a thing that size can, and backs off, watching where it puts its feet.",
    "kinblade": "It folds itself round itself, twice, and draws away until it is no wider than a post.",
}
GOES = {
    "kinhair": ["Then it hurries away over the grass, stops, comes back three steps to look at you again, and goes.",
                "Then it remembers something, all at once, and hurries off, shedding a pencil and going back for it.",
                "Then it goes, quickly, the wrong way, and then the right way."],
    "kintrio": ["Then it goes. Seven of the heads look where it is going, and one looks back.", "Then it goes, after some disagreement about when.",
                "Then it goes, long slow steps, the heads already talking among themselves."],
    "kinwax": ["Then it goes, very slowly, leaving drips on the grass.", "Then it turns, which takes a while, and goes; you can see its light for a long way.",
               "Then it goes. The grass where it stood is warm."],
    "kincoil": ["Then it goes. Halfway off, its neck unrolls high above it to look back once.", "Then it folds the paper twice, very exactly, and goes, a long slow step at a time.",
                "Then it goes, its neck rolling itself up again as it walks."],
    "kinpit": ["Then it gets up and goes, and for a while you can see the sky through it.", "Then it goes, and you feel each step a moment after you see it.",
               "Then it goes, stopping once to walk round something small in the grass."],
    "kinblade": ["Then it goes, its hem hissing over the grass, wet behind it.", "Then it draws itself together and goes, narrow as a post from behind.",
                 "Then it goes, its edges stirring as it does, as if there were a current."],
}
HEARS = {   # he speaks, and it takes it in (the words, if any, are added after)
    "kinhair": ["It stops fidgeting to listen.", "It leans toward your voice."], "kintrio": ["The heads turn to you, not all at once.", "Two of the heads begin to answer, and wait for each other."],
    "kinwax": ["Its flame leans toward your voice.", "It is a long time before it does anything at all."],
    "kincoil": ["It has no mouth that you can see. It holds quite still until you have finished.", "It cannot answer. The end of its neck dips, once."],
    "kinpit": ["Your voice goes into the hole in it and comes out a little lower.", "It bends down to hear."],
    "kinblade": ["It cannot answer. It lets its edges fall open, and stays so until you have finished.", "It has no words. Both feelers lift a little."],
}
TAKES = {
    "kinhair": "It takes it with great care, and puts it somewhere in its hair.", "kintrio": "It takes it. Every one of the heads has a look at it.",
    "kinwax": "It takes it in both hands, and keeps it away from the flame.", "kincoil": "It takes it in the tips of its fingers, and looks at it from all sides.",
    "kinpit": "It takes it between two fingers, as if it might break, and sets it down among the moss on its shoulder.",
    "kinblade": "A feeler curls round it and draws it in.",
}
WATCHED = {"kinhair": "It sees you watching, and holds the paper higher.", "kintrio": "One of the heads has seen you watching. It tells the others, and they all look.",
           "kinwax": "It sees you, and lifts the paper a little, and waits.", "kincoil": "It turns the front of itself to where you are, and lifts the paper high.",
           "kinpit": "It sees you, and keeps very still, so as not to be worse than it is.", "kinblade": "It turns until it is facing you, and spreads the paper out."}


# --- the state ---------------------------------------------------------------------------------------------
def _iso(t):
    return t.replace(microsecond=0).isoformat()


_parse = creatures._parse


def is_kin(a):
    return creatures.KINDS.get((a or {}).get("kind"), {}).get("lane") == LANE


def memory(state, kind):
    """What this one keeps of him (made on first use)."""
    m = state.setdefault("kin", {}).setdefault(kind, {})
    for k, v in (("visits", 0), ("met", 0), ("trust", 0), ("drawings", []), ("gifts", []), ("given", []), ("topics", []), ("said", [])):
        m.setdefault(k, list(v) if isinstance(v, list) else v)
    return m


def manner(mem):
    """How it comes this time, from how it went before."""
    if mem["trust"] < 0:
        return "careful"
    if not mem["met"]:
        return "shy"
    return "known" if mem["met"] >= 3 and mem["trust"] >= 2 else "usual"


# --- planning ------------------------------------------------------------------------------------------------
def _free(state, kind, t):
    """Not too soon after any of them, nor after this one's own last visit (planned or past)."""
    own = OWN_DAYS * (4 / 3 if memory(state, kind)["trust"] < 0 else 1)
    last = _parse(memory(state, kind).get("last"))
    if last and abs((t - last).total_seconds()) < own * 86400:
        return False
    for a in state.get("appearances", []):
        s = _parse(a.get("start"))
        if is_kin(a) and s and not a.get("cancelled"):
            if abs((t - s).total_seconds()) < (own if a["kind"] == kind else GAP_DAYS) * 86400:
                return False
    return True


def plan_day(state, day, sched, rng=None):
    """One of them on this keeper's day, or None. Planned last, so it takes only room nobody else has."""
    kinds = [k for k in KINDS if creatures.released(k)]
    if not kinds:
        return None
    rng = rng or random.Random(day.toordinal() * 37 + 11)
    if rng.random() >= CHANCE or neighbours._peoples_day(state, day):
        return None
    start = creatures._day_start(day)
    kinds = [k for k in kinds if _free(state, k, start + dt.timedelta(hours=12))]
    if not kinds:
        return None
    since = {k: _parse(memory(state, k).get("last")) for k in kinds}   # (whoever has been away longest is likeliest)
    kind = rng.choices(kinds, [min(120, (start - since[k]).days) if since[k] else 90 for k in kinds])[0]
    for _ in range(8):
        t = start + dt.timedelta(hours=rng.choice(HOURS))
        if creatures._possible(kind, t, sched) and not neighbours._busy(state, t, 50 + creatures.KINDS[kind]["minutes"][1]):
            return make(state, kind, day, t, rng)
    return None


def make(state, kind, day, t, rng):
    mem = memory(state, kind)
    a = creatures._appearance(kind, day, t, rng, state)
    a["variant"].update(size=1, hue=0, mark="")       # (each is one being, always the same one)
    a["temper"], a["nature"] = "calm", "gentle"
    d = draw(kind, mem, rng)
    given = [x["what"] for x in mem["gifts"]]
    left = [g for g in GIFTS[kind] if g not in given] or [g for g in GIFTS[kind] if g not in given[-4:]]   # (never the last few again)
    a["kin"] = {"visit": mem["visits"] + 1, "manner": manner(mem), "drawing": d,
                "gift": rng.choice(left), "did": {}}
    mem["drawings"] = (mem["drawings"] + [d])[-KEPT_DRAWINGS:]
    return a


# --- as the meeting opens -------------------------------------------------------------------------------------
def prepare(a, state, keep, sched, now):
    """What is true at the moment of meeting, for its voice: gathered now, not when the visit was planned."""
    kin, mem = a["kin"], memory(state, a["kind"])
    kin["manner"], kin["known"] = manner(mem), mem["met"] > 0
    if a["kind"] in SILENT:
        return
    rng = random.Random(a["id"] + ":mind")
    pool = [i for i in range(len(TOPICS[a["kind"]])) if i not in mem["topics"]] or list(range(len(TOPICS[a["kind"]])))
    kin["topic"] = rng.choice(pool)
    found = notices(mem, keep, state, sched, now)
    kin["notices"] = rng.sample(found, min(2, len(found)))
    kin["facts"] = facts(mem, keep, now)
    kin["hush"] = rng.random() < .15                 # (some visits, it speaks only if he speaks to it)


def _ago(t, now):
    days = (now - t).total_seconds() / 86400
    return "a few weeks ago" if days < 45 else "about two months ago" if days < 75 else "months ago"


def still_has(keep, what):
    return any(f.get("what") == what for f in (keep or {}).get("finds") or [])


def facts(mem, keep, now):
    """What happened between them, plainly: never anything either of them said."""
    last = mem.get("before")
    if not mem["met"] or not last:
        return ["You have never met him before."]
    t = _parse(last.get("at"))
    out = [f"You have met him {mem['met']} time{'s' if mem['met'] > 1 else ''} before" + (f", the last time {_ago(t, now)}" if t else "") + "."]
    if last.get("sent"):
        out.append("Last time he sent you off, and you went.")
    elif last.get("hid"):
        out.append("Last time he kept indoors, and you went away again.")
    elif last.get("looked"):
        out.append("Last time he came to the wall and looked at the drawing.")
    if last.get("gave"):
        out.append(f"Last time he gave you {last['gave']}.")
    if last.get("gift"):
        out.append(f"Last time you left him {last['gift']}" + (", and he still has it." if still_has(keep, last["gift"]) else "."))
    return out


def notices(mem, keep, state, sched, now):
    """Real things to notice from outside the wall: what is different since it was last here, and today's sky."""
    out, last = [], _parse(mem.get("last"))
    if last:
        for b in (keep or {}).get("buildings") or []:
            done = _parse(b.get("finished"))
            if done and done > last and b.get("name"):
                out.append(f"since you last came he has built {b['name']}")
        for p in creatures.places(state, now):
            if _parse(p["since"]) and _parse(p["since"]) > last and not p["leaving"]:
                out.append({"village": "there are little reed huts out on the lake that were not there last time",
                            "hollow": "somebody has dug a hollow out on the plain since you last came"}[p["kind"]])
    sky = (weather.at(sched, now) or {}).get("kind", "") if sched else ""
    said = {"snow": "it is snowing", "fog": "there is fog, and you could hardly find the place", "wind": "the wind keeps taking hold of the paper",
            "clear": "the sun is out, and the drawing shows up well", "cloudy": "the sky is all one grey",
            "still": "there is no wind at all today", "frost": "there is frost on the wall"}.get(sky)
    if said:
        out.append(said)
    month = weather.keeper_time(now).month
    out.append({12: "it is deep winter", 1: "it is deep winter", 2: "the winter is nearly over", 3: "it is early spring", 4: "it is spring",
                5: "it is late spring", 6: "it is early summer", 7: "it is high summer", 8: "it is late summer", 9: "it is early autumn",
                10: "it is autumn", 11: "it is late autumn"}[month])
    return out


def scene(a, ph, history):
    """What he notices, in plain words."""
    import beings
    c, kin = beings.CHARACTERS[a["kind"]], a.get("kin") or {}
    lines = [] if history else [f"{s[0].upper()}{s[1:]}." for s in c["signs"][:1]]
    if ph != "here":
        return " ".join(lines)                       # (he is told apart from this that it hasn't reached him yet)
    m, did = kin.get("manner", "usual"), kin.get("did") or {}
    rng = random.Random(a["id"] + ":comes")
    lines.append(f"You see it: {c['looks']}." if not kin.get("known") else f"It is the same one that has come before: {c['short']}.")
    lines.append(rng.choice(COMES[m]))
    if not did.get("looked"):
        lines.append(HOLDS[m])
    return " ".join(lines)


def options(a, ph):
    """His one extra option, while there is a drawing he hasn't looked at."""
    return dict(OPTIONS) if ph == "here" and not ((a.get("kin") or {}).get("did") or {}).get("looked") else {}


def known_line(state, kind, keep):
    """What he knows of the last visit, in plain facts (his own side of it)."""
    mem = (state.get("kin") or {}).get(kind) or {}
    last = mem.get("before") or {}
    if not last:
        return ""
    parts = []
    if last.get("looked") and last.get("drawing"):
        parts.append(f"Last time it showed you {drawing_text(kind, last['drawing'])}")
    if last.get("gave"):
        parts.append(f"You gave it {last['gave']}.")
    if last.get("gift"):
        parts.append(f"It left you {last['gift']}" + ("; you still have it." if still_has(keep, last["gift"]) else "."))
    return " ".join(parts)


# --- the rules ----------------------------------------------------------------------------------------------
def resolve(a, choice, how, ctx, rng):
    """What comes of what he chose. Nothing here can hurt him, take anything, or harm the keep; there is no
    answer they want from him, and no choice that pays much better than another."""
    import encounters
    kind, kin = a["kind"], a.setdefault("kin", {})
    did, step = kin.setdefault("did", {}), ctx.get("step", 1)
    did["chose"] = (did.get("chose", []) + [choice])[-6:]
    out = encounters._blank(choice, "good", ctx)
    out["dropped"] = None
    said, extra, ends = "", [], step >= 2
    pick = lambda table: rng.choice([x for x in table[kind] if x not in " ".join(ctx.get("said", []))] or table[kind])
    if choice in ("look", "approach"):
        first = not did.get("looked")
        did["looked"] = True
        said = ("You go to the wall and look. " if choice == "look" else "You go closer, up to the wall. ") + (
            f"It is {drawing_text(kind, kin['drawing'])}" if first else "It lets you come as near as you like.")
        extra.append(pick(LOOKED))
        out["effects"], out["regard"] = {"spirit": 5, "inspiration": 5}, 1
    elif choice == "speak":
        did["spoke"] = True
        said, out["effects"], out["regard"] = f"You speak to it. {pick(HEARS)}", {"spirit": 5, "inspiration": 3}, 1
    elif choice == "offer":
        given = neighbours._given(how, ctx["keep"])
        out["given"], out["effects"], out["regard"] = given, {"spirit": 5}, 1
        did["gave"] = given["name"] if given["kind"] != "thing" else "something of his"
        said = f"You hold it out over the wall. {TAKES[kind]}"
    elif choice == "watch":
        said, out["effects"] = f"You watch it from where you are. {WATCHED[kind]}", {"inspiration": 5, "spirit": 2}
    elif choice in ("hide", "prepare"):
        did["hid"], ends, out["effects"] = True, True, {"spirit": 1}
        said = f"You keep inside. When you look out, it has seen that you are uneasy. {SMALL[kind]}"
    elif choice == "drive_off":
        did["sent"], ends, out["regard"], out["effects"] = True, True, -1, {}
        said = f"It does not argue. {SMALL[kind]}"
    else:                                            # leave it be
        out["choice"], ends, out["effects"] = "leave", True, {"spirit": 1}
        said = "You carry on with what you were doing. It stays a while on the grass, holding the paper, in no hurry."
    if step >= encounters.STEPS_MOST:
        ends = True
    if ends:
        uneasy = did.get("sent") or did.get("hid")
        warm = did.get("looked") or did.get("spoke") or did.get("gave")
        if warm and not uneasy and kin.get("gift") and rng.random() < GIFT_CHANCE:
            out["gift"] = did["gift"] = kin["gift"]
            extra.append(f"Before it goes it puts something down for you on the grass outside the wall: {kin['gift']}.")
        extra.append(rng.choice(GOES[kind]))
    out["ends"], out["said"], out["extra"] = ends, said, extra
    out["text"] = " ".join([said] + extra)
    return out


def caption(out):
    """What the page says as it happens: what it did, and its words (the drawing itself is there to be seen)."""
    said = out["said"].split(" It is a child's drawing")[0]
    words = f" It says: {out['line']}" if out.get("line") else ""
    text = f"{said}{' ' + out['extra'][0] if out['choice'] in ('look', 'approach') and out['extra'] else ''}"
    room = 238 - len(words)
    if len(text) > room:                              # (whole sentences only)
        text = text[:room].rsplit(". ", 1)[0].rstrip(".") + "."
    return text + words


def apply(out, a, needs, body, keep, now):
    neighbours.apply(out, a, needs, body, keep, now)     # (what he gave leaves his things: the same rule as theirs)


# --- after a visit -------------------------------------------------------------------------------------------
def witnessed(state, best, a):
    """A visit that has ended and that he knows of: what happened is kept, in a few plain facts."""
    mem, kin, start = memory(state, a["kind"]), a.get("kin") or {}, a["start"]
    did = kin.get("did") or {}
    mem["visits"] += 1
    mem["last"] = start
    if did.get("chose"):
        mem["met"] += 1
        change = -2 if did.get("sent") else -1 if did.get("hid") else 1 if did.get("looked") or did.get("spoke") or did.get("gave") \
            else 1 if mem["trust"] < 0 else 0         # (left alone after a bad time, it takes heart again)
        mem["trust"] = max(-3, min(3, mem["trust"] + change))
        mem["before"] = {"at": start, **{k: did[k] for k in ("looked", "spoke", "sent", "hid", "gave", "gift") if did.get(k)},
                         "drawing": kin.get("drawing")}
        if did.get("gift"):
            mem["gifts"] = (mem["gifts"] + [{"what": did["gift"], "at": start}])[-KEPT_GIFTS:]
        if did.get("gave"):
            mem["given"] = (mem["given"] + [{"what": did["gave"], "at": start}])[-KEPT_GIFTS:]
        if did.get("said"):                           # (its own words: only ever read by too_close)
            mem["said"] = (mem["said"] + did["said"])[-KEPT_SAID:]
            if "topic" in kin:
                mem["topics"] = (mem["topics"] + [kin["topic"]])[-KEPT_TOPICS:]
    entry = best["kinds"].setdefault(a["kind"], {})
    entry.setdefault("first", start)
    entry["count"] = entry.get("count", 0) + 1
    entry["last"] = start


def stays(a):
    """Minutes it is still about once their meeting is over: a while, if all was well, and not long if it wasn't."""
    did = (a.get("kin") or {}).get("did") or {}
    return 6 if did.get("sent") or did.get("hid") else 12


def public(a):
    """What the page needs of a visit."""
    kin = a.get("kin") or {}
    return {**{k: kin[k] for k in ("visit", "manner", "drawing") if k in kin},
            "did": {k: v for k, v in (kin.get("did") or {}).items() if k in ("looked", "spoke", "sent", "hid", "gave", "gift")}}


# --- the voices ----------------------------------------------------------------------------------------------
SPEAKS = {"speak": .95, "look": .6, "approach": .5, "offer": .5, "watch": .12}   # how often it says something after each choice
LINES_MOST = 2                                       # in one visit
WORDS_MOST = {"kintrio": 20}                         # else 14
WHO = {
    "kinhair": "You are a hill of dark hair as tall as a door, with things lost in it (pencils, a spoon, a nest). You are always late and "
               "always sorry. You mumble, start again, lose your thread, and mean it kindly.",
    "kintrio": "You are tall and thin, with eight heads that have never once agreed. Two or three different heads speak, one short remark "
               "each, with ' / ' between them. They contradict or correct each other, quickly and drily, and never unkindly.",
    "kinwax": "You were tall once and have burned down to something squat, with a small flame still in you. You are very slow, very few words, "
              "gentle, a little sleepy. You think about warmth, about small lights, and about how things get used up and it is all right.",
    "kinpit": "You are a hill of hide and moss with a hole right through you where a head would be. Your voice comes out of the hole, low and "
              "simple. You have no face, eyes or ears. Moss, mushrooms and three little trees grow on your shoulders: they are the only growing "
              "things you speak of. You are afraid of being too big and breaking things. You notice small things. You say few words, plain ones.",
}
TOPICS = {   # one thing on its mind this visit; none of them comes round again for a good while
    "kinhair": ["whether it is still today", "something you put down and can't find", "how long the walk was, and which way you went wrong",
                "a pencil your child keeps losing", "how anybody keeps metal clean", "whether you left something on the fire at home",
                "the bird that lives in your hair and its opinions", "being early once, and how lonely it was", "how he manages with so little hair",
                "whether you have told him this already", "your child's shoes, which are never a pair", "having meant to bring something else",
                "whether he is warm enough", "what the paper had been wrapped round"],
    "kintrio": ["how tall he really is (you never agree on this)", "which of you should hold the paper", "whether the plume is part of him",
                "whether he has a face, and whether it is rude to ask", "whether the drawing is good or only like him", "which way you came",
                "what one head is for", "how many steps there are from the road", "whether his arms are the right length", "who said they would do the talking",
                "whether to call this a visit", "what colour the wall is", "whether he looks better from the left", "which of your children drew it"],
    "kinwax": ["how your child holds a crayon until it melts", "his fire, and whether it is fed", "the smell of a candle just put out", "being shorter than last year",
               "standing out of the wind", "a small light left burning for somebody", "how slowly you walked here", "what is left when something is used up",
               "whether all that metal ever gets cold", "hands that are always a little warm", "leaving marks on the grass, and being sorry", "how early it gets dark"],
    "kinpit": ["a tree that has started growing on your shoulder", "not stepping on anything small", "how the wind sounds going through you", "whether you are standing in his light",
               "moss, and which side it likes", "how small he is, and how well made", "what lives under stones", "your child wanting to know where his hole is",
               "roots under the wall, doing no harm", "being mistaken for a hill", "birds that fly through you", "how long a stone takes to settle"],
}
# (Things none of them may say: how the child knows of him is not for telling. And the usual rules of the beings.)
NEVER = re.compile(r"\b(class|classes|lesson|lessons|school|teacher|teaches|taught|pupils?|students?|night|nights|tonight|asleep|sleep|sleeps|sleeping|"
                   r"dreams?|watch\w*|spie[sd]|spy\w*|follow\w*|peek\w*|from (?:the|a|his|your) (?:window|hill|trees?|wall|road)|(?:sees|saw|finds|found|visits?|visited|knows) (?:him|you)|"
                   r"blackboard|game|player|story book|chin|cheeks?|nose|he said|you said|you told)\b", re.I)
# (Nor things that are not there: the model is told not to make them up, and now and then does.)
UNSEEN = re.compile(r"\b(sheep|lambs?|cows?|cattle|goats?|pigs?|hens?|chickens?|horses?|mules?|dogs?|orchard|plums?|apples?|pears?|rowan|"
                    r"berries|blossoms?|corn|wheat|roses?|neighbou?rs?|village|church|bells?)\b", re.I)
# (NEVER, the last few: he is never seen without his helm, and nobody here puts words in his mouth.)


def may_speak(a, choice, out, rng=None):
    """Whether it says something now: it can talk, he has done something that asks for it, and it hasn't said enough."""
    if a["kind"] in SILENT or not is_kin(a):
        return False
    kin = a.get("kin") or {}
    p = 0 if kin.get("hush") and choice != "speak" else SPEAKS.get(choice, 0)
    return len((kin.get("did") or {}).get("said", [])) < LINES_MOST and (rng or random).random() < p


def mind_who(a):
    """Who it is and what is true, for its voice. Facts only: what was said before is never in here."""
    kin = a.get("kin") or {}
    kind, d, did = a["kind"], kin["drawing"], kin.get("did") or {}
    lines = [WHO[kind],
             "You have come in daylight, on your own, to a small stone keep where a knight called Rooken lives alone. You stand on the grass outside "
             "his low wall and stay there. You mean him nothing but good; you are fond of him, a little shyly, as of somebody your child talks about.",
             "Your child draws him, often. You have brought its newest drawing to show him and to see for yourself whether it is like him. "
             f"In this one he is {DOING[d['doing']]} {PLACE[d['place']]}, and the child has given him {WRONG[kind][d['wrong']]}. "
             "To you that part looks quite right, since your own family is like that.",
             "He wears a suit of steel, and a closed helm with a red plume: nobody has seen his face.",
             "If he asks how your child knows of him, or why it draws him, you have no idea at all, and that is all you can say about it."]
    lines += kin.get("facts") or []
    if kin.get("notices"):
        lines.append("What you can see today: " + "; ".join(kin["notices"]) + ".")
    if "topic" in kin:
        lines.append(f"On your mind: {TOPICS[kind][kin['topic']]}.")
    if did.get("looked"):
        lines.append("He has looked at the drawing.")
    return "\n".join(lines)


def tidy(kind, text):
    """The model's words made fit to say: one or two short sentences, nothing it mustn't say. '' if they won't do."""
    text = re.sub(r"\s+", " ", re.sub(r'[<>{}\[\]*_#`"“”]', "", str(text or ""))).strip()
    if kind == "kintrio":
        parts = [p.strip(" -—:") for p in re.split(r"\s*/\s*|\s+—\s+", text) if p.strip(" -—:")][:3]
        parts = [p if p[-1] in ".!?…" else p + "." for p in parts]
        text = " / ".join(parts)
    most = WORDS_MOST.get(kind, 14)
    while len(re.findall(r"[\w’']+", text)) > most:   # (too long: whole sentences come off the end; never cut mid-sentence)
        cut = re.split(r"(?<=[.!?…])\s+(?=\S)" if kind != "kintrio" else r"\s+/\s+", text)
        if len(cut) < 2:
            return ""
        text = (" " if kind != "kintrio" else " / ").join(cut[:-1])
    if not text or NEVER.search(text) or UNSEEN.search(text):
        return ""
    return text


OPENERS = ("oh", "ah", "well", "mmf", "hello", "hm", "um")


def fresh_start(text, lately):
    """A little sound to begin with is all right now and then: taken off if one of its last few lines began so too."""
    first = (_words(text) or [""])[0]
    if first not in OPENERS or not any((_words(x) or [""])[0] in OPENERS for x in lately[-4:]):
        return text
    rest = re.sub(r"^\W*\w+(?:,? (?:my|dear|no|word|oh|yes))*[\s,.!?…—-]+", "", text).strip()
    return rest[:1].upper() + rest[1:] if len(_words(rest)) >= 2 else text


def _words(text):
    return re.findall(r"[a-z]+", str(text).lower().replace("’", "").replace("'", ""))


PLAIN = {"a", "an", "the", "is", "it", "you", "i", "we", "he", "and", "of", "to", "in", "that", "this", "are", "was", "not", "your", "my", "mine",
         "his", "have", "has", "on", "for", "so", "but", "be", "do", "all", "very", "with", "at", "one", "no", "yes", "its", "us", "our", "me", "him"}


SKY = re.compile(r"\b(sky|clouds?|sun|sunny|rain\w*|fog\w*|snow\w*|wind|windy|breeze|frost\w*|cold|gr[ea]y day)\b", re.I)


def too_close(text, lately):
    """The one of its recent lines this is too like, or None: the same few words in a row, the same opening,
    mostly the same words that carry the sense, or simply much the same line."""
    w = _words(text)
    if not w:
        return None
    if SKY.search(text):                              # (the weather is the easiest thing to say: once in a while is enough)
        again = next((x for x in reversed(lately[-6:]) if SKY.search(x)), None)
        if again:
            return again
    if len(lately) >= 2 and all((_words(x) or [""])[0] == w[0] for x in lately[-2:]):
        return lately[-1]                             # (nor three in a row that begin the same way)
    runs = {tuple(w[i:i + 4]) for i in range(len(w) - 3)}
    sense = {x for x in w if x not in PLAIN}
    for old in reversed(lately):
        o = _words(old)
        if not o:
            continue
        osense = {x for x in o if x not in PLAIN}
        both = sense & osense
        if (runs & {tuple(o[i:i + 4]) for i in range(len(o) - 3)} or w == o or (len(w) > 3 and w[:3] == o[:3])
                or (len(both) >= 2 and len(both) / min(len(sense), len(osense)) >= .6)
                or SequenceMatcher(None, " ".join(w), " ".join(o)).ratio() >= .72):
            return old
    return None


def _slow(sentence):
    words, end = sentence.rstrip(".!?… ").split(), "?" if sentence.rstrip().endswith("?") else "…"
    breaks = [i for i in range(2, len(words) - 1) if words[i].lower() in PAUSES and words[i - 1].lower() not in PLAIN and words[i - 1][-1] not in ",;"]
    if len(words) > 4 and breaks:
        i = min(breaks, key=lambda i: abs(i - len(words) / 2))
        words[i - 1] += "…"
    return " ".join(words) + end


PAUSES = {"is", "are", "was", "and", "but", "of", "to", "in", "on", "for", "at", "with", "than", "when", "until", "before", "like", "it", "you", "i"}


def voice(kind, text):
    """How it is said. The way of speaking is put on here, so it is always the same and never the model's to forget."""
    if not text:
        return ""
    if kind == "kintrio":                             # each head's words apart
        return " ".join(f"“{p.strip()}”" for p in text.split(" / "))
    if kind == "kinpit":                              # the end of it comes back out of the hole
        last = re.split(r"(?<=[.!?])\s+", text)[-1].rstrip(".!")
        tail = " ".join(last.split()[-3:]).lower() if len(last.split()) > 3 else last.lower()
        return f"“{text} …{tail.rstrip('?…')}…”"
    if kind == "kinwax":                              # slow: it stops for breath in the middle, and trails off
        return "“" + " ".join(_slow(x) for x in re.split(r"(?<=[.!?…])\s+", text)) + "”"
    return f"“{text}”"
