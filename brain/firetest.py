"""The fire, round 2, with the real model (the quality standard: new prompts are tested on the real thing).

Six sittings through the same code the home page uses (fireside.plan_sitting -> sit_prompt -> read_reply ->
the public check), each a different kind of visitor and moment: a newcomer, a regular with notes (follow-ups
and a callback waiting), a regular who has had every question (call D), morning rain, a being today, his
own name for someone. Writes what he said for each, and what each cost, to docs/dev/<out>.

    py -X utf8 brain/firetest.py                     (GROQ_API_KEY in the environment or .env)
    py -X utf8 brain/firetest.py --cases 2,4 --out fireside-round2-test-b.md

It checks today's room first (llm.test_room, MAINTAINING.md 'Testing with the real key') and waits for another
day if there isn't any; at the end it records what it spent (world/test_usage.json, not pushed: commit it).
"""
import argparse
import datetime as dt
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fireside  # noqa: E402
import games  # noqa: E402
import llm  # noqa: E402
from voicetest import key  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NOTE = "fire round 2 test"
UTC = dt.timezone.utc


def _notes(*pairs, day="20261201"):
    return [{"q": q, "r": r, "day": day, "note": fireside.QUESTIONS[q]["replies"][r - 1]["known"]} for q, r in pairs]


def cases():
    evening, morning = dt.datetime(2026, 12, 11, 23, 30, tzinfo=UTC), dt.datetime(2026, 12, 12, 14, 0, tzinfo=UTC)
    rain = {"periods": [{"start": "2026-12-12T10:00:00+00:00", "end": "2026-12-12T20:00:00+00:00", "kind": "rain", "intensity": .7}]}
    regular = _notes(("road.from", 1), ("home.fire", 5), ("hands.make", 3))
    all_asked = {q: "20261128" for q in fireside.QUESTIONS}
    return [
        ("A newcomer, evening", "first time at his fire; no name", {}, "", evening, None),
        ("A regular with notes", "came on 5 days; told him they came from the coast, their fire smokes, they carve; "
         "follow-ups waiting, a callback possible", {"days": 5, "fire": {"asked": {n["q"]: n["day"] for n in regular}, "notes": regular,
                                                                             "told": [{"day": "20261203", "did": ["stick", "story"]}]}},
         "Wren", evening, None),
        ("Asked everything (call D)", "a regular he has asked every question; the old ones come back with their reply in view",
         {"days": 9, "fire": {"asked": all_asked, "notes": _notes(("road.from", 2), ("tastes.boots", 1), ("fire.warm", 3), day="20261128"), "told": []}},
         "", evening, None),
        ("Morning rain", "a newcomer on a wet morning", {}, "Pim", morning, rain),
        ("A being came today", "the Low Crawl came today; candles were lit at the gate", {"being": "Low Crawl", "candles": 2}, "", evening, None),
        ("His own name for them", "a regular he calls 'the lantern one', notes 4+ days old (callbacks)",
         {"days": 4, "call": "the lantern one", "fire": {"asked": {"road.lantern": "20261205", "night.sleep": "20261205"},
                                                         "notes": _notes(("road.lantern", 1), ("night.sleep", 3), day="20261205"), "told": []}},
         "", evening, None),
    ]


