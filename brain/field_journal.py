"""A view of Rooken's own pages, keyed by the encounter that prompted each one.

Never reconstruct old sightings from a count, a visitor, a partner or a trace.
A missing journal field means unknown provenance, including older notes.
"""
import json
import re

JOURNAL = True
THEORIES = True


def pages(rows, kind, person=None):
    seen = set()
    for row in rows:
        if row.get("kind") != kind or row.get("person") != person:
            continue
        page = row.get("journal")
        event = row.get("id")
        if not event or event in seen or not page or not row.get("steps"):
            continue
        seen.add(event)
        yield dict(page, event=event, time=row["time"])


def previous(rows, kind, person=None):
    latest = guess = None
    for page in pages(rows, kind, person):
        if page.get("theory") or page.get("withdraw"):
            guess = page if page.get("theory") else None
        if page.get("observation"):
            latest = page
    return latest, guess if THEORIES else None


def last_report(rows, kind, person=None):
    """The latest thing he was told by or about them: shown back as their word, not his sight."""
    told = None
    for page in pages(rows, kind, person):
        if page.get("report"):
            told = page
    return told


def fit(text, limit):
    """Trim to the limit at a sentence (or word) break. Too long is no reason to lose it."""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # a sentence ends at . ! or ? (and any closing quote/bracket) followed by a space: "rose 1.5 metres" doesn't
    ends = [m.end() for m in re.finditer(r"[.!?][\"')\]\u201d\u2019]*(?=\s)", text[:limit + 1]) if m.end() <= limit]
    if ends and ends[-1] >= limit // 2:
        return cut[:ends[-1]]
    space = cut[:limit - 1].rfind(" ")
    return (cut[:space] if space >= limit // 2 else cut[:limit - 1]).rstrip(" ,;:") + "…"


def prompt(latest, guess, *, individual=False):
    recall = ("If you meet this one again, it comes back as their word." if individual else
              "It comes back to you as their word next time.")
    lines = ["Your field journal. The note is what you saw and did yourself (up to 300 characters). "
             "Optional extra JSON key report: what they or anyone told you, in brief, that you didn't see "
             f"for yourself (up to 160 characters). {recall}"]
    if THEORIES:
        lines.append("Optional extra JSON key theory (a tentative explanation, up to 160 characters).")
    if latest:
        lines.append(f"Optional correction=true if your note corrects this earlier impression "
                     f"({latest['time'][:10]}): {json.dumps(latest['observation'], ensure_ascii=False)}")
    if guess:
        lines.append(f"Earlier guess ({guess['time'][:10]}), still uncertain: "
                     f"{json.dumps(guess['theory'], ensure_ascii=False)}. A theory replaces it; "
                     "withdraw=true drops it. Omission leaves it alone.")
    return "\n".join(lines)


def page_for(reply, latest, guess):
    page = {}
    note = reply.get("note")
    if isinstance(note, str) and note.strip():
        page["observation"] = fit(note, 300)
        if latest and reply.get("correction") is True:
            page["corrects"] = latest["event"]
    report = reply.get("report")
    if isinstance(report, str) and report.strip():
        page["report"] = fit(report, 160)
    if not THEORIES:
        return page
    theory = reply.get("theory")
    if reply.get("withdraw") is True:
        if guess and not theory:
            page.update(withdraw=True, revises=guess["event"])
    elif isinstance(theory, str) and theory.strip():
        page["theory"] = fit(theory, 160)
        if guess:
            page["revises"] = guess["event"]
    return page
