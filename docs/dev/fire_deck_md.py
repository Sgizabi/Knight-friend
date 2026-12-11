"""Writes docs/dev/fire-decks.md (the keeper's review page) from brain/fire_deck.json.

    py -X utf8 docs/dev/fire_deck_md.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WHEN = {"night": "at night", "morning": "in the morning", "evening": "evening or night", "rain": "after rain today",
        "snow": "after snow today", "wind": "on a windy day", "moon": "moon up", "cat_in": "the cat is in",
        "made_today": "he made something today", "made_recent": "he made something lately", "project": "a project on his bench",
        "wet": "rain or snow now", "high_fire": "the fire is high", "snow_now": "snowing now", "rain_now": "raining now",
        "wind_now": "windy now", "winter": "Dec-Feb", "spring": "Mar-May", "summer": "Jun-Aug", "autumn": "Sep-Nov",
        "being_today": "a being came today", "went_lake": "he went to the lake today", "caught_fish": "he caught a fish today",
        "went_trees": "he went to the trees today", "fox_today": "the fox went by today", "candles_today": "candles at the gate today",
        "gift_today": "a gift was left today", "game_today": "a game at the stone today", "sat_today": "someone else sat today",
        "tired": "he's tired", "weather_now": "rain, snow or wind now"}
KINDS = {"road": "The road here", "home": "Home", "hands": "Hands and making", "keep": "The keep, through your eyes",
         "fire": "The fire", "sky": "Sky, dark and far places", "company": "Company on the road", "night": "Sleep and waking",
         "tastes": "Small tastes", "season": "The season", "follow": "Follow-ups (only after an earlier reply)",
         "give": "Give or show", "warm": "Warm up, settle", "look": "Look and listen", "ask": "Ask him"}

INTRO = """# The fire, round 2: the decks (DRAFT for the keeper's review)

The approved plan is in the visitors' book §11. These are the hand-written words for it: **his questions**
for the visitor (each with the fixed replies they can pick), **things you do**, and **what's in the room now**.
Nothing here is built yet. The words live in `brain/fire_deck.json`; this page is made from it.

## How a sitting would go (still one AI call)

1. He lets them in or not (his choice) and says something as they sit.
2. The visitor sees **3 picks** at a time, drawn from *things you do* and *what's in the room now*, plus
   *Sit quietly a while* and *Say goodnight*. A used pick is replaced by a fresh one.
3. Partway through, **he asks them one question**. They see 4 of its replies, pick one, and he reacts.
   His reaction to each of the 4 is written in the same call (~60 tokens each), so there's no wait and no
   second call.
4. The reply goes to being known as a plain note on what they told him (in italics below),
   e.g. "by the fire: came from the coast". Next time he can bring it up himself, and some
   replies unlock a **follow-up** question for that visitor only.

**What the code guarantees (selftest):** never the same question twice to one visitor; follow-ups only
after their reply; every question has 6-8 replies, of which 4 are shown, picked at random; no question
matches a question card; the conditions (night, rain, the cat being in...) are read from the live world.

## The keeper's calls (2026-12-11)

- **A. He picks the question: YES.** The code offers him 3 he hasn't asked this visitor (an unlocked
  follow-up always among them); he chooses one, or none.
- **B. "Just smile" always there: YES.** A 5th reply under the 4; nothing is remembered; he reacts to the quiet.
- **C. At most one fresh question a sitting.** A second only if it's a callback or a follow-up (so only for
  someone who has answered him before), after the visitor has stayed a while and done a few things, and he
  chooses to ask it.
- **Depth (keeper, 2026-12-11):** he calls regulars by his own name for them; he's told the notes from their
  past replies; callback questions that fit any past reply; second-level follow-ups; he remembers what he told
  them; callbacks and follow-ups only for someone who has come on 3+ days.
- **D. When a regular has had every question: YES, the old ones come back** with their past reply in view
  ("You said you came from the coast. Still true?").

"""


def when(tags):
    return f" *({', '.join(WHEN.get(t, t) for t in tags)})*" if tags else ""


def main():
    deck = json.loads((ROOT / "brain" / "fire_deck.json").read_text(encoding="utf-8"))
    qs = deck["his_questions"]
    by = {q["id"]: q for q in qs}
    out = [INTRO, f"## His questions ({len(qs)}: {sum(1 for q in qs if 'after' not in q)} for anyone, "
                  f"{sum(1 for q in qs if 'after' in q)} follow-ups; {sum(len(q['replies']) for q in qs)} replies)", "",
           "Each reply: what the visitor says → *what being known keeps of it*.", ""]
    kind = None
    for q in qs:
        if q["kind"] != kind:
            kind = q["kind"]
            out += [f"### {KINDS.get(kind, kind)}", ""]
        after = ""
        if "after" in q:
            p = by[q["after"]["q"]]
            after = f" *(after \"{p['ask']}\" → {' / '.join(p['replies'][n - 1]['say'] for n in q['after']['replies'])})*"
        out.append(f"**{q['ask']}**{when(q['when'])}{after}")
        out += [f"- {r['say']} → *{r['known']}*" for r in q["replies"]]
        out.append("")
    out += [f"## Things you do ({len(deck['things_you_do'])})", "",
            "He sees what they did and answers in his own way. He can say no (the bench), or take the stick and set "
            "it aside. Each needs a small motion for the guest on the page (the *shows* column).", "",
            "| Button | When | Shows | Remembers |", "|---|---|---|---|"]
    kind = None
    for d in deck["things_you_do"]:
        if d["kind"] != kind:
            kind = d["kind"]
            out.append(f"| **{KINDS.get(kind, kind)}** | | | |")
        out.append(f"| {d['button']} | {', '.join(WHEN.get(t, t) for t in d['when']) or 'any time'} | {d['shows']} | {d['known']} |")
    out += ["", f"## What's in the room now ({len(deck['room_now'])})", "",
            "Built from the live world each sitting; only the ones that are true right now are offered. "
            "{braces} are filled in (the jester, full moon, the glass-shard lamp, the gale...).", "",
            "| Button | When | Remembers |", "|---|---|---|"]
    out += [f"| {r['button']} | {', '.join(WHEN.get(t, t) for t in r['when']) or 'any time'} | {r['known']} |" for r in deck["room_now"]]
    out += ["", "## Kept from session 2", ""] + [f"- {k['button']}" for k in deck["kept"]] + [""]
    (ROOT / "docs" / "dev" / "fire-decks.md").write_text("\n".join(out), encoding="utf-8")
    print("written: docs/dev/fire-decks.md")


if __name__ == "__main__":
    main()