def state_for(now, sky):
    state = json.loads((ROOT / "docs" / "data" / "state.json").read_text(encoding="utf-8"))
    state["status"] = {"awake": True, "since": now.isoformat(), "place": "fire", "action": "read", "note": "reading by the fire"}
    state["plan"] = {"start": (now - dt.timedelta(hours=2)).isoformat(), "mood": "content",
                     "steps": [{"place": "fire", "action": "read", "minutes": 240, "note": "reading by the fire"}]}
    state["needs"] = {"rest": 70, "warmth": 75, "inspiration": 60, "spirit": 65}
    state["creatures"] = {"current": []}
    if sky:
        state["weather"] = sky
    return state


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", help="which cases, e.g. 2,4 (default all)")
    ap.add_argument("--plan", type=int, default=18000, help="most tokens on his model this run may spend")
    ap.add_argument("--out", default="fireside-round2-test.md")
    args = ap.parse_args()
    gk = key("GROQ_API_KEY")
    if not gk:
        sys.exit("No GROQ_API_KEY (environment or .env).")
    chosen = [int(c) for c in args.cases.split(",")] if args.cases else None
    run = [(i, c) for i, c in enumerate(cases(), 1) if not chosen or i in chosen]
    llm.test_room({"main": args.plan, "check": 6000}, NOTE)          # today's room first, or no test
    brain = llm.Brain(gk, remember=False)
    identity = json.loads((ROOT / "world" / "identity.json").read_text(encoding="utf-8"))
    out = [f"# The fire, round 2: real-model test", "",
           f"Run {dt.datetime.now().strftime('%Y-%m-%d %H:%M')} on his own model (`{brain.models['main']}`) and the public check "
           f"(`{brain.models['check']}`), through the same code the home page uses. Every line he'd say is shown; most "
           "would never be heard (a visitor picks a few). After a ✗ is the problem found.", ""]
    totals = []
    for i, (title, what, ctx, name, now, sky) in run:
        state = state_for(now, sky)
        plan = fireside.plan_sitting(state, ctx, set(), 1, random.Random(i), now)
        before = sum(brain.tokens_by_model.values())
        system = games.persona(identity) + "\n\n" + fireside.setting(name)
        reply = brain.chat([{"role": "system", "content": system},
                            {"role": "user", "content": fireside.sit_prompt(state, name, plan, 1, ctx, now)}],
                           max_tokens=fireside.SIT_TOKENS, model="main", json_mode=True, effort="low", temperature=.9)
        main_cost = sum(brain.tokens_by_model.values()) - before
        sit, said = fireside.read_reply(reply, plan)
        try:                       # (his raw answer, to show why a question didn't come through)
            raw = json.loads(re.search(r"\{[\s\S]*\}", reply or "").group(0))
        except (AttributeError, ValueError):
            raw = {}
        verdict = None
        if said is not None:
            text = "\n".join(f"- {t}" for t in fireside.public_lines(said))
            check = brain.chat([{"role": "system", "content": llm.PUBLIC_POLICY},
                                {"role": "user", "content": "TASK: check\n\nLines a character says to a visitor:\n\n" + text}],
                               max_tokens=fireside.CHECK_TOKENS, model="check", json_mode=True, effort="low", temperature=.2)
            verdict = llm.read_verdict(check)[0] if check else None
        cost = sum(brain.tokens_by_model.values()) - before
        totals.append(cost)
        out += [f"## {i}. {title}", f"_{what}_ · offered: things {', '.join(plan['things'])}; "
                f"questions {', '.join(o['key'] + '=' + (o['id'] if o['kind'] != 'callback' else 'callback:' + o['of']) + ' (' + o['kind'] + ')' for o in plan['q1'] + [q for q in plan['q2'] if q not in plan['q1']])}", ""]
        if said is None:
            out += ["✗ **unreadable or incomplete: no sitting** (the visitor would see 'No answer from the hall')", "",
                    "```", (reply or "(no reply)")[:1500], "```", ""]
        else:
            out += [f"**Lets them in:** {'yes' if sit else 'no'} · **check:** {verdict} · **tokens:** {main_cost} his model, {cost - main_cost} check", "",
                    f"- *as they sit:* {said['open']}"]
            out += [f"- *{fireside.button(t, plan['fill'])}* → {w}" for t, w in said["things"].items()]
            missing = [t for t in plan["things"] if t not in said["things"]]
            if missing:
                out.append(f"- ✗ no answer ready for: {', '.join(missing)} (those picks just don't show)")
            for k in ("ask", "ask2"):
                a = said.get(k)
                if a:
                    out.append(f"- **{'his question' if k == 'ask' else 'a second, later'} [{a['opt']['key']}, {a['opt']['kind']}]:** {a['say']}")
                    out += [f"  - \"{fireside.reply_words(a['opt'], n)}\" → {r}" for n, r in a["reacts"].items()]
                else:
                    out.append(f"- {'his question' if k == 'ask' else 'a second'}: none" + (" (or a piece missing)" if plan['q1' if k == 'ask' else 'q2'] else " offered"))
                    if plan['q1' if k == 'ask' else 'q2'] and (k == "ask" or said.get("ask")):
                        out.append(f"  - ✗ what he sent: `{json.dumps(raw.get(k), ensure_ascii=False)[:700]}`")
            out += [f"- *after a long quiet:* {said['quiet'] or '(says nothing)'}", f"- *goodbye:* {said['bye']}", ""]
    out.append(f"Spent: {sum(totals)} tokens in all; per sitting {', '.join(map(str, totals))}.")
    path = ROOT / "docs" / "dev" / args.out
    path.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"written: {path}")
    llm.record_test_usage(brain, NOTE, push=False)


if __name__ == "__main__":
    main()
