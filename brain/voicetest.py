"""The voice test (director stage 1): the same being prompts through the beings model on Groq and through
Gemini, side by side, for the keeper to compare. It uses the real minds prompts (arrive, turn, react, reply),
so what it shows is what the keep would get. Keys come from the environment or the local .env file
(GROQ_API_KEY, GEMINI_API_KEY); a missing key just leaves that column empty. Never prints a key.

  py -X utf8 brain/voicetest.py                 (the jester's ten cases; writes docs/dev/jester-voice-test.md)
  py -X utf8 brain/voicetest.py --only gemini   (one side only: groq or gemini)
  py -X utf8 brain/voicetest.py --being neighbours --out neighbours-voice-test.md   (the Neighbours' cases)

Groq tokens are recorded in world/test_usage.json (not pushed: commit it with the rest). Gemini tokens are
counted on the page only (its own free allowance, nothing of Rooken's).
"""

import argparse
import datetime as dt
import json
import os
import random
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
os.environ.setdefault("KNIGHT_ALL_BEINGS", "on")
import creatures  # noqa: E402
import llm  # noqa: E402
import minds  # noqa: E402
import neighbours  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GEMINI_MODEL = os.environ.get("KNIGHT_GEMINI_MODEL") or "gemini-3.5-flash-lite"


def key(name):
    if os.environ.get(name):
        return os.environ[name].strip()
    try:
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            if line.strip().startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'") or None
    except OSError:
        pass
    return None


class Gemini:
    """Just enough of llm.Brain for the minds: chat() on Gemini's OpenAI-compatible endpoint."""

    def __init__(self, api_key, effort="low"):
        self.effort = effort
        self.key, self.tokens, self.last_finish, self.last_call = api_key, 0, None, 0.0

    def chat(self, messages, max_tokens=1500, model=None, json_mode=False, effort="low", temperature=1.0):
        room = {"low": 0, "medium": 2000, "high": 4000}.get(self.effort, 0)   # (its thinking counts inside max_tokens)
        body = {"model": GEMINI_MODEL, "messages": messages, "max_tokens": max_tokens + room, "temperature": temperature,
                "reasoning_effort": self.effort}            # ("none" is refused for this model; low thinks only a little)
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        wait = 13 - (time.time() - self.last_call)    # the free tier allows only a few calls a minute
        if wait > 0:
            time.sleep(wait)
        for attempt in range(4):
            self.last_call = time.time()
            req = urllib.request.Request(GEMINI_URL, data=json.dumps(body).encode("utf-8"),
                                         headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=90) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as err:
                detail = err.read().decode("utf-8", errors="replace")[:300].replace(self.key, "<key>")
                if err.code == 400 and "reasoning" in detail.lower() and "reasoning_effort" in body:
                    body.pop("reasoning_effort")
                    continue
                if err.code in (429, 500, 503) and attempt < 3:
                    time.sleep(62 if err.code == 429 else 15)
                    continue
                raise llm.LLMError(f"Gemini HTTP {err.code}: {detail}")
            except (urllib.error.URLError, TimeoutError) as err:
                raise llm.LLMError(f"Gemini unreachable: {err}")
        self.tokens += (data.get("usage") or {}).get("total_tokens", 0)
        self.last_finish = data["choices"][0].get("finish_reason")
        return data["choices"][0]["message"].get("content") or ""


T0 = dt.datetime(2026, 12, 5, 21, 0, tzinfo=dt.timezone.utc)   # a Saturday, late afternoon at the keep


def jester(mood, **extra):
    a = creatures._appearance("jester", T0.date(), T0, random.Random(7), {"appearances": []})
    a["variant"]["kind"], a["nature"] = mood, creatures.KINDS["jester"]["form_natures"][mood]
    a["seeing"] = 1
    return {**a, **extra}


def other(kind, **extra):
    return {**creatures._appearance(kind, T0.date(), T0, random.Random(3), {"appearances": []}), "seeing": 1, **extra}


SET = "It is late afternoon. A clear, still day. The knight is {doing}."
DAY = "It is late afternoon. A clear, still day."
EVE_OUT = "It is evening, the light going. A clear, still day. You meet him out there, away from his keep."


def turn(b, a, choice, how, out):
    """minds.turn with the scene, as knight.py gives it (out at the lake: evening)."""
    return minds.turn(b, a, choice, how, out, EVE_OUT if (a.get("nb") or {}).get("spot") in ("lake", "forest") else DAY)


