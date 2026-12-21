"""Dated first-person records. No model calls, need effects or automated goals."""
import datetime as dt
from zoneinfo import ZoneInfo

from llm import diary_excerpt

# Independent local switches. Switching off leaves earlier records intact.
BOOKMARKS = True
GOALS = True
CALENDAR = True


def pending(diary, count):
    """Oldest unprocessed pages first, within the previous ten-page ceiling."""
    count = max(0, min(count, len(diary)))
    batch = diary[len(diary) - count:][:10]
    text = "\n".join(f"- {e['time'][:10]} UTC: {diary_excerpt(e, 380)}" for e in batch)
    return text, count - len(batch)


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
