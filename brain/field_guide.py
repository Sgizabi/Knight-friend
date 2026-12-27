"""Read-only selection of field illustrations. No encounter or visitor lookups."""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

import animals
import creatures
import neighbours

ART = Path(__file__).with_name("plates")
# Pencil and watercolour pages (keeper, 2026-12-22). Only beings he has met are in the project:
# add each new one here when he meets it, so the files never give a surprise away.
PAGES = Path(__file__).parent.parent / "docs" / "plates"
BASE = ""  # where the website serves docs/ (set by streamlit_app)
# Bestiary records are by kind, not by variant. Use one representative
# illustration unless the record itself identifies a particular design.
REPRESENTATIVE = dict(parent="neighbours-parent2", jester="jester-friendly",
                      knight="knight-talk", traveller="traveller", pedlar="pedlar")
PORTRAITS = {key: REPRESENTATIVE.get(key, spec.get("render", key))
             for key, spec in creatures.KINDS.items() if key in creatures.RELEASED}
PORTRAITS.update({key: "animals-" + key for key in animals.KINDS})


def witnessed(entry):
    # The knight can write a name or a note before the first visit is counted.
    return isinstance(entry, dict) and (
        bool(str(entry.get("note") or "").strip() or str(entry.get("name") or "").strip())
        or bool(entry.get("first") or entry.get("last"))
        or (isinstance(entry.get("count"), int) and entry["count"] > 0))


def recognised_costumes(book):
    costumes = (book.get("neighbours") or {}).get("costumes") or {}
    seen = [k for k in neighbours.COSTUMES if witnessed(costumes.get(k))]
    return ["neighbours-" + k for k in sorted(seen, key=lambda k: costumes[k].get("last") or "", reverse=True)]


def last_came(book, plate):
    """(costume, the start of its latest visit, who shared that visit). By costume, since the children take
    a new name every time. A visit's start is the same for all who came, so company is only what is on record."""
    costumes = book["neighbours"]["costumes"]
    key = plate.removeprefix("neighbours-")
    last = costumes[key].get("last") or ""
    company = ["the " + neighbours.COSTUMES[k][2] for k in neighbours.COSTUMES
               if last and k != key and witnessed(costumes.get(k)) and costumes[k].get("last") == last]
    parent = (book.get("kinds") or {}).get("parent")
    if last and witnessed(parent) and last in (parent.get("first"), parent.get("last")):
        company.insert(0, "the Parent")
    return neighbours.COSTUMES[key][2], last, company


def catalogue(book):
    """Keep exact identities for the journal, even when two entries look alike."""
    rows = []
    try:
        step = int(book.get("step") or 0)
    except (ValueError, TypeError):
        step = 0
    for key, entry in (book.get("kinds") or {}).items():
        if key not in PORTRAITS or not witnessed(entry):
            continue
        plate = PORTRAITS[key]
        if key in ("bloom", "warden") and step < 2:
            plate += "-closed"  # match the two visibility switches in creatures.js
        if key == "neighbours":
            seen = recognised_costumes(book)
            if seen:
                plate = seen[0]
        rows.append((plate, entry, (key, None)))
    for person, entry in (book.get("people") or {}).items():
        key, _, form = person.partition("-")
        if key not in PORTRAITS or key not in creatures.ROAD or not witnessed(entry):
            continue
        plate = PORTRAITS[key]
        forms = creatures.KINDS[key].get("forms") or {}
        if key == "traveller":  # the record's key has no trade, but his name for them may
            form = next((f for f in forms if f in str(entry.get("name") or "").lower()), "")
        if key != "knight" and form in forms:
            plate += "-" + form
        rows.append((plate, entry, (key, person)))
    return sorted(rows, key=lambda row: row[1].get("last") or row[1].get("first") or "~", reverse=True)


def records(book):
    return [(plate, entry) for plate, entry, _ in catalogue(book)]


def page(plate):
    """The address of its journal page, or "" when there is none."""
    return f"{BASE}plates/{plate}.webp" if BASE and (PAGES / (plate + ".webp")).is_file() else ""


def image(plate, title=""):
    """A journal page if there is one (loaded only when it scrolls into view), else the older drawing.
    With a title, the page opens full size."""
    address = page(plate)
    if not address:
        return drawing(plate)
    picture = f'<img class="plate page" loading="lazy" alt="{escape(title and "Drawing: " + title)}" src="{escape(address)}">'
    return (f'<a class="plate-link" href="{escape(address)}" target="_blank" rel="noopener">{picture}</a>'
            if title else picture)


@lru_cache(maxsize=128)
def drawing(plate):
    file = ART / (plate + ".svg")
    if not file.is_file():
        return ""
    data = b64encode(file.read_bytes()).decode("ascii")
    return f'<img class="plate" loading="lazy" alt="" src="data:image/svg+xml;base64,{data}">'
