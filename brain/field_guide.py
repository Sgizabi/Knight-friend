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
AGES = ("young", "old")
# The young and old ones he met before the log kept an age (it does since living.py writes one).
MET_AGES = {"larva-202612070323": "old", "glassbeak-202612131714": "old",
            "bellcrab-202612281632": "young", "bentone-202612310327": "old"}

# A being whose face changes with its mood: {kind: {mood: picture}}. Any other mood wears the face in REPRESENTATIVE.
FACES = {"jester": {"hostile": "jester-hostile"}}
# Its two visits before the log kept a mood (it does since living.py writes one).
MET_MOODS = {"jester-202612151812": "hostile", "jester-202612240327": "cheeky"}


def witnessed(entry):
    # The knight can write a name or a note before the first visit is counted.
    return isinstance(entry, dict) and (
        bool(str(entry.get("note") or "").strip() or str(entry.get("name") or "").strip())
        or bool(entry.get("first") or entry.get("last"))
        or (isinstance(entry.get("count"), int) and entry["count"] > 0))


def in_sight(row):
    """The steps of a logged visit he answered with the being itself before him. Signs alone don't count."""
    steps = row.get("steps") if isinstance(row, dict) else None
    if not isinstance(steps, list) or row.get("slept") or row.get("seen") is False:
        return []
    return [s for s in steps if isinstance(s, dict) and s.get("choice") and not s.get("signs")]


def age(row):
    """"young", "old", or "" for a grown one: what he was told when it came into sight."""
    found = row.get("age") or MET_AGES.get(str(row.get("id")))
    return found if found in AGES else ""


def ages_met(rows):
    """{kind: {age: the first time he saw one that age}}. People are left out: each has an entry of their own."""
    met = {}
    for row in rows:
        if in_sight(row) and isinstance(row.get("kind"), str) and not row.get("person"):
            met.setdefault(row["kind"], {}).setdefault(age(row), row.get("time"))
    return met


def faces_met(kind, rows):
    """{picture: the first time he saw that face}, in the order he met them. A visit whose mood isn't known is left out."""
    met = {}
    for row in rows if kind in FACES else ():
        if not in_sight(row) or row.get("kind") != kind:
            continue
        mood = row.get("mood") or MET_MOODS.get(str(row.get("id")))
        if isinstance(mood, str) and mood in (creatures.KINDS[kind].get("forms") or {}):
            face = FACES[kind].get(mood, PORTRAITS[kind])
            if drawn(face):
                met.setdefault(face, row.get("time"))
    return met


def last_face(plate, rows):
    """The face a being wore when he last met it, for showing beside his latest note; else the picture as it is."""
    kind = next((k for k in FACES if plate in (PORTRAITS[k], *FACES[k].values())), None)
    return next((face for row in reversed(rows) for face in faces_met(kind, [row])), plate) if kind else plate


def drawn(plate):
    return (PAGES / (plate + ".webp")).is_file()


def other_ages(key, plate, rows):
    """[(age, picture, when)] for the ages he has met that the main picture doesn't show."""
    kind, person = key
    met = {} if person else ages_met(rows).get(kind, {})
    return [(a, f"{PORTRAITS[kind]}-{a}", met[a]) for a in AGES
            if a in met and plate != f"{PORTRAITS[kind]}-{a}" and drawn(f"{PORTRAITS[kind]}-{a}")]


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


def with_parent(book):
    """[(costume, picture, when)] for the children who came along when he saw the Parent. The book keeps only each
    costume's latest visit, so a child who has come again since, without the Parent, is no longer listed."""
    parent = (book.get("kinds") or {}).get("parent")
    if not witnessed(parent):
        return []
    costumes = (book.get("neighbours") or {}).get("costumes") or {}
    days = [d for d in (parent.get("first"), parent.get("last")) if d]
    return sorted(((neighbours.COSTUMES[k][2], "neighbours-" + k, costumes[k]["last"]) for k in neighbours.COSTUMES
                   if witnessed(costumes.get(k)) and costumes[k].get("last") in days and drawn("neighbours-" + k)),
                  key=lambda child: child[2])


def catalogue(book, log=()):
    """Keep exact identities for the journal, even when two entries look alike.
    log: his encounters. A kind he has only met young or old is shown that way, once there is a picture.
    One whose face changes with its mood is shown with the face he saw first (keeper, 2027-01-02).
    The latest seen come first, but those he has met before those he has only caught sight of."""
    rows, met = [], ages_met(log)
    faced = {(r["kind"], r.get("person")) for r in log if in_sight(r) and isinstance(r.get("kind"), str)
             and isinstance(r.get("person"), (str, type(None)))}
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
        elif key in FACES:
            plate = next(iter(faces_met(key, log)), plate)
        elif key in met and "" not in met[key]:
            plate = next((p for p in (f"{plate}-{a}" for a in met[key]) if drawn(p)), plate)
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
    return sorted(rows, key=lambda row: (row[2] in faced, row[1].get("last") or row[1].get("first") or "~"), reverse=True)


def records(book, log=()):
    return [(plate, entry) for plate, entry, _ in catalogue(book, log)]


def page(plate):
    """The address of its journal page, or "" when there is none."""
    return f"{BASE}plates/{plate}.webp" if BASE and drawn(plate) else ""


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
        file = ART / (plate.removesuffix("-young").removesuffix("-old") + ".svg")   # (no older drawing has an age)
    if not file.is_file():
        return ""
    data = b64encode(file.read_bytes()).decode("ascii")
    return f'<img class="plate" loading="lazy" alt="" src="data:image/svg+xml;base64,{data}">'
