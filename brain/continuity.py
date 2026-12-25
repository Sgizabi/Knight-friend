"""Dated first-person records. No model calls, need effects or automated goals."""
import datetime as dt
import difflib
import re
from zoneinfo import ZoneInfo

from llm import diary_excerpt

# Independent local switches. Switching off leaves earlier records intact.
BOOKMARKS = True
GOALS = True
CALENDAR = True
RECORDS = True          # he tells his life story from older pages and records, not from its last version


def pending(diary, count):
    """Oldest unprocessed pages first, within the previous ten-page ceiling."""
    count = max(0, min(count, len(diary)))
    batch = diary[len(diary) - count:][:10]
    text = "\n".join(f"- {e['time'][:10]} UTC: {diary_excerpt(e, 380)}" for e in batch)
    return text, count - len(batch)


def older(diary, count, turn=0, pages=6):
    """A few pages spread evenly over the days before the unprocessed ones, oldest first. turn moves the
    places along each telling, so no page is always there (his first was, and every story opened with it)."""
    past = diary[:max(0, len(diary) - count)]
    if not past:
        return ""
    n = min(pages, len(past))
    along = turn * 0.382 % 1                  # (steps that never settle into a short cycle)
    picks = [past[int((i + along) * len(past) / n)] for i in range(n)]
    return "\n".join(f"- {e['time'][:10]} UTC: {diary_excerpt(e, 240)}" for e in picks)


