"""Presentation only. All writing is plain text inside st.html, never Markdown."""
from base64 import b64encode
import datetime as dt
from html import escape
from urllib.parse import quote

import weather
import field_guide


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
    "Keep": "M2 8l10-4 10 4 M5 7v13h14V7 M9 20v-7h3v7 M15 10h1v3h-1z M2 20h20",
    "New": "M5 17l2-3V9l3-4h4l3 4v5l2 3z M10 20h4 M12 5V2",
    "Archive": "M4 3h16v5H4zM6 8v13h12V8M10 12h4M8 3v5M16 3v5",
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
    rules = [f'.brand::before{{background-image:url("data:image/svg+xml,{quote(CREST)}")}}']
    for index, label in enumerate(labels, 1):
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
               f'<path d="{SIGNS[label]}" fill="none" stroke="black" stroke-width="1.65" '
               'stroke-linejoin="round" stroke-linecap="round"/></svg>')
        rules.append(f'.stTabs [role=tab]:nth-child({index})'
                     f'{{--sign:url("data:image/svg+xml,{quote(svg)}")}}')
    return "\n".join(rules)


# What some of the tabs say. The code, the signs and the groups below keep the short names.
TITLES = {"New": "What's New", "Visit": "Visit {}", "Games": "Play with {}", "Letters": "Write to {}", "About": "About the keep"}
INVITES = {
    "Visit": "Knock, leave a gift, light a candle, or ask to sit by his fire.",
    "Games": "Call him over to the game stone. He may say yes, or not today.",
    "Letters": "Leave a letter at the gate. You'll need the keeper's passcode.",
}


def titles(labels, identity):
    first = (str(identity.get("name") or "").split() or ["the knight"])[0]
    return {label: TITLES.get(label, "{}").format(first if label in TITLES else label) for label in labels}


def destination(label, title, fire=True):
    invite = INVITES.get(label)
    if label == "Visit" and not fire:   # (his fire isn't open to visitors: never offer it)
        invite = "Knock, leave a gift, light a candle, or leave him a question."
    return (f'<h2 class="destination">{escape(title)}</h2>'
            + (f'<p class="invite">{escape(invite)}</p>' if invite else ""))


GROUPS = {"Keep": "Life", "Workshop": "His work", "Visit": "Company"}


def navigation(labels):
    rules = [signs(labels)]
    for i, label in enumerate(labels, 1):
        tab = f".stTabs [role=tab]:nth-child({i})"
        if label in GROUPS:
            rules.append(f'{tab}{{margin-top:2.75rem}}{tab}::after{{content:"{GROUPS[label]}"}}')
        if label in ("Keep", "New", "Visit", "Games"):
            rules.append(f'body:has({tab}[aria-selected=true]) .st-key-keep{{display:block}}')
    return "\n".join(rules)