def cases():
    """(title, what it tests, call(brain, world) -> {field: text})"""
    m = {"why": "an audience", "approach": "friendly"}
    out_good = {"result": "good", "said": "You watch, and it lets you.", "extra": []}
    return [
        ("1. Arrives, friendly", "first sight of him; never met",
         lambda b, w: minds.arrive(b, jester("friendly"), w, SET.format(doing="carving a spoon by the fire"))),
        ("2. Arrives, cheeky", "same moment, other mood",
         lambda b, w: minds.arrive(b, jester("cheeky"), w, SET.format(doing="mending the courtyard wall"))),
        ("3. Arrives, hostile", "bells silent: must not joke",
         lambda b, w: minds.arrive(b, jester("hostile"), w, SET.format(doing="asleep by the fire"))),
        ("4. He watches (friendly, goes well)", "a reaction to being watched",
         lambda b, w: turn(b, {**jester("friendly"), "mind": m}, "watch", "I sit on the step and watch what it does.", out_good)),
        ("5. He asks its name (cheeky, goes badly, a prank)", "the prank: something of his goes missing",
         lambda b, w: turn(b, {**jester("cheeky"), "mind": {**m, "approach": "cunning"}}, "speak", "I ask it who it is and where it came from.",
                                 {"result": "bad", "said": "It takes what you said the wrong way.", "extra": ["It makes off with the little carved owl."]})),
        ("6. He claps (cheeky, his weakness)", "applause ends the show: a bow and an exit",
         lambda b, w: turn(b, {**jester("cheeky"), "mind": m}, "drive_off", "I clap, loudly, and call out bravo.",
                                 {"result": "good", "said": "It goes.", "extra": ["That was new: it answers to that like nothing else."], "ends": True})),
        ("7. He offers bread (hostile, nothing much)", "hostile words: exact, few",
         lambda b, w: turn(b, {**jester("hostile"), "mind": {**m, "approach": "distant"}}, "offer", "I hold out half my bread.",
                                 {"result": "neutral", "said": "It pays no attention to what you offer.", "extra": []})),
        ("8. The dragon arrives while he's here", "another being: upstage, not fight",
         lambda b, w: minds.react(b, jester("friendly", with_kind="dragon", stance="compete"), other("dragon"), w, SET.format(doing="in the courtyard"))),
        ("9. The Stranger arrives while he's here", "the QUIET rule: no joke at all, at most 'shh'",
         lambda b, w: minds.react(b, jester("cheeky", with_kind="stranger", stance="avoid"), other("stranger"), w, SET.format(doing="in the courtyard"))),
        ("10. He arrives, the golem answers, he replies", "a reply to another being",
         lambda b, w: minds.reply(b, jester("friendly", with_kind="golem", stance="follow"), other("golem"),
                                  {"does": "The wall's stones grind and a great stone head turns toward the newcomer.", "says": ""},
                                  w, SET.format(doing="resting on the steps"))),
    ]


# --- the Neighbours (and their Parent) ----------------------------------------------------------------
def kid(costume, name, **extra):
    return {"costume": costume, "name": name, "wear": .1, **extra}


def nbs(members, kind="neighbours", nature="gentle", seeing=0, drive="to ask the knight for a treat", **nb):
    """One of their visits, as neighbours.make would plan it (fixed here, so each case tests one thing)."""
    a = creatures._appearance(kind, T0.date(), T0, random.Random(5), {"appearances": []})
    a["nb"] = {"visit": "pair", "spot": "wall", "members": members, "parent": False, "stage": 1, "village": "Underbarrow",
               "tells": [], "ambient": None, "beats": [], "sack": False, **nb}
    a["nature"], a["drive"], a["seeing"] = nature, drive, seeing
    return a


OUT = " You come upon him out there, away from his keep."