def records(keep, bestiary, memory, writings, turn=0):
    """What the world has on record about his days, as a flat dated list: no ranking, nothing about visitors
    (known.py: his story never reads those), nothing he hasn't done or met. Sizes stay bounded as years pass.
    turn: goes up as his diary grows, which moves his few Bestiary notes along (all come round)."""
    import field_guide
    import life

    def day(stamp):
        return str(stamp or "")[:10]

    def times(n):
        return f"{n} time" + ("" if n == 1 else "s")

    lines = []
    mended = [life.MENDED_NAMES[k] for k in life.REPAIRS if life.repaired(keep, k)]
    if mended:
        lines.append("Mended: " + ", ".join(mended))
    raised = [f"{b['name']} ({day(b['finished'])})" for b in keep.get("buildings", []) if b.get("finished")]
    if raised:
        lines.append("Raised: " + ", ".join(raised))
    going = [b["name"] for b in keep.get("buildings", []) if not b.get("finished")]
    if going:
        lines.append("Begun, not finished: " + ", ".join(going))
    things = [o["name"] for o in keep.get("objects", []) if o.get("name")]
    if things:
        lines.append("Made lately: " + ", ".join(dict.fromkeys(things[-4:])))   # (no count: he recited it)
    pastimes = [f"{p['name']} (since {day(p.get('invented'))}, {times(p['times'])})"
                for p in memory.get("pastimes", []) if p.get("times")]
    if pastimes:
        lines.append("Pastimes you came up with: " + ", ".join(pastimes))
    # (with its form: from the title alone he took a letter for a sketch)
    wrote = [f"{w['title']} ({', '.join(filter(None, [str(w.get('form') or '').lower(), day(w.get('time'))]))})"
             for w in writings if w.get("title")]
    if wrote:
        lines.append(f"Written: {len(wrote)}, the latest " + ", ".join(wrote[-6:]))
    met = sorted((e for _, e in field_guide.records(bestiary)), key=lambda e: str(e.get("last") or ""))[-24:]
    met = sorted(met, key=lambda e: str(e.get("first") or ""))
    names = [f"{e['name']} ({day(e.get('first'))}" + (f", {times(e['count'])})" if e.get("count", 1) > 1 else ")")
             for e in met if e.get("name") and e.get("first")]    # (a dated meeting, not only a name)
    if names:
        lines.append("Beings met, by the names you gave them: " + ", ".join(names))
    # Four of his own notes, by turns and not by weight. ("Seen with" notes are the world's words, not his.)
    noted = [e for e in met if e.get("name") and e.get("first") and str(e.get("note") or "").strip()
             and not e["note"].startswith("Seen with ")]
    step = max(1, len(noted) // 4)
    for i in dict.fromkeys((turn + j * step) % len(noted) for j in range(4) if noted):
        lines.append(f"Your note on {noted[i]['name']}: {noted[i]['note'].strip()[:200]}")
    return "\n".join("- " + line for line in lines)


STORY_WORDS = 40        # a reply shorter than this is no life story (120-220 asked; his own run 158 to 170)


def whole(text, limit=2000):
    """At most limit characters, ending with a finished sentence where there is one."""
    if len(text) <= limit:
        return text
    ends = [m.end() for m in re.finditer(r"[.!?][\"'\u2019\u201d]?(?=\s)", text[:limit + 1])]
    return text[:ends[-1] if ends else limit]


def shown(quote, pages):
    """Are these words (three or more) really in one of the pages he was shown? Case, spacing and quote marks
    aside; the date before a page isn't his words. It proves he wrote them, not that they prove the trait."""
    def plain(text):
        return " ".join("".join(c if c.isalnum() else " " for c in str(text).casefold()).split())
    words = plain(quote)
    return len(words.split()) >= 3 and any(
        f" {words} " in f" {plain(page)} " for page in re.split(r"(?:^|\n)- \d{4}-\d\d-\d\d UTC: ", pages))


SAME_STORY = 3          # retellings in a row that hardly change
SAME_INTERESTS = 40     # diary steps in a row with the very same answer (about five days)


def notice_echo(memory, kind, before, after):
    """Count how long an answer has only repeated the last one, and say so in the run's log when it has gone
    on long enough to be worth a look. Never shown to him, and it changes nothing: he may simply mean it."""
    if kind == "story":
        same = bool(before) and difflib.SequenceMatcher(None, before.split(), after.split()).ratio() >= 0.9
        limit = SAME_STORY
    else:
        same = bool(after) and before == after
        limit = SAME_INTERESTS
    echo = memory["echo"] = memory["echo"] if isinstance(memory.get("echo"), dict) else {}
    so_far = echo.get(kind)
    echo[kind] = (so_far if type(so_far) is int else 0) + 1 if same else 0     # (a damaged count starts again)
    if echo[kind] >= limit:
        print(f"::warning::His {kind} came out the same {echo[kind]} times in a row. Worth a look (WATCHLIST.md).")


def recall(diary, after=0):
    """One marked page per eight reflections. Position is one-based, zero means none."""
    if not BOOKMARKS or len(diary) % 8 or len(diary) <= 5:
        return "", 0
    stop = len(diary) - 5
    for offset in range(stop):
        i = (after + offset) % stop
        e = diary[i]
        if e.get("bookmark"):
            return (f"Earlier diary you marked ({e['time'][:10]} UTC, mood then: {e.get('mood', 'unknown')}; "
                    f"may be mistaken or out of date): {diary_excerpt(e, 240)}"), i + 1
    return "", 0


def today(moment):
    """Eastern dates with daylight saving. Without a tz database (a bare install), the
    visitor clock's fixed UTC-5 instead: a date can then turn an hour late in summer."""
    try:
        zone = ZoneInfo("America/New_York")
    except Exception:
        zone = dt.timezone(dt.timedelta(hours=-5))
    return moment.astimezone(zone).date()


def anniversary(record, day):
    """Today or yesterday, including a Dec 31 anniversary on Jan 1."""
    since = dt.date.fromisoformat(record["since"])
    for date in (day, day - dt.timedelta(days=1)):
        if date.year <= max(since.year, record.get("last", 0)):
            continue
        try:
            due = since.replace(year=date.year)
        except ValueError:  # February 29
            due = dt.date(date.year, 3, 1)
        if due == date:
            return date


def reminders(memory, day):
    lines = []
    goal = memory.get("personal_goal")
    if GOALS and goal and goal["state"] == "open":
        # (not "intention": that word is the decision's own field, shown on the page as what he's doing now)
        lines.append(f"An aim or question you set yourself on {goal['date']} (still open; no obligation): {goal['text']}")
    custom = memory.get("tradition")
    if CALENDAR and custom:
        due = anniversary(custom, day)
        if due:
            lines.append(f"Anniversary {due}, from {custom['since']}: {custom['text'].rstrip('. ')}. "
                         "Mark it or pass as you like.")
    return "\n".join(lines)


def prompt(memory, day):
    goal = memory.get("personal_goal")
    custom = memory.get("tradition")
    ops = ("revise, abandon, " + ("resume" if goal["state"] == "paused" else "pause")) if goal else "set"
    yearly = "remember today annually (op remember)"
    if custom:
        yearly = f"change or lapse your yearly custom ({custom['text']})"
        if due := anniversary(custom, day):
            yearly += f", or mark the {due} anniversary with a written line, or skip this year"
    options = []
    if GOALS:
        options.append(f"{ops} a personal aim or question"
                       + (f" ({goal['state']}: {goal['text']})" if goal else ""))
    if CALENDAR:
        options.append(yearly)
    text = ""
    if options:
        text = ('Optional extra JSON "personal":{"op":"","text":""}. Choose at most one op: '
                + " or ".join(options) + ". For new wording or a written mark use text (up to 120 characters).")
    if BOOKMARKS:
        text += ' Optional "bookmark":true keeps this entry for occasional recall.'
    return text


def update(memory, entry, reply, day):
    if BOOKMARKS and reply.get("bookmark") is True:
        entry["bookmark"] = True
    raw = reply.get("personal")
    if not isinstance(raw, dict):
        return
    op, text = raw.get("op"), raw.get("text")
    if not (GOALS if op in ("set", "revise", "abandon", "pause", "resume") else CALENDAR):
        return
    event = {"op": op, "date": str(day)}
    if op in ("set", "revise", "remember", "change", "mark"):
        if not isinstance(text, str) or not text.strip() or len(text) > 120:
            return
        event["text"] = text.strip()
    goal = memory.get("personal_goal")
    custom = memory.get("tradition")
    if op == "set" and not goal:
        memory["personal_goal"] = dict(state="open", date=str(day), text=event["text"])
    elif op == "revise" and goal:
        goal.update(date=str(day), text=event["text"])
    elif op == "abandon" and goal:
        del memory["personal_goal"]
    elif op == "pause" and goal and goal["state"] == "open":
        goal["state"] = "paused"
    elif op == "resume" and goal and goal["state"] == "paused":
        goal["state"] = "open"
    elif op == "remember" and not custom:
        memory["tradition"] = dict(since=str(day), text=event["text"])
    elif op == "change" and custom:
        custom["text"] = event["text"]
    elif op == "lapse" and custom:
        del memory["tradition"]
    elif op in ("mark", "skip") and custom and (due := anniversary(custom, day)):
        event["anniversary"] = str(due)
        custom["last"] = due.year
    else:
        return
    entry["personal"] = event