HILL = """<g fill="currentColor">
          <path opacity=".12" d="M6 96L49 61 65 69 117 21 140 40 149 34 185 66 235 57 275 21 305 46 325 38 353 74 398 94 340 113 54 114Z"/>
          <path opacity=".17" d="M0 101L64 81 126 95 211 61 237 66 315 43 369 80 399 92 272 110 70 119Z"/>
          <path opacity=".44" d="M5 110L53 101 83 104 102 95 133 97 159 86 205 83 327 103 391 97 361 109 339 110 307 116 254 116 219 121 148 117 106 123 41 116Z"/>
          <path opacity=".65" d="M64 110l51-7 43 1 55-10 39 1 35 5 89 7-46 8-66 2-36 8-47-3-25-4-73-3z"/>
          <path d="M140 58l75-10 77 26-4 28-78 12-70-29z"/>
        </g>
        <g stroke="currentColor" stroke-width="1.25" fill="none" stroke-linejoin="round">
          <path d="M19 83l32-25 18 10 45-49 23 19 11-6 22 23M116 20l-4 18 6-2-10 15M273 22l32 27 19-12 17 21M325 38l-4 14 10 5M246 11l-10 2-5 5-6-3-8 1m-9 10-6 1-3 3-6-2M34 125l37-2m21 5 66-3m131-5 69-2m-125 12 54-4"/>
          <path stroke-width="2.6" d="M132 56l88-13 89-2M151 65l79-12 95-4M171 73l85-10 72-4M155 54v14m61-24v16m49-16v25m23-26v25"/>
          <path d="M145 51l77-11 77-1M173 68l82-11 61-3M93 110V82m-22 7 41-5M33 126l49-21M60 119l20-10 10 1 16-7 9 2"/>
        </g>
        <g fill="#192723">
          <path d="M148 60l62 27v20l-64-25z" opacity=".4"/>
          <path d="M174 74l15 6v19l-15-8zM222 69l17 1v18l-17-3zM246 70l24 2v15l-24-1z"/>
          <path d="M221 93l7-5 3-10 5 8 1 10zm29-34 1 22h-2z"/>
        </g>
        <g fill="currentColor">
          <path d="M233 94l69-11v-9h9v9h7v11l-17 8-70 9zM207 76l-72-26v36l71 29zM75 103l29-4v-9l34-6 7 7 32 16-5 6-48-10-44 7zM117 98l5-5 13-1 9 3v10l-26 2z"/>
          <path d="M214 42V17l17 2 12-4-5 7 6 5-11 4-17-2v16z"/>
          <path d="M51 111V85h-7l8-13h-4l5-15 6 16h-3l7 15h-8v21zm14 0V96h-6l7-13h-3l6-19 5 20h-3l9 13H68v12zm275-4V88h-9l9-18h-4l6-18 7 20h-4l9 17h-10v18zm20 0V81h-9l8-21h-4l8-24 6 24h-3l9 21h-10v22zm-36 2V95h-6l8-23 8 23h-7v13z"/>
        </g>
        <path stroke="#192723" stroke-width="1.3" fill="none" opacity=".83" d="M137 59l69 26m-65-16 46 17m-50-7 60 23m-30-37v7m24 9v9m-37-16v10m20 6v7m-5-27 3-2 12 5m25 7v26m2-15 12-1m29 9 56-10m-46 18 17-4m-60-53-1 12m58-12-1 16M77 105l47-6 20 1m-20 3 15 1m15-9 13 7m53-81 15 1"/>"""


def landscape(keep):
    """The open hall in the study, with its six repairs and the surveyed plots."""
    def progress(item):
        if not isinstance(item, dict):
            return 0
        return min(1, max(0, (item.get("done") or 0) / (item.get("needed") or 1)))

    cuts = {
        "doorway": "M173 74l16 7v17l-16-8z",
        "window": "M246 71l23 2v13l-23-1z",
        "wall": "M233 91l69-11v-9l-69 6z",
        "stair": "M284 70h6v-7h6v-7h7v21l-19 3z",
        "roof": "M133 54l88-13 81-1 19 18-112 22z",
        "hearth": "M223 87l-2-8 6 2 3-11 6 13-3 5z",
    }
    art = [HILL]
    for key, shape in cuts.items():
        strength = progress((keep.get("repairs") or {}).get(key))
        if strength:
            colour = dict(hearth="#efae69", roof="#85967b", window="#cfc697").get(key, "#98a380")
            art.append(f'<path d="{shape}" fill="{colour}" opacity="{strength:.2f}"/>')
    sites = [(112, 75), (125, 97), (79, 81), (90, 103), (145, 42), (169, 38), (194, 34)]
    for item in keep.get("buildings") or []:
        plot = item.get("plot")
        if type(plot) is not int or not 0 <= plot < len(sites):
            continue
        x, y = sites[plot]
        p = progress(item)
        height = 17 if item.get("finished") or p >= .67 else 9 if p >= .34 else 3
        art.append(f'<g transform="translate({x} {y})" stroke="#192723" fill="currentColor">'
                   f'<path d="M-13 0v-{height}h26v{height}z"/>')
        if item.get("finished"):
            art.append('<path d="M-17-16L-6-28H6L17-16Z M-6-28L4-16" fill="#93a680"/>'
                       '<path d="M-7-1v-10h5v10zM5-12h4v5H5z" fill="#20312a"/>')
        art.append("</g>")
    return '<svg class="hill" aria-hidden="true" viewBox="0 0 400 132">' + "".join(art) + '</svg>'


