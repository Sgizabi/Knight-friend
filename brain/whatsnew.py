"""The What's New tab: "Since you were here", counted from his own public records at page load, beside "Happening
now", which brain/observatory.html fills in from what the keep itself is showing. No model is asked. Nothing about
the visitor is saved but two times in their own browser: when they were last here (SEEN), and the newest thing they
have been shown here (READ), so the dot on the tab goes out."""
import datetime as dt
from html import escape

import chronicle

SEEN, READ = "keep_seen", "keep_read"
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


def named(titles, most=6):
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


def news(since, now, diary, entries, records, letters, answers, gate):
    """([(line, the tab to read more in)], the time of the newest thing worth the dot, or 0): what his records say
    happened after since. He writes every couple of hours and makes small things most days, so his diary, crafts,
    workshop and old acquaintances are listed but never light the dot; it would hardly ever be out."""
    entries = [e for e in reversed(entries) if since < e.stamp <= now]
    of = lambda *labels: [e.title for e in entries if e.label in labels]
    lines, big = [], [e.stamp for e in entries if e.label in ("First recorded visit", "Building completed", "Writing")]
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
    # (letters are the visitors' own rows, which chronicle.rows leaves out: only his answers are counted here)
    replied = [t for i in letters if isinstance(i, dict) and i.get("reply") and not i.get("held")
               and (t := chronicle.moment(i.get("time"))) and since < t <= now]
    if replied:
        big += replied
        lines.append((f"He answered {plural(len(replied), 'letter')}.", "Letters"))
    for items, line in ((answers, "He answered {}."), (gate, "He left something at the gate for visitors.")):
        if left := after(items, since, now):
            big += [chronicle.moment(i["time"]) for i in left]
            lines.append((line.format(plural(len(left), "question card")), "Visit"))
    if made := of("Craft", "Drawing"):
        lines.append((f"Made for the keep: {named(made)}.", "Archive"))
    if shop := of("Workshop · begun", "Workshop · latest version"):
        lines.append((f"In his workshop: {named(shop)}.", "Workshop"))
    again = [str(entry["name"]) for _, entry in records if entry.get("name") and chronicle.public(entry)
             and (first := chronicle.moment(entry.get("first"))) and first <= since
             and (last := chronicle.moment(entry.get("last"))) and since < last <= now]
    if again:
        lines.append((f"Seen again: {named(again)}.", "Bestiary"))
    return lines, int(max(big).timestamp()) if big else 0


def unread(newest, cookie):
    """Whether the dot is lit: something worth it happened, and this browser hasn't been shown it yet."""
    read = str(cookie or "")
    return bool(newest) and not (read.isascii() and read.isdigit() and len(read) <= 11 and int(read) >= newest)


def dot(place):
    """A small brass dot after the tab's name (and on Menu, where the tabs are folded away), until it is opened."""
    return ("<style>:root:not(.news-read) :is(.stTabs [role=tab]:nth-child(%d) p, .rail .menu)::after"
            '{content:"";display:inline-block;flex:none;width:.48rem;height:.48rem;margin-left:.6rem;border-radius:50%%;'
            'background:var(--brass);vertical-align:.12em;content:"" / "something new"}'
            ".rail .menu::after{margin-left:0!important}</style>" % place)


def row(line, tab, labels, says):
    """One line and the way to its tab (the button's value is the tab's place; observatory.html presses it)."""
    go = (f'<button class="go" value="{labels.index(tab)}" aria-label="Open {escape(says[tab])}">'
          f'{escape(says[tab])}</button>' if tab in labels else "")
    return f"<li><span>{line}</span>{go}</li>"


def page(since, lines, newest, labels, says, when):
    """Both notes. The first is a placeholder until the keep says what is going on; the second is empty (lines
    None) until the browser says when they were last here."""
    if lines is None:
        away = "<p>…</p>"
    elif not since:
        away = "<p>Next time you come by, what happened while you were away will be listed here.</p>"
    elif lines:
        away = "<ul>" + "".join(row(line, tab, labels, says) for line, tab in lines) + "</ul>"
    else:
        away = "<p>Nothing new in his records yet. He hasn't written in his diary since then.</p>"
    ago = f" <i>{escape(when(since.isoformat()))}</i>" if since else ""
    return (f'<section class="today" data-newest="{newest}">'
            '<article class="happening"><div class="section-mark">Happening now</div>'
            '<ul><li><span>Looking in on the keep…</span></li></ul></article>'
            f'<article class="since"><div class="section-mark">Since you were here{ago}</div>{away}</article></section>')
