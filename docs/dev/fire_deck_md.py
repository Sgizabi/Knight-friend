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
         "follow2": "Second-level follow-ups (only after a follow-up reply)",
         "give": "Give or show", "warm": "Warm up, settle", "look": "Look and listen", "ask": "Ask him"}

INTRO = """# The fire, round 2: the decks (approved; BUILT 2026-12-11)

The approved plan is in the visitors' book §11. These are the hand-written words for it: **his questions**
for the visitor (each with the fixed replies they can pick), **things you do**, and **what's in the room now**.
Built 2026-12-11 (visitors' book §12). The words live in `brain/fire_deck.json`; this page is made from it.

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


DEPTH = """## For review: callbacks and second-level follow-ups (DRAFT, 2026-12-11)

Both only for **regulars** (came on 3+ days) and only as the sitting's **second** question (call C: after a while,
after a few things done, his choice). One AI call a sitting still; these add nothing but the lines below.

### Callbacks: he brings back something they told him before

- **How it works.** Each reply below carries a **family** (after the ·): *still* (something lasting about them),
  *since* (something they're working at, hoping for, or haven't done yet), *again* (something that happened on the
  road once). Replies with no family never come back as a callback ({none} of them: one-off moments and opinions about
  his keep or the fire).
- **He words the opening line himself** in the sitting's call, told the old note and its family ("Still just down
  the road, are you?"); the visitor's replies are the family's fixed ones below (4 shown + *Just smile*).
  *Why:* a fixed template would have to quote the note ("you came from the coast") and the notes are written about
  them ("carries their grandmother's lantern"), so a template reads wrong for about 3 in 4 of the notes that can come back (214 of 287); his own line
  reads right and is never the same twice. *Trade-off:* it's his words, so it can drift a little from the note
  (the check still screens it), and the fixed replies have to fit any opener, so they are general ones.
- **What's kept:** a new note beside the old one ("came from the coast, still"); the old one stays.
- **Rules (code):** only notes from a sitting **2+ days ago**; each note called back **once**; a reply that has a
  follow-up waiting gets the follow-up first, never a callback; the code offers him the callback among his 3
  (call A), so he may pass it by.
- Different from **call D** (old questions come back once a regular has had every question): D asks the same
  question again with the old reply in view; callbacks pick up one note at any time after 3 days.

{families}

### Second-level follow-ups ({n2})

A follow-up to a follow-up's reply, for that visitor only, never in the same sitting as the reply that unlocks it.
Depth stops at two. They are listed at the end of his questions (marked *after* the follow-up and reply).

"""


def when(tags):
    return f" *({', '.join(WHEN.get(t, t) for t in tags)})*" if tags else ""


def main():
    deck = json.loads((ROOT / "brain" / "fire_deck.json").read_text(encoding="utf-8"))
    qs = deck["his_questions"]
    by = {q["id"]: q for q in qs}
    cb = deck["callbacks"]["families"]
    fams = []
    for name, f in cb.items():
        fams += [f"**{name}** ({sum(1 for q in qs for r in q['replies'] if r.get('back') == name)} replies): {f['about']}. "
                 f"He might say: {' / '.join(chr(34) + x + chr(34) for x in f['he_might_say'])}"]
        fams += [f"- {r['say']} → *{r['known']}*" for r in f["replies"]] + [""]
    none = sum(1 for q in qs if q["kind"] not in ("follow", "follow2") for r in q["replies"] if not r.get("back"))
    depth = DEPTH.replace("{none}", str(none)).replace("{families}", "\n".join(fams).rstrip()).replace(
        "{n2}", str(sum(1 for q in qs if q["kind"] == "follow2")))
    out = [INTRO, depth, f"## His questions ({len(qs)}: {sum(1 for q in qs if 'after' not in q)} for anyone, "
                  f"{sum(1 for q in qs if q['kind'] == 'follow')} follow-ups, "
                  f"{sum(1 for q in qs if q['kind'] == 'follow2')} second-level; {sum(len(q['replies']) for q in qs)} replies)", "",
           "Each reply: what the visitor says → *what being known keeps of it* · its callback family, if any.", ""]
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
        out += [f"- {r['say']} → *{r['known']}*" + (f" · {r['back']}" if r.get("back") else "") for r in q["replies"]]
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