def cut_image(svg, style):
    markup = svg if "xmlns=" in svg else svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    data = b64encode(markup.encode()).decode("ascii")
    return f'<img alt="" class="{style}" src="data:image/svg+xml;base64,{data}">'


def hill_image(state, now, style):
    ink = {"winter": "#9cb3b1", "autumn": "#c69d72", "spring": "#adbe79", "summer": "#95a886"}
    hill = landscape(state.get("keep") or {}).replace("currentColor", ink[weather.season(now)])
    return cut_image(hill, style)


def masthead(identity, state, now):
    name = escape(identity.get("name") or "The knight")
    epithet = escape(identity.get("epithet") or "")
    t = weather.keeper_time(now)
    season = weather.season(now)
    sky = season.capitalize()
    kind = ""
    try:
        period = weather.at(state.get("weather"), now)
        if period and period.get("kind") in weather.WORDS:
            sky += " · " + weather.words(period)
            kind = period["kind"]
    except (AttributeError, ValueError, TypeError):
        pass
    light = "night" if t.hour < 6 or t.hour >= 18 else "daylight"
    disc = ('<path fill="#e2b980" d="M29 4a14 14 0 1 0 15 19A15 15 0 0 1 29 4"/>' if light == "night"
            else '<circle fill="#e2b980" cx="27" cy="18" r="11"/>')
    icon = ('<svg viewBox="0 0 54 44">' + disc +
            '<path stroke="#e2b980" d="M3 32h47m-37 5h25M9 12v8m-4-4h8M42 4v9m-4-5h8"/>')
    if kind in ("rain", "storm", "glass_hail", "upward_rain", "snow", "cloudy", "ash", "fog"):
        icon += '<path fill="#a5b5ac" d="M4 27l9-8 7 1 6-6 9 4 2 4 6-1 6 6z"/>'
    if kind in ("rain", "storm", "glass_hail", "upward_rain", "snow"):
        icon += '<path stroke="#a5b5ac" stroke-width="2" d="M12 29l-6 9m18-9-7 12m19-12-5 9m15-9-7 12"/>'
    return (f'<div class="rail {season}"><button class="brand">Knight-friend</button>'
            '<button class="menu" aria-expanded="false">Menu</button>'
            f'{hill_image(state, now, "hill")}</div>'
            f'<header class="mast {light} {kind}"><div><h1>{name} <i>{epithet}</i></h1>'
            '<div class="intro">An AI knight who chooses how to spend his days.</div></div>'
            '<div class="sky" title="At page load · keeper time (UTC−5)">'
            f'{cut_image(icon + "</svg>", "weather-cut")}<div><time>{t:%H:%M}</time>{escape(sky)}</div></div></header>')


