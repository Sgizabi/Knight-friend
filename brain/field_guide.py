"""Read-only selection of field illustrations. No encounter or visitor lookups."""
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

import animals
import creatures
import neighbours

ART = Path(__file__).with_name("plates")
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


def records(book):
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
        rows.append((plate, entry))
    for person, entry in (book.get("people") or {}).items():
        key, _, form = person.partition("-")
        if key not in PORTRAITS or key not in creatures.ROAD or not witnessed(entry):
            continue
        plate = PORTRAITS[key]
        if key == "pedlar" and form in creatures.KINDS[key]["forms"]:
            plate += "-" + form
        rows.append((plate, entry))
    return sorted(rows, key=lambda row: row[1].get("last") or row[1].get("first") or "~", reverse=True)


@lru_cache(maxsize=128)
def image(plate):
    file = ART / (plate + ".svg")
    if not file.is_file():
        return ""
    data = b64encode(file.read_bytes()).decode("ascii")
    return f'<img class="plate" loading="lazy" alt="" src="data:image/svg+xml;base64,{data}">'
