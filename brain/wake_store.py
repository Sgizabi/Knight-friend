"""Single-writer wake storage. Git publishes a whole wake, never half of one."""
import json
import shutil


def json_line(value):
    """Keep Unicode prose on one physical line even for older splitlines readers."""
    return json.dumps(value, ensure_ascii=False).translate(
        {0x85: r"\u0085", 0x2028: r"\u2028", 0x2029: r"\u2029"}) + "\n"


def read(path, default):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default
    except ValueError:
        raise ValueError(f"Damaged {path.name}. Restore a verified save before continuing.") from None
    if not isinstance(value, type(default)):
        raise ValueError(f"Wrong format in {path.name}")
    return value


def validate(world):
    """Reject damaged inputs before a writer (including a legacy forgiving reader) runs."""
    lists = {"recent.json", "gallery.json", "gate.json", "gifts.json"}
    data = {p.name: read(p, [] if p.name in lists else {}) for p in world.glob("*.json")}
    identity = data.get("identity.json", {})
    if "identity.json" in data and not (isinstance(identity.get("name"), str) and identity["name"].strip()):
        raise ValueError("Missing name in identity.json")
    if not identity and (data.keys() - {"meta.json", "usage.json", "test_usage.json", "health.json"}
                         or any(world.glob("*.jsonl"))):
        raise ValueError("Missing identity.json in existing world")
    if identity:
        required = {"keep.json": {"repairs", "objects"}, "needs.json": {"rest", "spirit", "warmth", "inspiration"}}
        if identity.get("wakeups") or identity.get("last_wake"):
            required.update({"memory.json": {"interests", "projects"}, "usage.json": {"date", "tokens", "wakeups"},
                             "plan.json": {"start", "steps"}})
        for name, keys in required.items():
            if not keys <= data.get(name, {}).keys():
                raise ValueError(f"Missing or incomplete {name}. Restore a verified save.")
        if not (world / "diary.jsonl").is_file() or not (world / "diary.jsonl").stat().st_size:
            raise ValueError("Missing or empty diary.jsonl")
    for path in world.glob("*.jsonl"):
        with path.open(encoding="utf-8") as rows:
            for number, line in enumerate(rows, 1):
                try:
                    row = json.loads(line)
                    if not isinstance(row, dict) or (path.name == "diary.jsonl" and not {"time", "text"} <= row.keys()):
                        raise ValueError
                except ValueError:
                    raise ValueError(f"Damaged {path.name} line {number}") from None
    for path in (world / "inbox").glob("*.json"):
        read(path, {})


def stage(root, work):
    """Keep in-progress writes and consumed letters outside the published tree."""
    for folder in ("world", "docs/gallery", "docs/workshop"):
        if (root / folder).exists():
            shutil.copytree(root / folder, work / folder)
    (work / "world").mkdir(exist_ok=True)
    return {p.name for p in (work / "world/inbox").glob("*.json")}


def prepare(root, work, inbox):
    """Only a completed batch is eligible for recovery. Leave new arrivals untouched."""
    validate(work / "world")
    for name in inbox:
        if not (work / "world/inbox" / name).exists():
            (work / "read").mkdir(exist_ok=True)
            (work / "read" / name).touch()
    for path in list(work.rglob("*")):
        if path.is_file():
            dest = root / path.relative_to(work)
            if dest.is_file() and dest.read_bytes() == path.read_bytes():
                path.unlink()
    work.rename(root / ".knight-ready")


def recover(root):
    """Finish any interrupted installation before deciding whether another wake is due."""
    ready = root / ".knight-ready"
    if not ready.exists():
        return False
    for folder in ("world", "docs"):
        for path in sorted((ready / folder).rglob("*")):
            if path.is_file():
                dest = root / path.relative_to(ready)
                dest.parent.mkdir(parents=True, exist_ok=True)
                path.replace(dest)
    for item in (ready / "read").glob("*.json"):
        (root / "world/inbox" / item.name).unlink(missing_ok=True)
    shutil.rmtree(ready)
    return True
