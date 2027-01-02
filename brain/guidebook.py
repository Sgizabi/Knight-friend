"""Read-only Bestiary. Only the discovery catalogue can open a page.
Never join against the schedule, private thoughts, visitor help or relationship state.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from html import escape

import creatures
import field_guide as art
import sightings
from home import date_label, keep_time


# Two beings about together are usually met one at a time, each with an entry of
# its own. No kind comes back within four days (creatures.COOLDOWN_DAYS) and the
# longest stay is eight hours, so an entry this near is the same visit.
SAME_VISIT = timedelta(hours=12)


AGE_NAMES = {"young": "A young one", "old": "An old one"}
FACE_NAMES = {"jester-friendly": "The face it usually wears", "jester-hostile": "In a rare dark mood"}


def words(value):
    return escape(value) if isinstance(value, str) else ""


def date(stamp):
    return date_label(keep_time(stamp))


@dataclass
class Visit:
    number: int
    moment: datetime
    who: str
    journal: dict = field(default_factory=dict)
    facts: list = field(default_factory=list)
    earlier: dict = field(default_factory=dict)
    company: str = ""
    old: str = ""
    previous: str = ""
    age: str = ""

    @property
    def target(self):
        return f"meeting-{self.number}"


def adult(kind, individual):
    if kind in getattr(creatures, "LOCAL_SEASON", {}):
        for size in ("small", "large"):
            if individual == f"{kind}-{size}":
                return size.capitalize() + " adult"
    return ""


def consequences(steps):
    lines = []
    for step in steps:
        if step.get("choice") in ("offer", "treat") and not step.get("fallback"):
            lines.append("He made an offer.")
        if gift := words(step.get("gift")):
            lines.append("Gift received · " + gift)
        if step.get("trade"):
            lines.append("They traded.")
        if step.get("choice") == "drive_off" and not step.get("fallback"):
            lines.append("He tried to drive it away.")
        for key, line in (("injury", "He was injured."), ("damage", "The keep was damaged."),
                          ("loss", "He lost a possession.")):
            if step.get(key):
                lines.append(line)
    return lines


def link(target, title):
    return f'<button type="button" class="turn" value="{target}">{title}</button>'


def its_own(visits, visit):
    """The entry the other being already has for this same visit, if he met it too."""
    near = [v for v in visits if abs(v.moment - visit.moment) <= SAME_VISIT]
    return min(near, key=lambda v: abs(v.moment - visit.moment), default=None)


def histories(catalogue, rows):
    """One row per direct encounter. Pair-only sightings carry no borrowed notes.
    References resolve backwards, within one creature or road person's own history.
    """
    pages = {key: [] for _, _, key in catalogue}
    titles = {key: words(entry.get("name")) or "Not yet named" for _, entry, key in catalogue}
    events, pairs = {}, {}
    for n, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        kind, person = row.get("kind"), row.get("person")
        key = (kind, person)
        event, moment = row.get("id"), keep_time(row.get("time"))
        if not (isinstance(kind, str) and (person is None or isinstance(person, str))
                and key in pages and isinstance(event, str) and event and event not in events and moment):
            continue
        steps = row.get("steps")
        if not isinstance(steps, list):
            continue
        visible = art.in_sight(row)
        if not visible:
            continue
        individual = row.get("individual")
        who = adult(kind, individual) or ("Passing individual" if individual == event else "")
        visit = Visit(n * 2, moment, who, age="" if person else AGE_NAMES.get(art.age(row), ""))
        journal = row.get("journal")
        if isinstance(journal, dict):
            visit.journal = journal
        visit.facts = consequences(visible)
        # Before the journal began. He was told each of these was there, and each
        # counts as a sighting, so his note and what came of it stand. Whether a
        # second being had arrived yet wasn't checked then: no pair from these.
        if not (visit.journal or who or any(s.get("signs") for s in steps if isinstance(s, dict))):
            visit.old = words(row.get("note"))
            if visit.old or visit.facts:
                pages[key].append(visit)
                events[event] = (key, individual, visit)
            continue
        for ref, source in (("corrects", "observation"), ("revises", "theory")):
            pointer = visit.journal.get(ref)
            prior = events.get(pointer) if isinstance(pointer, str) else None
            if (prior and prior[:2] == (key, individual) and prior[2].moment <= moment
                    and words(prior[2].journal.get(source))):
                visit.earlier[ref] = prior[2]
        pages[key].append(visit)
        events[event] = (key, individual, visit)
        other = row.get("with")
        if person or not isinstance(other, str) or (other, None) not in pages or other == kind:
            continue
        # Only 7D identifies BOTH animals. Never promote a general co-sighting
        # to a meeting between particular individuals, even of the same size.
        if any(k in row for k in ("shore", "with_id", "with_individual")):
            shore = getattr(creatures, "SHORE", {})
            line = getattr(creatures, "SHORE_LINES", {}).get(str(row.get("shore")))
            partner = row.get("with_id")
            if not (line and {kind, other} == shore.keys() and individual == shore[kind]
                    and row.get("with_individual") == shore[other]
                    and isinstance(partner, str) and partner and partner != event):
                continue
            pairs[event] = (key, visit, other, partner, line)
        else:
            pairs[event] = (key, visit, other, None, "")

    for event, (key, visit, other, partner, line) in pairs.items():
        other_key = (other, None)
        second = events.get(partner)
        if second and second[:2] != (other_key, creatures.SHORE[other]):
            continue
        # A separate decision about the same visit may have happened before
        # the other animal arrived. Only reciprocal records share a journal row.
        if partner in pairs:
            if pairs[partner][3:] != (event, line) or visit.company:
                continue
            companion = second[2]
        elif not line and (own := its_own(pages[other_key], visit)):
            companion = own
        else:
            companion = Visit(visit.number + 1, visit.moment, adult(other, creatures.SHORE[other]) if line else "")
            pages[other_key].append(companion)
        for here, there, dest in ((visit, companion, other_key), (companion, visit, key)):
            label = titles[dest] + (f" · {there.who.lower()}" if line else "")
            here.company = "Seen with " + link(there.target, label)
            if there.moment.date() != here.moment.date():
                here.company += " · " + date_label(there.moment)
            if line:
                here.company += f'<div>{words(line)}</div>'
    # Only recognised adults recur. Never chain anonymous or passing animals.
    for visits in pages.values():
        last = {}
        for visit in sorted(visits, key=lambda v: v.moment):
            if visit.who in ("Small adult", "Large adult"):
                if previous := last.get(visit.who):
                    visit.previous = link(previous.target, "Earlier sighting")
                last[visit.who] = visit
    return pages


def written(visit):
    j = visit.journal
    parts = []
    for key, label, ref in (("observation", "Observation", "corrects"), ("report", "What he was told", ""),
                            ("theory", "His theory", "revises")):
        text = words(j.get(key))
        if key == "theory" and j.get("withdraw") is True and not text and ref in visit.earlier:
            label = "Theory withdrawn"
        elif not text:
            continue
        if ref in visit.earlier:
            if key == "observation":
                label = "Correction"
            elif text:
                label = "Revised theory"
            old = visit.earlier[ref]
            label += " · " + link(old.target, "see " + date_label(old.moment))
        parts.append(f'<div class="writing-{key}"><b>{label}</b><div dir="auto">{text}</div></div>')
    if visit.old:
        parts.append(f'<div><b>Earlier note</b><div dir="auto">{visit.old}</div></div>')
    if visit.facts:
        parts.append('<div class="facts">' + "<br>".join(visit.facts) + '</div>')
    if visit.company:
        parts.append(f'<div class="together">{visit.company}</div>')
    who = "".join(f"<strong>{x}</strong>" for x in (visit.age, visit.who) if x)
    return (f'<section class="meeting" id="{visit.target}"><div class="stamp">'
            f'{date_label(visit.moment)}{who}{visit.previous}</div><div>{"".join(parts) or "No written account."}</div></section>')


def timeline(visits):
    ordered = sorted(visits, key=lambda v: v.moment, reverse=True)
    parts = []
    for offset in range(0, len(ordered), 6):
        batch = ordered[offset:offset + 6]
        entries = "".join(written(v) for v in batch)
        if offset:
            span = date_label(batch[0].moment)
            if len(batch) > 1:
                span += " – " + date_label(batch[-1].moment)
            entries = f"<details><summary>{span}</summary>{entries}</details>"
        parts.append(entries)
    return "".join(parts)


def marginalia(entry, plate, book):
    parts = []
    for key, title in (("tells", "What he noticed"), ("worked", "What worked"), ("failed", "What failed")):
        lines = [words(x) for x in (entry.get(key) or [])[-3:] if words(x)]
        if lines:
            parts.append(f'<div><b>{title}</b>{"<br>".join(lines)}</div>')
    if plate.startswith("neighbours-") and plate != "neighbours-parent2":
        cuts = []
        for other in art.recognised_costumes(book)[1:]:
            costume, came, company = art.last_came(book, other)
            when = date(came) + (", with " + " and ".join(company) if company else "")
            cuts.append(f'<figure>{art.image(other, costume)}<figcaption>{words(costume.capitalize())}'
                        f'<small>{words(when)}</small></figcaption></figure>')
        if cuts:
            parts.append(f'<b>Other Neighbours he has met</b><div class="costumes">{"".join(cuts)}</div>')
    return '<details class="margin"><summary>In the margins</summary>' + "".join(parts) + "</details>" if parts else ""


def beside(key, plate, rows, book):
    """Smaller studies next to the main one: the young and old ones he has met, each with the day he first saw one,
    the other faces of a being whose mood changes them, or the children who came with the Parent."""
    cuts = [(p, AGE_NAMES[a], AGE_NAMES[a], "First met", when) for a, p, when in art.other_ages(key, plate, rows)]
    if key == ("parent", None):
        cuts = [(p, costume, "Seen together", costume.capitalize(), when) for costume, p, when in art.with_parent(book)]
    if key[0] in art.FACES:
        cuts = [(p, FACE_NAMES[p], FACE_NAMES[p], "First seen", when)
                for p, when in art.faces_met(key[0], rows).items() if p != plate]
    cuts = "".join(f'<figure>{art.image(p, title)}<figcaption>{words(name)}<small>{words(line)} · {words(date(when))}'
                   f'</small></figcaption></figure>' for p, title, name, line, when in cuts)
    return f'<div class="ages">{cuts}</div>' if cuts else ""


def only_glimpsed(entry, visits):
    """Seen, and never met: nothing but sightings on record. (A name, a note or what he learned of it means more.)"""
    return not visits and isinstance(entry.get("count"), int) and entry["count"] > 0 and not any(
        entry.get(k) for k in ("name", "note", "tells", "worked", "failed"))


def from_diary(kind, entry, diary):
    """What he wrote that day about a being he only caught sight of (sightings.py), when that is certain."""
    lines = sightings.written(kind, (entry.get("first"), entry.get("last")), diary)
    return "".join(f'<section class="meeting"><div class="stamp">{date_label(when)}</div><div><div class="writing-observation">'
                   f'<b>He wrote</b><div dir="auto">{words(text)}</div></div></div></section>' for when, text in lines)


def leaf(i, total, record, book, visits, name, rows=(), diary=list):
    plate, entry, key = record
    title = entry.get("name") or "Not yet named"
    count = entry.get("count") or 0
    dates = []
    if isinstance(count, int) and count > 0:
        dates.append(f"{count} sighting" + ("s" if count != 1 else ""))
    if entry.get("first"):
        dates.append("First · " + date(entry["first"]))
    if entry.get("last") and entry["last"] != entry.get("first"):
        dates.append("Last · " + date(entry["last"]))
    picture = art.image(plate, title)
    quote = words(entry.get("note"))
    known = any(quote in (words(v.journal.get("observation")), v.old) for v in visits)
    caption = f"{name}’s note" if known else "Bestiary note"
    note = f'<b>{caption}</b><div class="extract" dir="auto">{quote}</div>' if quote else ""
    glimpsed = only_glimpsed(entry, visits)
    account = "<h4>Encounter journal</h4>"
    gap = ""
    if glimpsed:
        # (The Parent is a Neighbour too, as the children and siblings are. It walks the road, or sits at the
        # forest edge or by the lake: the book doesn't say which.)
        seen = "One of the Neighbours, only seen from a distance so far." if key[0] == "parent" else "Only glimpsed so far."
        note = f"<i>{seen} They have not met.</i>"
        lines = from_diary(key[0], entry, diary())
        account = "<h4>From his diary</h4>" + lines if lines else ""
    elif not visits:
        gap = "<small>There is no dated account yet.</small>"
    elif isinstance(count, int) and count > len(visits):
        gap = "<small>Some sightings have no dated account.</small>"
    shown = next((" · " + AGE_NAMES[a].lower() for a in art.AGES if plate == f"{art.PORTRAITS[key[0]]}-{a}"), "")
    study = "Study for the Bestiary" + shown
    if plate in art.FACES.get(key[0], {}).values():   # (he met its rarer face first: say so, or it reads as the usual one)
        study = f"As he first saw it, {date(art.faces_met(key[0], rows)[plate])}, in a rare dark mood"
    figure = f'<figure>{picture}<figcaption>{study}</figcaption></figure>' if picture else ""
    nav = (link(f"field-{(i - 1) % total}", "← Previous") + f"<span>{i+1} of {total}</span>"
           + link(f"field-{(i + 1) % total}", "Next →")) if total > 1 else ""
    back = link(f"field-{i}", "Back to the top ↑") if visits else ""
    return (f'<section class="folio" id="field-{i}"{(" hidden" if i else "")}>'
            f'<div class="turns">{nav}</div><div class="journal field-page">'
            f'<div class="portrait">{figure}<div><div class="rubric">Folio {i+1:02d}</div>'
            f'<h3>{words(title)}</h3><div class="dates">{"<br>".join(dates)}</div>{note}</div>{beside(key, plate, rows, book)}</div>'
            f'{marginalia(entry, plate, book)}{account}{gap}{timeline(visits)}'
            f'<footer>Dates in keep time · UTC−5</footer>{back}</div></section>')


def render(book, rows, name, diary=list):
    """diary: gives his public entries. Only asked when there is a being he has merely caught sight of."""
    catalogue = art.catalogue(book, rows)
    if not catalogue:
        return '<div class="muted">No beings recorded in the Bestiary yet.</div>'
    pages = histories(catalogue, rows)
    contents, leaves = [], []
    for i, record in enumerate(catalogue):
        plate, entry, key = record
        label = words(entry.get("name")) or "Not yet named"
        contents.append(link(f"field-{i}", f'{art.image(plate)}<span>{label}<small>Folio {i+1:02d}</small></span>'))
        leaves.append(leaf(i, len(catalogue), record, book, pages[key], words(name), rows, diary))
    return (f'<div class="bestiary"><details class="contents"><summary>Illustrated index</summary>'
            f'<div>{"".join(contents)}</div></details>{"".join(leaves)}</div>')
