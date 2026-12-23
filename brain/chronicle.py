"""The public archive. Never read the diary, visitor records or private memories here.

A small secondary index keeps objects that rotate out of the viewer, and one
plot sketch per recorded change. Only completed batches can extend the index.
Dates in storage are UTC. The journal uses the keep's clock for display.
"""
import datetime as dt
import json
from contextlib import suppress
from dataclasses import dataclass

UTC = dt.timezone.utc


def moment(value):
    try:
        stamp = dt.datetime.fromisoformat(value)
        if stamp.tzinfo and stamp.year > 1:
            return stamp.astimezone(UTC)
    except (TypeError, ValueError, OverflowError):
        pass
    return None


def public(row):
    return (isinstance(row, dict) and not any(row.get(k) for k in
            ("private", "held", "hidden", "visitor", "sender", "from", "rejected"))
            and row.get("public", True) is True and row.get("visibility", "public") == "public"
            and row.get("kind") != "visitor")


def rows(items):
    return (item for item in items if public(item)) if isinstance(items, list) else ()


def words(value, limit=100):
    return value.strip()[:limit] if isinstance(value, str) else ""


def plots(buildings, at):
    """Require a whole public survey. Never fill in missing plots from today."""
    if not isinstance(buildings, list):
        return None
    result = {}
    for b in buildings:
        if not public(b):
            return None
        plot, name, finish = b.get("plot"), words(b.get("name")), b.get("finished")
        if type(plot) is not int or plot not in range(7) or plot in result or not name:
            return None
        if "finished" not in b or (finish is not None and not (moment(finish) and moment(finish) <= at)):
            return None
        result[plot] = (name, moment(finish).isoformat() if finish else "")
    return tuple((plot, *result[plot]) for plot in sorted(result))


def extract(state):
    """Select fields from the same public export the viewer reads, never a preview merge."""
    if not public(state) or not public(state.get("identity")) or not public(state.get("keep")):
        return None
    born, at = moment(state["identity"].get("born")), moment(state.get("exported"))
    if not born or not at or at < born:
        return None
    keep = state["keep"]
    made = []
    for obj in rows(keep.get("objects")):
        stamp, name = moment(obj.get("made")), words(obj.get("name"), 60)
        if stamp and born <= stamp <= at and name:
            made.append((stamp.isoformat(), name, words(obj.get("about"), 160)))
    return born.isoformat(), at.isoformat(), made, plots(keep.get("buildings"), at)


def valid_index(data):
    """Refuse a damaged or unrelated file instead of republishing arbitrary fields."""
    if not isinstance(data, dict) or set(data) != {"born", "objects", "maps"}:
        return False
    born = moment(data["born"])
    if not born or not all(isinstance(data[k], list) for k in ("maps", "objects")):
        return False
    for row in data["objects"]:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            return False
        stamp, name, about = row
        if (not moment(stamp) or moment(stamp) < born or not words(name) or name != words(name, 60)
                or about != words(about, 160)):
            return False
    last = None
    for row in data["maps"]:
        if not isinstance(row, list) or len(row) != 2 or not isinstance(row[1], list):
            return False
        stamp, plan = moment(row[0]), row[1]
        if not stamp or stamp < born or last and stamp <= last:
            return False
        last = stamp
        if (not all(isinstance(p, list) and len(p) == 3 and type(p[0]) is int and p[0] in range(7)
                    and words(p[1]) and words(p[1]) == p[1] and (p[2] == "" or
                    moment(p[2]) and born <= moment(p[2]) <= stamp) for p in plan)
                or len({p[0] for p in plan}) != len(plan)):
            return False
    return True