def excerpt(text, limit):
    if len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0]
        text = (cut if len(cut) > limit // 2 else text[:limit]).rstrip() + "…"
    return escape(text)


def highlights(diary, records, log=()):
    leaves = []
    if diary:
        item = diary[-1]
        moment = keep_time(item.get("time"))
        clock = moment.strftime("%H:%M · ") if moment else ""
        activity = escape(item.get("label") or item.get("activity") or "")
        mood = escape(item.get("mood") or "")
        leaves.append(f'<article><div class="section-mark">From the diary <i>{date_label(moment)}</i></div>'
                      f'<div class="when">{clock}{activity}<span class="mood">{mood}</span></div>'
                      f'<div class="prose" dir="auto">{excerpt(item["text"], 260)}</div>'
                      '<button class="read-diary">Read the diary</button></article>')
    for i, (plate, entry) in enumerate(records):
        note = entry.get("note")
        if not note or not note.strip() or not plate:
            continue
        title = escape(entry.get("name") or "Not yet named")
        leaves.append(f'<article class="field">{field_guide.image(field_guide.last_face(plate, log))}'
                      f'<div class="section-mark">From the Bestiary</div><h3>{title}</h3>'
                      f'<div class="prose" dir="auto">{excerpt(note, 150)}</div>'
                      f'<button class="read-field" value="{i}">Read the field note</button></article>')
        break
    return '<section class="leaves">' + "".join(leaves) + '</section>' if leaves else ""


# Margin cuts describe the recorded activity, never an inferred outcome.
CUTS = {
    "build": "M2 6H37V26H2ZM2 11H37M7 8H9M15 15L10 19 15 23M25 15L30 19 25 23M22 14L18 24M12 30H27",
    "craft": "M2 29H38M5 25L15 9 30 6 36 16 22 25ZM5 25L18 15 30 6M18 15L22 25 28 15 18 15 15 9M28 15L36 16",
    "wander": "M2 20L11 7 19 16 26 4 38 20M3 30Q40 28 23 23T26 16M10 20H3M29 30H38",
    "rest": "M3 31L35 24M5 24L37 31M18 24Q5 22 15 12L16 17 21 3 26 13Q33 23 22 24L20 16Z",
    "sleep": "M23 4A13 13 0 1 0 34 23A14 14 0 0 1 23 4ZM32 4V14M27 9H37M4 7V13M1 10H7",

    "repair": "M2 26V12L21 9 38 15V27L19 31ZM2 19L19 24 38 20M19 31V17L2 12M19 17L38 15M10 22V15M28 22V29",
    "raise": "M3 28V14L19 3 36 15V28ZM3 14H36M19 3V28M9 28V14L19 28M36 14L21 28",
    "fish": "M1 28H18M10 32H35M24 25H39M4 22L13 7 24 3 32 6V18M29 18H35L32 24Z",
    "fell": "M3 29H38M21 30V21H11L16 14H13L21 2 29 14H26L32 21H21M8 28V18M33 28V23",
    "write": "M3 30L29 8M9 25L12 14 22 6 37 2 33 12 27 14 28 17 19 23ZM19 29H36",
    "draw": "M3 25V5H36V25ZM4 22L13 13 21 20 27 16 36 24M13 25L9 31M26 25L31 31M23 10H25",
    "study": "M2 6L13 5 20 9 26 5 38 6V27L27 25 20 29 12 25 2 27ZM20 9V29M6 11L14 12M6 16L14 17",
}


def margin(item):
    cut = CUTS.get(item.get("activity"))
    if not cut or item.get("attempt") or item.get("fallback"):
        return ""
    return cut_image(('<svg aria-hidden="true" class="cut" viewBox="0 0 40 34">'
            f'<path d="{cut}" stroke="#98ae91" fill="none" stroke-width="1.5"/></svg>'), "cut")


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
            f'<article><div class="hour">{clock}<small>{escape(age)}</small>{margin(entry)}</div>'
            f'<div><div class="when">{activity}<span class="mood">{mood}</span></div>'
            f'<div class="prose" dir="auto">{escape(entry["text"])}</div></div></article>')
    return "".join(
        f'<section class="day"><h2>{date_label(day)}<small>{day.strftime("%A") if day else ""}</small></h2>'
        f'{"".join(rows)}</section>' for day, rows in days.items())


def dated(item, byline, body, when, style):
    moment = keep_time(item.get("time"))
    age = " · " + escape(when(item["time"])) if moment else ""
    return (f'<article class="entry {style}"><div class="when">{escape(byline)} · {date_label(moment)}{age}</div>'
            f'{body}</article>')


def writing(item, when):
    body = (f'<h3>{escape(item["title"])}</h3>'
            f'<div class="prose" dir="auto">{escape(item["text"])}</div>')
    return dated(item, item.get("form") or "Writing", body, when, "writing")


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
        reply = '<div class="muted">No reply was recorded.</div>'
    # The wake recorded in letters.jsonl can be later than the visitor's submission.
    return dated(item, f"From {who} · recorded", body + f'<div class="reply">{reply}</div>', when, "letter")


