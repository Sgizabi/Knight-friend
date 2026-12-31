"""What the page is told about him, made from his saved records. Reads only: nothing here writes to his life.

Besides the plan he is living now, it tells the few before it, so a page opened this minute and one that has been open
all day work out the same walk from the same place."""
import json
from pathlib import Path

EARLIER, DIARY = 3, 12


def lines(path):
    """The records in a file, leaving out any line that can't be read."""
    out = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    for line in text.splitlines():
        try:
            x = json.loads(line)
        except ValueError:
            continue
        if isinstance(x, dict):
            out.append(x)
    return out


def sound(start, steps):
    """A plan as the page is told an earlier one, or None if it isn't one."""
    if not isinstance(start, str) or not isinstance(steps, list) or not steps:
        return None
    out = []
    for s in steps:
        if not isinstance(s, dict) or not isinstance(s.get("place"), str) or not isinstance(s.get("action"), str):
            return None
        m = s.get("minutes")
        if isinstance(m, bool) or not isinstance(m, (int, float)) or not 0 < m <= 1440:
            return None
        out.append({"place": s["place"], "action": s["action"], "minutes": m, "fishing": s.get("fishing") is True})
    return {"start": start, "steps": out}


def earlier(records, start):
    """The plans he lived before the one that began at start, oldest first."""
    found, fished = [], []
    for x in records:
        if not isinstance(x.get("time"), str) or x["time"] > start:
            continue
        if x.get("kind") != "lived":
            fished.append(x.get("activity") == "fish")
            found.append(None)                         # (a waking: whatever comes next is a new plan, even if it looks the same)
            continue
        steps = x.get("plan")
        if not found or found[-1] is None or found[-1]["plan"] != steps:
            found.append({"plan": steps, "start": x.get("since"), "fishing": any(fished)})
            fished = []
    out = []
    for f in [f for f in found if f][-EARLIER:]:
        try:
            plan = sound(f["start"], [{"place": p, "action": a, "minutes": m, "fishing": n == 0 and p == "lake" and f["fishing"]}
                                      for n, (p, a, m) in enumerate(f["plan"])])
        except (TypeError, ValueError):
            plan = None
        out = out + [plan] if plan else []             # (a gap: only what follows it is one unbroken story)
    return out


def known(before, start):
    """The plans before the one that began at start, as the page was last told them: for when his evidence can't be read.
    One that isn't sound is left out. The page never showed it: it went on with the plan before."""
    before = before if isinstance(before, dict) else {}
    past = before.get("earlier")
    out = []
    for p in [*(past if isinstance(past, list) else []), before.get("plan")]:
        plan = sound(p.get("start"), p.get("steps")) if isinstance(p, dict) else None
        if plan and plan["start"] < start:
            out.append(plan)
    return out[-EARLIER:]


def told(home, before=None):
    """before: what this gave last time, if whoever asks has kept it."""
    home = Path(home)
    now = json.loads((home / "now.js").read_text(encoding="utf-8")[len("window.NOW="):].rstrip().rstrip(";"))
    world = home / "life" / "world"
    diary = lines(world / "diary.jsonl")
    now["diary"] = None if diary is None else [{k: x.get(k) for k in ("time", "mood", "text")} for x in diary[-DIARY:]][::-1]
    start = (now.get("plan") or {}).get("start")
    records = lines(world / "evidence.jsonl")
    if not isinstance(start, str):
        now["earlier"] = []
    else:                                              # (not one line of it can be read: as good as no file)
        now["earlier"] = earlier(records, start) if records else known(before, start)
    return now
