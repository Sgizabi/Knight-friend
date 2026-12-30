"""Many pretend visits in a row from each of the callers who talk (brain/kin.py), to read side by side: do they
repeat themselves over months? The real prompts, rules, memory and repeat guard; a pretend world in a temporary
folder; Rooken's side is taken from things he has really done (plus a few direct questions).

  py -X utf8 studies/kin-voices/run_voices.py <visits each> [state.json]

It uses only the beings' own free allowance (Gemini), never his: if that fails the line is empty, there is no
fallback here. It carries on from state.json (the memory as it stood), so it can be spread over several days.
Writes voices.md beside it. The key comes from the environment or .env and is never printed.
"""
import datetime as dt
import json
import os
import random
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "brain"))
os.environ.update(KNIGHT_ALL_BEINGS="on", KNIGHT_CREATURES="on")
import creatures  # noqa: E402
import encounters  # noqa: E402
import kin  # noqa: E402
import llm  # noqa: E402
import minds  # noqa: E402
import voicetest  # noqa: E402
import weather  # noqa: E402

HOWS = {
    "speak": ["I call out and ask what it needs.", "I step to the wall and ask who drew it.", "I ask it how its child knows me.", "I say good day, and ask if it has come far.",
              "I ask if it wants to come nearer the fire.", "I tell it I don't look like that.", "I ask why it came.", "I ask what it is.", "I tell it the drawing is good.",
              "I ask whether it is cold out there.", "I keep my voice low and ask if it needs anything else.", "I tell it I had a quiet morning with the wall.",
              "I ask it what its name is.", "I ask what its child is like."],
    "offer": ["I set a bowl of warm stew on the wall and tell it the broth is still warm.", "I hold out half a loaf of bread.", "I put an apple on the wall and step back.",
              "I hold out a piece of dry wood for its fire."],
    "look": ["I go to the wall and look at the paper.", "I walk over and bend to see the drawing properly.", "I step close and study the picture without a word."],
    "watch": ["I stay where I am and keep my eyes on it.", "I stay near the fire and watch."],
    "approach": ["I step closer, one hand near my dagger just in case.", "I walk up to the wall slowly."],
    "drive_off": ["I bang the lid of the pot and shout at it to go."], "leave": ["I carry on with my mending."], "hide": ["I bar the door and sit by the fire."],
}


def main():
    n = int(sys.argv[1])
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "state.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"state": {}, "log": [], "days": 0, "gone": 0}
    brain = voicetest.Gemini(voicetest.key("GEMINI_API_KEY") or sys.exit("No key."))
    chat = brain.chat                              # (room for its thinking, as llm.chat_gemini leaves)
    brain.gemini_ok = lambda: True
    brain.chat_gemini = lambda messages, max_tokens=200, **k: chat(messages, max_tokens=max_tokens + llm.GEMINI_ROOM, **k)
    world = Path(tempfile.mkdtemp())
    keep = {"objects": [{"name": "a small glass shard"}, {"name": "a carved wooden bird"}], "finds": [], "buildings": [], "lost": [], "fish": []}
    state = {"appearances": [], "planned": [], "cooldowns": {}, "chains": {}, "arcs": {}, **old["state"]}
    keep["finds"] = old.get("finds", [])
    T0, spent = dt.datetime(2027, 1, 4, 17, tzinfo=dt.timezone.utc), 0
    built = ["a dovecote", "a well house", "an orchard wall", "a boat shed"]
    for _ in range(n):
        for i, kind in enumerate(k for k in kin.KINDS if k not in kin.SILENT):
            t = T0 + dt.timedelta(days=old["days"] + i * 8)
            rng = random.Random(f"{kind}{old['days']}")
            sched = weather.update(world, t)
            if rng.random() < .15 and built:
                keep["buildings"].append({"name": built.pop(), "place": "x", "finished": (t - dt.timedelta(days=3)).isoformat()})
            a = kin.make(state, kind, t.date(), t, rng)
            kin.prepare(a, state, keep, sched, t)
            visit, said = {"kind": kind, "at": t.date().isoformat(), "manner": a["kin"]["manner"], "steps": []}, []
            plan = rng.choice([["speak", "look"], ["look", "speak"], ["look", "speak"], ["look", "offer"], ["watch", "look"], ["offer", "speak"], ["approach", "speak"],
                               ["speak", "speak"], ["look", "look"], ["drive_off"]])
            for step, choice in enumerate(plan, 1):
                how = rng.choice(HOWS[choice])
                ctx = {"keep": keep, "step": step, "now": t, "said": said, "needs": {}, "body": {"injuries": []}}
                out = encounters.resolve(a, choice if choice in encounters.options("here", kind, a) else "approach", how, ctx, rng)
                line = ""
                if kin.may_speak(a, choice, out, rng):
                    had = brain.tokens
                    line = minds.kin_line(brain, a, choice, how, out, kin.memory(state, kind)["said"], "It is daytime. " + weather.describe(sched, t))
                    visit.setdefault("asked", []).append([brain.tokens - had, bool(line)])
                if out.get("gift"):
                    keep["finds"] = (keep["finds"] + [{"what": out["gift"], "from": kind, "time": t.isoformat()}])[-30:]
                said.append(out["text"])
                visit["steps"].append({"choice": choice, "how": how, "says": line})
                if out["ends"]:
                    break
            visit.update(facts=a["kin"].get("facts"), topic=kin.TOPICS[kind][a["kin"]["topic"]], notices=a["kin"].get("notices"))
            kin.witnessed(state, {"kinds": {}}, a)
            old["log"].append(visit)
            print(kind, visit["at"], [s["says"] for s in visit["steps"]], flush=True)
            old.update(state={"kin": state["kin"]}, finds=keep["finds"])
            path.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
        old["days"] += 33
    path.write_text(json.dumps(old, ensure_ascii=False, indent=1), encoding="utf-8")
    md = ["# The callers' voices, visit after visit", ""]
    for kind in kin.KINDS:
        rows = [v for v in old["log"] if v["kind"] == kind]
        if rows:
            md += [f"## {creatures.KINDS[kind]['name']} ({len(rows)} visits)", ""]
            for v in rows:
                md.append(f"- **{v['at']}** ({v['manner']}; on its mind: {v['topic']})")
                md += [f"  - _{s['how']}_ {s['says'] or '(nothing)'}" for s in v["steps"]]
            md.append("")
    (HERE / "voices.md").write_text("\n".join(md), encoding="utf-8")
    asked = [x for v in old["log"] for x in v.get("asked", [])]
    print("tokens this run", brain.tokens, "| asked", len(asked), "| answered", sum(x[1] for x in asked))


if __name__ == "__main__":
    main()