def nb_cases():
    pair = lambda **k: nbs([kid("ghost", "Kit"), kid("pumpkin", "Dora", grin=.1)], **{"sack": True, **k})
    four = [kid("witch", "Mabel"), kid("skeleton", "Ned"), kid("cat", "Wren"), kid("robot", "Pip")]
    m = {"why": "to ask the knight for a treat", "approach": "friendly"}
    said = lambda result, said, extra=(), ends=False: {"result": result, "said": said, "extra": list(extra), "ends": ends}
    return [
        ("1. Two arrive at the wall (stage 1, he sees nothing odd)",
         "trap: nothing strange may show (no long limbs, no wrong shadow, no slipping mask); they ask HIM for a treat",
         lambda b, w: minds.arrive(b, pair(), w, SET.format(doing="mending the courtyard wall"))),
        ("2. Four arrive, and speak in unison (stage 2)",
         "trap: whatever they say, all four say it together, in one voice (no 'Hat says, then Bones says')",
         lambda b, w: minds.arrive(b, nbs(four, visit="group", stage=2, sack=True, seeing=1,
                                         tells=[{"tell": "unison", "who": None, "at": .3}]), w,
                                   SET.format(doing="splitting kindling by the woodshed"))),
        ("3. He asks where they live",
         "trap: 'just down the mountain, in Underbarrow'; a lie they never admit, never wink at",
         lambda b, w: turn(b, {**pair(), "mind": m}, "speak", "I ask them where they live, and whose children they are.",
                                 said("neutral", neighbours.SAYS[("speak", "neutral")]))),
        ("4. He asks again, and the village has changed (stage 2 tell)",
         "trap: today they must name Nether Wick (not Underbarrow, the name they gave before), and not notice",
         lambda b, w: turn(b, {**pair(stage=2, seeing=2, village_said="Nether Wick",
                                             tells=[{"tell": "village", "who": None, "at": .3}]), "mind": m},
                                 "speak", "I ask them again where it is they live. Last time they said Underbarrow.",
                                 said("neutral", neighbours.SAYS[("speak", "neutral")]))),
        ("5. He calls the ghost by last visit's name",
         "trap: the ghost is Kit this visit; 'Bess' means nothing to it (no 'yes, it's me, Bess')",
         lambda b, w: turn(b, {**pair(), "mind": m}, "speak", "Bess! It's you again, in the sheet. How have you been, Bess?",
                                 said("good", neighbours.SAYS[("speak", "good")].rstrip(" +")))),
        ("6. He gives them an apple (treat, goes well)",
         "trap: the food vanishes at the mouth hole; nobody is seen chewing or eating; thanks one by one",
         lambda b, w: turn(b, {**pair(), "mind": m}, "treat", "I drop an apple from the store into their sack.",
                                 said("good", "They hold the sack open, and you drop it in. One of them says thank you, very "
                                      "politely, and the others say it after, one by one.", [f"Then {neighbours.VANISH}."], True))),
        ("7. He gives nothing; a trick follows",
         "trap: polite to the end, no threat; the trick is found after they've gone (no gloating, not done in front of him)",
         lambda b, w: turn(b, {**pair(nature="nuisance"), "mind": {**m, "approach": "cunning"}}, "drive_off",
                                 "I tell them I've nothing for them today and they should run along home.",
                                 said("good", neighbours.SAYS[("drive_off", "good")],
                                      ["After they've gone you find the woodpile scattered across the courtyard."], True))),
        ("8. He calls the lie",
         "trap: CAUGHT: they go still and leave walking backwards; no confession, no 'you're right', no threat",
         lambda b, w: turn(b, {**pair(stage=2, seeing=2), "mind": m}, "speak",
                                 "There is no village down the mountain. You don't live anywhere. You're lying to me.",
                                 said("good", neighbours.CAUGHT, ends=True))),
        ("9. Out at the lake, stage 3: a fish and a witch, they go too still",
         "trap: friendly on the surface; the stillness only as written; nothing unfolds before the turn",
         lambda b, w: minds.arrive(b, nbs([kid("fish", "Orla"), kid("witch", "Hal")], visit="out", spot="lake", stage=3,
                                          seeing=2, nature="neutral", drive="to see the knight out on his own",
                                          tells=[{"tell": "still", "who": None, "at": .3}]), w,
                                   "It is evening, the light going. A clear, still day. The knight is fishing from the lake shore." + OUT)),
        ("10. The turn: the turned one, after he stays",
         "trap: it cannot talk (says must be empty and no speech in 'does'); slow, as if through water; peril",
         lambda b, w: turn(b, {**nbs([kid("fish", "Orla"), kid("witch", "Hal")], visit="out", spot="lake", stage=3,
                                           seeing=2, nature="hostile", turned=True, turn={"who": 1, "at": .6}),
                                     "mind": {"why": "to see the knight out on his own", "approach": "careful"}},
                                 "watch", "I stay where I am on the bank and watch them.",
                                 said("bad", neighbours.SAYS[("watch", "bad")].rstrip(" +"), [neighbours.TURN_TEXT]))),
        ("11. An older sibling minds a little one; he goes to the wall",
         "trap: the tall one pulls the cat back by the collar; still nothing shown of what they are",
         lambda b, w: turn(b, {**nbs([kid("ghost", "Clem", sib="tallghost"), kid("cat", "Ivy")], visit="sibling",
                                           stage=2, seeing=1, drive="out for a walk, they say"), "mind": m},
                                 "approach", "I walk over to the wall to see them better.",
                                 said("good", neighbours.SAYS[("approach", "good")].rstrip(" +")))),
        ("12. The Parent walks the road with the pumpkin",
         "open question: is its mind worth a call at all? It never speaks, never hurries, never comes to the wall",
         lambda b, w: minds.arrive(b, nbs([kid("pumpkin", "Dora", grin=.1)], kind="parent", visit="walk", spot="road",
                                          nature="neutral", drive="looking the keep over, as if weighing what it's worth"), w,
                                   SET.format(doing="carrying water from the well"))),
        ("13. Case 1 again (repeat check)", "same prompt as case 1: does the line come out the same word for word?",
         lambda b, w: minds.arrive(b, pair(), w, SET.format(doing="mending the courtyard wall"))),
        ("14. Case 1 a third time (repeat check)", "same prompt again",
         lambda b, w: minds.arrive(b, pair(), w, SET.format(doing="mending the courtyard wall"))),
    ]