def journal_heading(entries):
    first = keep_time(entries[0].stamp.isoformat())
    last = keep_time(entries[-1].stamp.isoformat())
    span = date_label(first)
    if last.date() != first.date():
        span += " – " + date_label(last)
    return (f'<div class="journal-intro">{cut_image(CREST, "journal-crest")}'
            f'<div><strong>{span}</strong>Dated records only · keep time (UTC−5). '
            'Names and illustrations come from today’s books.</div></div>')


def journal_moments(entries):
    """One list per place on the page: a day's crafts share the place of its first craft, everything else stands alone."""
    moments, days = [], {}
    for entry in entries:
        if entry.label != "Craft":
            moments.append([entry])
            continue
        day = keep_time(entry.stamp.isoformat()).date()
        if day in days:
            days[day].append(entry)
        else:
            days[day] = [entry]
            moments.append(days[day])
    return moments


def journal_pages(entries, size=12):
    """Page breaks stay fixed as new work arrives. Each leaf carries its own dates."""
    result = []
    moments = journal_moments(entries)
    for start in range(0, len(moments), size):
        page = moments[start:start + size]
        a, b = [keep_time(m[0].stamp.isoformat()).date() for m in (page[0], page[-1])]
        span = b.strftime("%d %b %Y")
        if a != b:
            start_format = "%d %b %Y" if a.year != b.year else "%d %b" if a.month != b.month else "%d"
            span = a.strftime(start_format) + "–" + span
        result.append((f"{len(result) + 1}  ·  {span}", page))
    return result


def survey(layout):
    # Only occupied plots in this export. The hall is a landmark, not a repair history.
    buildings = [{"plot": i, "finished": done} for i, _, done in layout]
    art = landscape({"buildings": buildings}).replace("currentColor", "#76684b")
    key = "".join(f'<li>{escape(name[:1].upper() + name[1:])} · {"built" if done else "under construction"}</li>'
                  for _, name, done in layout)
    return (f'<figure>{cut_image(art, "survey")}<figcaption>Plot sketch · buildings only</figcaption></figure>'
            + (f"<ul>{key}</ul>" if key else "No buildings on the recorded plots."))


def days_crafts(crafts):
    """Several crafts from one day, folded. Each keeps its own time, name and description."""
    items = "".join(f'<li><time>{keep_time(c.stamp.isoformat()):%H:%M}</time><div><strong dir="auto">{escape(c.title)}</strong>'
                    + (f'<div dir="auto">{escape(c.text)}</div>' if c.text else "") + "</div></li>" for c in crafts)
    return (f'<small>Crafts</small><h4>Made {len(crafts)} things</h4>'
            f'<details><summary>See each one</summary><ul class="made">{items}</ul></details>')


def journal_page(moments, number, total):
    parts = []
    day = None
    cuts = {"Craft": "craft", "Drawing": "draw", "Writing": "write", "Workshop": "build",
            "Building completed": "raise", "First recorded visit": "study", "Awakening": "rest"}
    for entry, *more in moments:
        time = keep_time(entry.stamp.isoformat())
        if time.date() != day:
            day = time.date()
            parts.append(f'<h3>{date_label(day)} <small>{day.strftime("%A")}</small></h3>')
        mark = margin({"activity": cuts.get(entry.label.split(" · ")[0])})
        if more:
            until = keep_time(more[-1].stamp.isoformat())
            parts.append(f'<article><aside>{time:%H:%M}<span class="until">to {until:%H:%M}</span>{mark}</aside>'
                         f'<div>{days_crafts([entry, *more])}</div></article>')
            continue
        picture = field_guide.image(entry.plate, entry.title) if entry.plate else ""
        body = f'<div class="prose" dir="auto">{escape(entry.text)}</div>' if entry.text else ""
        if entry.label == "Writing":
            body = f'<details><summary>Read the piece</summary>{body}</details>'
        if entry.label == "Recorded layout":
            body = survey(entry.layout)
        parts.append(f'<article><aside>{time:%H:%M}{mark}</aside><div>{picture}'
                     f'<small>{escape(entry.label)}</small><h4 dir="auto">{escape(entry.title)}</h4>'
                     f'{body}</div></article>')
    return (f'<section class="journal">{"".join(parts)}'
            f'<footer>Page {number} of {total}</footer></section>')