def index_exports(states, previous=None):
    """Fold old public exports in time order. An absent survey differs from an empty yard."""
    if previous is not None and not valid_index(previous):
        raise ValueError("Invalid archive")
    data = previous or {}
    born = data.get("born")
    objects = {tuple(row) for row in data.get("objects", [])}
    maps = list(data.get("maps", []))
    for item in sorted(filter(None, map(extract, states)), key=lambda item: item[1]):
        birth, stamp, made, layout = item
        if born is None:
            born = birth
        if birth != born:
            continue
        objects.update(made)
        if layout is not None and all(not end or end >= birth for _, _, end in layout):
            plan = [list(row) for row in layout]
            if not maps or (stamp > maps[-1][0] and plan != maps[-1][1]):
                maps.append([stamp, plan])
    return {"born": born, "objects": [list(o) for o in sorted(objects)], "maps": maps}


def encode(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False) + "\n"


def read_index(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if valid_index(data) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def update_index(root, docs):
    """An optional website derivative. Never let a stale index interrupt a wake."""
    target = docs / "data/archive.json"
    old = root / "docs/data/archive.json"
    # The batch is disposable. Never truncate the previous index or install a partial write.
    source = docs / "data/state.json"
    if not source.is_file() or target == old:
        return
    pending = docs.parent / "archive.tmp"
    try:
        state = json.loads(source.read_text(encoding="utf-8"))
        before = old.read_text(encoding="utf-8") if old.exists() else ""
        if not extract(state):
            return
        after = encode(index_exports([state], json.loads(before) if before else None))
        if after != before:
            pending.write_text(after, encoding="utf-8")
            pending.replace(target)
    except (OSError, ValueError, TypeError, RecursionError):
        print("::warning::Archive unchanged. Check the saved public exports.")
    finally:
        with suppress(OSError):
            pending.unlink(missing_ok=True)


@dataclass(frozen=True, order=True)
class Entry:
    stamp: dt.datetime
    section: str
    label: str
    title: str
    text: str = ""
    plate: str = ""
    layout: tuple = ()
    # Stable identity for distinct works with the same date and title. Never rendered.
    key: str = ""


def timeline(now, identity, records, projects, writings, gallery, saved):
    """Only use dated, public fields. Names and project titles are current labels."""
    born = moment(identity.get("born")) if public(identity) else None
    events = set()

    def add(time, section, label, title, *args, **kw):
        stamp = moment(time)
        if stamp and (not born or stamp >= born) and stamp <= now and title:
            events.add(Entry(stamp, section, label, title, *args, **kw))

    if born:
        add(born.isoformat(), "Keep", "Awakening", "The first waking")
    for plate, entry in records:
        if public(entry) and type(entry.get("count")) is int and entry["count"] > 0:
            add(entry.get("first"), "Bestiary", "First recorded visit",
                words(entry.get("name")) or "Not yet named", plate=plate)
    for p in rows(projects):
        start, update = moment(p.get("started")), moment(p.get("updated"))
        name, slug = words(p.get("title")), words(p.get("slug"))
        if start and update and update < start:
            continue
        if slug:
            add(p.get("started"), "Works", "Workshop · begun", name, key=slug)
            if update and update != start:
                add(p.get("updated"), "Works", "Workshop · latest version", name,
                    words(p.get("about"), 300), key=slug)
    for w in rows(writings):
        body = words(w.get("text"), 2500)
        if body:
            add(w.get("time"), "Works", "Writing", words(w.get("title")), body)
    for g in rows(gallery):
        if words(g.get("file")).startswith("gallery/"):
            add(g.get("time"), "Works", "Drawing", words(g.get("title")), key=words(g["file"]))
    # A live viewer may contain a mid-wake preview. Completed buildings are
    # evidenced by a saved survey, never inferred from today's placements.
    if born and valid_index(saved) and moment(saved["born"]) == born:
        for stamp, name, about in saved["objects"]:
            add(stamp, "Works", "Craft", name, about)
        for stamp, plan in saved["maps"]:
            if moment(stamp) > now:
                continue
            for plot, name, finished in plan:
                add(finished, "Keep", "Building completed", name, key=str(plot))
            add(stamp, "Keep", "Recorded layout", "The building plots",
                layout=tuple(sorted(tuple(p) for p in plan)))
    return sorted(events)
