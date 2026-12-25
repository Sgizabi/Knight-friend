"""The two notes under the keep: "Since you were here" for someone coming back, "New here?" for someone who
hasn't been. Everything in them is counted from his own public records at page load: no model is asked, and
nothing about the visitor is saved but a date in their own browser (SEEN) and that they closed the note (MET).
The third note, "Happening now", is filled in by brain/observatory.html from what the keep itself is showing."""
import datetime as dt
from html import escape

import chronicle

SEEN, MET = "keep_seen", "keep_met"
GAP = 45 * 60   # seconds away before coming back counts as another visit (the same number in observatory.html)


def last_visit(cookie, now):
    """When they were here before this visit, or None. The cookie holds two times, "before-latest" (seconds;
    before is 0 on a first visit). Within GAP of the latest it is still the same visit, so a reload
    doesn't lose the news. A time still to come (a clock that is wrong) is never taken as a visit."""
    parts = str(cookie or "").split("-")
    if len(parts) != 2 or not all(p.isascii() and p.isdigit() and len(p) <= 11 for p in parts):
        return None
    before, latest = map(int, parts)
    at = now.timestamp()
    seen = latest if at - latest > GAP else before
    return dt.datetime.fromtimestamp(seen, dt.timezone.utc) if 1.7e9 < seen < at else None


def named(titles, most=2):
    """A few names in one line, newest first, each once (his spelling of a name can wander a little)."""
    once = {}
    for title in titles:
        once.setdefault("".join(c for c in title.casefold() if c.isalnum()) or title, title)
    seen = list(once.values())
    shown = [escape(t if len(t) <= 60 else t[:59].rstrip() + "…") for t in seen[:most]]
    rest = len(seen) - len(shown)
    if rest:
        shown.append(f"{rest} more")
    return shown[0] if len(shown) == 1 else ", ".join(shown[:-1]) + " and " + shown[-1]


def after(items, since, now):
    return [i for i in chronicle.rows(items) if (t := chronicle.moment(i.get("time"))) and since < t <= now]


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def news(since, now, diary, entries, records, letters, answers, gate, most=6):
    """[(line, the tab to read more in)], what his records say happened after since."""
    entries = [e for e in reversed(entries) if since < e.stamp <= now]
    of = lambda *labels: [e.title for e in entries if e.label in labels]
    lines = []
    pages = after(diary, since, now)
    if pages:
        n = f"more than {len(pages)} diary entries" if len(pages) == len(diary) > 1 else (
            plural(1, "diary entry") if len(pages) == 1 else f"{len(pages)} diary entries")
        lines.append((f"He wrote {n}.", "Diary"))
    if met := of("First recorded visit"):
        lines.append((f"New in his Bestiary: {named(met)}.", "Bestiary"))
    if built := of("Building completed"):
        lines.append((f"Finished building: {named(built)}.", "Archive"))
    if wrote := of("Writing"):
        lines.append((f"New in his writings: {named(wrote)}.", "Writings"))
    if made := of("Craft", "Drawing"):
        lines.append((f"Made for the keep: {named(made)}.", "Archive"))
    # (letters are the visitors' own rows, which chronicle.rows leaves out: only his answers are counted here)
    replied = [i for i in letters if isinstance(i, dict) and i.get("reply") and not i.get("held")
               and (t := chronicle.moment(i.get("time"))) and since < t <= now]
    if replied:
        lines.append((f"He answered {plural(len(replied), 'letter')}.", "Letters"))
    if cards := after(answers, since, now):
        lines.append((f"He answered {plural(len(cards), 'question card')}.", "Visit"))
    if after(gate, since, now):
        lines.append(("He left something at the gate for visitors.", "Visit"))
    if shop := of("Workshop · begun", "Workshop · latest version"):
        lines.append((f"In his workshop: {named(shop)}.", "Workshop"))
    again = [str(entry["name"]) for _, entry in records if entry.get("name") and chronicle.public(entry)
             and (first := chronicle.moment(entry.get("first"))) and first <= since
             and (last := chronicle.moment(entry.get("last"))) and since < last <= now]
    if again:
        lines.append((f"Seen again: {named(again)}.", "Bestiary"))
    return lines[:most]


def row(line, tab, labels, says):
    """One line and the way to its tab (the button's value is the tab's place; observatory.html presses it)."""
    go = (f'<button class="go" value="{labels.index(tab)}" aria-label="Open {escape(says[tab])}">'
          f'{escape(says[tab])}</button>' if tab in labels else "")
    return f"<li><span>{line}</span>{go}</li>"


def since_panel(since, lines, labels, says, when):
    body = ("<ul>" + "".join(row(line, tab, labels, says) for line, tab in lines) + "</ul>" if lines else
            "<p>Nothing new in his records yet. He hasn't written in his diary since then.</p>")
    return (f'<article class="since"><div class="section-mark">Since you were here '
            f'<i>{escape(when(since.isoformat()))}</i></div>{body}</article>')


def newcomer(identity, memory, entries, now, labels, says, when, folded=False):
    """Who he is in a few plain lines, with a little of what he is up to lately (his records, never a guess)."""
    name = escape((str(identity.get("name") or "").split() or ["The knight"])[0])
    facts = []
    born, woken = chronicle.moment(identity.get("born")), identity.get("wakeups")
    if born and born < now and type(woken) is int and woken > 0:
        facts.append(f"He has lived here for {plural(max(1, (now - born).days), 'day')} and woken "
                     f"{plural(woken, 'time')}.")
    likes = memory.get("interests")
    likes = {str(k): v for k, v in likes.items() if isinstance(v, (int, float))} if isinstance(likes, dict) else {}
    if likes:
        facts.append(f"What draws him most lately: {named(sorted(likes, key=likes.get, reverse=True)[:2])}.")
    made = next((e for e in reversed(entries) if e.label in ("Craft", "Writing", "Drawing") and e.stamp <= now), None)
    if made:
        facts.append(f"The last thing he made: {named([made.title])}, {escape(when(made.stamp.isoformat()))}.")
    ways = "".join(f'<button class="go" value="{labels.index(tab)}">{escape(words)}</button>'
                   for tab, words in (("Visit", says.get("Visit", "")), ("About", "More about him")) if tab in labels)
    body = (f"<p>{name} is an AI knight who lives in this keep. Nobody tells him what to do. He wakes about every "
            "two hours, decides for himself, and writes in his diary. Between wakings you're watching the plan "
            "he made at his last one.</p>"
            + ("<ul>" + "".join(f"<li><span>{f}</span></li>" for f in facts) + "</ul>" if facts else "")
            + f'<div class="ways">{ways}<button class="close-welcome">Close this note</button></div>')
    if folded:
        return f'<details class="welcome"><summary>New here? The short version</summary>{body}</details>'
    return f'<article class="welcome"><div class="section-mark">New here?</div>{body}</article>'


def notes(second=""):
    """Both columns under the keep. The first is a placeholder until the keep says what is going on."""
    return ('<section class="today"><article class="happening"><div class="section-mark">Happening now</div>'
            '<ul><li><span>Looking in on the keep…</span></li></ul></article>' + second + "</section>")
