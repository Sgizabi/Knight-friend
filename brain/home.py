"""Presentation only. All writing is plain text inside st.html, never Markdown."""
import datetime as dt
from html import escape
from urllib.parse import quote

import weather


# The crest follows the keep's eight-sided helm, split visor and five air holes.
CREST = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 76" width="64" height="76">
<path fill="#45624e" d="M4 29L32 19 60 29 56 57 32 74 8 57Z"/>
<path fill="#304539" d="M32 19L60 29 56 57 32 74Z"/>
<path fill="#a84935" d="M33 21L25 11 6 3 28 5 37 13Z"/>
<path fill="#da8151" d="M6 3L28 5 37 13 25 8Z"/>
<path fill="#828589" d="M12 33L18 21 31 15 45 19 52 30 53 53 34 63 11 54Z"/>
<path fill="#c8c4b5" d="M12 33L18 21 31 15 34 31 34 63 18 55Z"/>
<path fill="#ece1c7" d="M18 21L31 15 22 30 12 33Z"/>
<path fill="#53575a" d="M45 19L52 30 53 53 46 56 47 31Z"/>
<path fill="#1c1917" d="M15 33L34 35 50 32 49 38 34 41 16 38Z"/>
<path stroke="#f3e5c7" stroke-width="3" d="M33 22L34 55"/>
<path fill="#2b2925" d="M24 44h3v3h-3z M40 44h3v3h-3z M24 50h3v3h-3z M40 50h3v3h-3z M32 50h3v3h-3z"/>
</svg>"""

# One pen width for the little signs over the gate. Bind them to the actual
# label order so the absence of a gallery or a games table shifts no sign.
SIGNS = {
    "Diary": "M3 4l6-1 3 2 4-2 5 1v15l-5-1-4 2-4-2-5 1z M12 5v15 M6 8l3 1 M6 12l3 1",
    "Visit": "M3 21V4h4v3h3V3h4v4h3V4h4v17H3 M8 21v-7l4-3 4 3v7 M12 12v9",
    "Games": "M2 19l5-10h11l4 10z M8 14h10 M10 10l-2 9 M15 10l1 9 M12 8V4l2-2 2 2v4z",
    "Gallery": "M2 4h20v16H2z M3 17l6-7 5 6 3-4 5 5 M15 8h2",
    "Workshop": "M3 19h18 M5 19v-6h14v6 M6 13l3-4h6l3 4 M11 9V5h2V2 M8 17v-2 M16 17v-2",
    "Writings": "M3 21l12-12 M7 17l1-7 7-6 7-2-2 7-3 1 1 1-5 5z M13 21h8",
    "Mind": "M3 10l3-6 6-2 6 2 3 6v8l-9 4-9-4z M4 10l8 2 8-2 M12 6v9 M8 16v1 M16 16v1",
    "Bestiary": "M6 5L2 2l1 6 4 2 1 6 4 6 4-6 1-6 4-2 1-6-4 3 M7 10l5-3 5 3 M10 13v1 M14 13v1",
    "Letters": "M2 5h20v14H2z M2 6l10 8 10-8 M3 18l6-6 M21 18l-6-6",
    "About": "M9 21h6 M12 21V2 M12 3l5 1 5-1-3 5 3 4-6 1-4-2 M4 21h1",
}


def signs(labels):
    rules = [f'.mast::before{{background-image:url("data:image/svg+xml,{quote(CREST)}")}}']
    for index, label in enumerate(labels, 1):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{SIGNS[label]}" fill="none" stroke="black" stroke-width="1.65" '
               'stroke-linejoin="round" stroke-linecap="round"/></svg>')
        rules.append(f'.stTabs [role=tab]:nth-child({index})'
                     f'{{--sign:url("data:image/svg+xml,{quote(svg)}")}}')
    return "\n".join(rules)


def masthead(identity, state, now):
    name = escape(identity.get("name") or "The knight")
    epithet = escape(identity.get("epithet") or "")
    sky = weather.keeper_time(now).strftime("%H:%M") + " · " + weather.season(now)
    try:
        period = weather.at(state.get("weather"), now)
        if period and period.get("kind") in weather.WORDS:
            sky += " · " + weather.words(period)
    except (AttributeError, ValueError, TypeError):
        pass  # a missing or incomplete schedule gives no weather report
    return ('<header class="mast"><div><div class="imprint">Knight-friend</div>'
            f'<h1>{name} <i>{epithet}</i></h1></div>'
            f'<div class="sky">{escape(sky)}</div>'
            '<div class="intro">An AI knight lives here, choosing how to spend each day. '
            'Watch the keep, read the diary or stop by the gate.</div></header>')


def keep_time(stamp):
    try:
        moment = dt.datetime.fromisoformat(stamp)
        if moment.tzinfo:
            return weather.keeper_time(moment.astimezone(dt.timezone.utc))
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def date_label(moment):
    return moment.strftime("%B %d, %Y").replace(" 0", " ") if moment else "Undated"


def daybook(entries, when):
    days = {}
    for entry in reversed(entries[-25:]):
        moment = keep_time(entry.get("time"))
        day = moment.date() if moment else None
        clock = moment.strftime("%H:%M") if moment else ""
        age = when(entry["time"]) if moment else ""
        activity = escape(entry.get("label") or entry.get("activity") or "")
        mood = escape(entry.get("mood") or "")
        days.setdefault(day, []).append(
            f'<article><div class="hour">{clock}<small>{escape(age)}</small></div>'
            f'<div><div class="when">{activity}<span class="mood">{mood}</span></div>'
            f'<div class="prose" dir="auto">{escape(entry["text"])}</div></div></article>')
    return "".join(
        f'<section class="day"><h2>{date_label(day)}<small>{day.strftime("%A") if day else ""}</small></h2>'
        f'{"".join(rows)}</section>' for day, rows in days.items())


def dated(item, byline, body, when):
    moment = keep_time(item.get("time"))
    age = " · " + escape(when(item["time"])) if moment else ""
    return (f'<article class="entry"><div class="when">{escape(byline)} · {date_label(moment)}{age}</div>'
            f'{body}</article>')


def writing(item, when):
    body = (f'<h3>{escape(item["title"])}</h3>'
            f'<div class="prose" dir="auto">{escape(item["text"])}</div>')
    return dated(item, item.get("form") or "Writing", body, when)


def correspondence(item, when):
    who = (item.get("from") or "a visitor") if item.get("kind") == "visitor" else "the keeper"
    body = (f'<div class="prose" dir="auto">{escape(item["letter"])}</div>'
            if item.get("letter") and not item.get("held")
            else '<div class="muted">This letter wasn’t posted.</div>')
    if item.get("held"):
        reply = '<div class="muted">Rooken’s thoughts on this one weren’t posted.</div>'
    elif item.get("reply"):
        reply = (f'<div class="when">Rooken replied</div>'
                 f'<div class="prose" dir="auto">{escape(item["reply"])}</div>')
    else:
        reply = '<div class="muted">It read this, but didn’t write back.</div>'
    # The wake recorded in letters.jsonl can be later than the visitor's submission.
    return dated(item, f"From {who} · recorded", body + f'<div class="reply">{reply}</div>', when)