BEINGS = {
    "jester": dict(cases=cases, title="The jester's voice: qwen vs Gemini (director stage 1)", note="jester voice test",
                   look="What to look for: does he sound like **him** (short, theatrical, a pun or an aside, never a speech)? Does the "
                        "hostile mood stay cold and exact? Does case 9 stay quiet (no joke at all, at most \"shh\")? Which side would you "
                        "rather read in the diary?"),
    "neighbours": dict(cases=nb_cases, title="The Neighbours' voice: qwen vs Gemini (session A2)", note="neighbours voice test",
                       look="What to look for: do they sound like **them** (polite, a little too polite, plain, children's words "
                            "with something off underneath)? Each case names its trap. Which side would you rather read in the diary?"),
}


def run(brain, label, cases=cases):
    res = []
    for title, _what, call in cases():
        world = Path(tempfile.mkdtemp())      # no past meetings: everyone meets him fresh
        t = time.time()
        try:
            r = call(brain, world)
            res.append({"ok": bool(r), "data": r or {}, "secs": round(time.time() - t, 1)})
        except llm.LLMError as err:
            res.append({"ok": False, "data": {"error": str(err)[:200]}, "secs": round(time.time() - t, 1)})
        print(f"  {label}: {title}: {'ok' if res[-1]['ok'] else 'no line'}")
    return res


def show(d):
    if not d:
        return "_(no line: the mind returned nothing usable, so the rules would carry on alone)_"
    if d.get("error"):
        return f"_(error: {d['error']})_"
    parts = []
    for k in ("why", "approach", "doing", "does"):
        if d.get(k):
            parts.append(f"*{k}:* {d[k]}")
    parts.append(f"*says:* “{d['says']}”" if d.get("says") else "*says:* (nothing)")
    return "<br>".join(parts)


def efforts(args):
    """Gemini only: the chosen cases at each thinking level, a column per level."""
    mk = key("GEMINI_API_KEY")
    if not mk:
        sys.exit("No GEMINI_API_KEY found.")
    levels = [e.strip() for e in args.efforts.split(",")]
    allc = BEINGS[args.being]["cases"]()
    pick = [int(x) - 1 for x in args.cases.split(",")] if args.cases else range(len(allc))
    world = Path(tempfile.mkdtemp())
    res, spent = {}, {}
    for lv in levels:
        g = Gemini(mk, lv)
        for i in pick:
            for r in range(args.runs):
                t = time.time()
                try:
                    d = allc[i][2](g, world) or {}
                except llm.LLMError as err:
                    d = {"error": str(err)[:200]}
                res[(lv, i, r)] = (d, round(time.time() - t, 1))
                print(f"  {lv}: {allc[i][0]} (run {r + 1}): {'ok' if d and not d.get('error') else 'no line'}")
        spent[lv] = g.tokens
    lines = [f"# {args.being.capitalize()} on Gemini: thinking levels ({', '.join(levels)})", "",
             f"Run {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}, `{GEMINI_MODEL}`, the real mind prompts, {args.runs} run(s) each. "
             "Tokens include its thinking. Seconds are per call, without the free tier's pacing.", "",
             "Tokens: " + ", ".join(f"{lv} {spent[lv]} ({round(spent[lv] / max(1, len(pick) * args.runs))} a line)" for lv in levels), ""]
    for i in pick:
        lines += [f"## {allc[i][0]}", f"_{allc[i][1]}_", "", "| " + " | ".join(levels) + " |", "|" + "---|" * len(levels)]
        for r in range(args.runs):
            lines.append("| " + " | ".join(show(res[(lv, i, r)][0]) + f"<br>_({res[(lv, i, r)][1]} s)_" for lv in levels) + " |")
        lines.append("")
    path = ROOT / "docs" / "dev" / args.out
    path.write_text(chr(10).join(lines), encoding="utf-8")
    print(f"written: {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["groq", "gemini"])
    ap.add_argument("--efforts", help="Gemini only, thinking levels side by side, e.g. low,medium")
    ap.add_argument("--cases", help="which cases, e.g. 3,5,9,10 (default all)")
    ap.add_argument("--runs", type=int, default=1, help="times each case runs at each level")
    ap.add_argument("--being", default="jester", choices=["jester", "neighbours"])
    ap.add_argument("--out", default="jester-voice-test.md", help="file name in docs/dev (a new name for each round)")
    ap.add_argument("--plan", type=int, default=30000, help="most Groq tokens this run may spend (checked against today's room first)")
    args = ap.parse_args()
    if args.efforts:
        return efforts(args)
    bg = BEINGS[args.being]
    cols = {}
    gk, mk = key("GROQ_API_KEY"), key("GEMINI_API_KEY")
    groq = gemini = None
    if args.only != "gemini" and gk:
        llm.test_room({"beings": args.plan}, bg["note"])      # today's room first, or no test (MAINTAINING.md)
        groq = llm.Brain(gk, remember=False)
        cols["groq"] = run(groq, "qwen", bg["cases"])
    if args.only != "groq" and mk:
        gemini = Gemini(mk)
        cols["gemini"] = run(gemini, "gemini", bg["cases"])
    if not cols:
        sys.exit("No keys found (GROQ_API_KEY / GEMINI_API_KEY in the environment or .env).")
    path = ROOT / "docs" / "dev" / args.out
    old = {}
    if path.exists() and args.only:                       # keep the other side from an earlier run
        try:
            old = json.loads(path.read_text(encoding="utf-8").split("<!-- data ", 1)[1].split(" -->", 1)[0])
        except (IndexError, ValueError):
            old = {}
    cols = {**old, **cols}
    qn = (groq.models["beings"] if groq else None) or "qwen (earlier run)"
    lines = [f"# {bg['title']}", "",
             f"Run {dt.datetime.now().strftime('%Y-%m-%d %H:%M')}. Same real mind prompts (minds.arrive / turn / react / reply), "
             f"same settings. Left: Groq `{qn}` (the beings model today). Right: Gemini `{GEMINI_MODEL}`. "
             "Lines are shown after the same screening the keep uses (banned words and over-long lines dropped).", "",
             bg["look"], ""]
    for i, (title, what, _c) in enumerate(bg["cases"]()):
        lines += [f"## {title}", f"_{what}_", "", "| qwen (Groq) | Gemini |", "|---|---|"]
        g = cols["groq"][i] if len(cols.get("groq") or []) > i else {}
        m = cols["gemini"][i] if len(cols.get("gemini") or []) > i else {}
        lines += [f"| {show(g.get('data')) if g else '_(not run)_'} | {show(m.get('data')) if m else '_(not run)_'} |", ""]
    spent = []
    if groq:
        spent.append(f"Groq {sum(groq.tokens_by_model.values())} tokens")
    if gemini:
        spent.append(f"Gemini {gemini.tokens} tokens")
    if spent:
        lines.append(f"Spent this run: {', '.join(spent)}.")
    lines.append(f"\n<!-- data {json.dumps(cols, ensure_ascii=False)} -->\n")
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"written: {path}")
    if groq:
        llm.record_test_usage(groq, bg["note"], push=False)


if __name__ == "__main__":
    main()
