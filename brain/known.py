"""Being known: people who keep coming by the gate leave a small impression in his memory.

Who is who: the home page keeps a long random secret in each visitor's cookie and sends only a
keyed fingerprint of it with every visit (12 hex characters, the "who"). The key lives only in the
page's secrets, so a fingerprint copied from the public visit list can't be used to visit as
someone else. Nothing here knows anything about the person beyond what they did at the gate.

The guards (keeper, 2026-12-11), so it never reshapes who he is:
1. Impressions live here (world/known.json), apart from his character sheet and self-description;
   condense (where he rewrites his own story) never reads them.
2. His notes are in his own words, about what they did; he is never told how to feel about anyone.
3. Only people who came since he last looked enter his thoughts, PER_WAKE at most (regulars first);
   the others wait (WAIT_DAYS), so his own life keeps its room.
4. It rides on the fingerprint, never on a name: two visitors who both call themselves Mia are two
   people to him.
"""

import datetime as dt
import json
import re

PER_WAKE = 3        # people who enter his thoughts in one wake-up
WAIT_DAYS = 3       # someone who came but didn't get a moment waits this long for one
REGULAR_DAYS = 2    # came on this many different days: someone he might know by now
KEEP_MOST = 400     # people remembered (the longest gone are forgotten first)
DAYS_KEPT = 30      # distinct visiting days remembered per person
NOTE_CHARS, CALL_CHARS = 160, 40
WHO = re.compile(r"^[0-9a-f]{12}$")
LABELS = "ABCDEFGH"


def _day(at):
    return (at - dt.timedelta(hours=5)).strftime("%Y%m%d")      # the keeper's date (US Eastern)


def _part(at):
    h = (at - dt.timedelta(hours=5)).hour
    return "morning" if 5 <= h < 12 else "afternoon" if 12 <= h < 18 else "evening" if 18 <= h < 22 else "night"


def load(world):
    try:
        return json.loads((world / "known.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"people": {}}


def save(world, data):
    (world / "known.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def deed(event, gifts=None, games=None, portraits=None):
    """What a visit was, in a few plain words (for his thoughts)."""
    kind, item = event.get("kind"), event.get("item") or ""
    if kind == "knock":
        return "knocked"
    if kind == "candle":
        return "lit a candle in your window"
    if kind == "gift":
        return "left " + (gifts or {}).get(item, ("something",))[0]
    if kind == "question":
        return "left a question card"
    if kind == "answer":
        return "answered your question at the gate"
    if kind == "help":
        return "helped from outside the walls when a being came"
    if kind == "game" and games:
        g = games.parse_item(item)
        if g:
            how = {"won": "you won", "lost": "they won", "drew": "a draw", "left": "they left early"}[g["result"]]
            return f"played {games.GAMES[g['game']]['name']} with you ({how})"
    if kind == "portrait" and portraits:
        p = portraits.parse(":".join(item.split(":")[:2]))    # (the picks; a name is told apart)
        return "asked for their portrait" + (f" ({portraits.short(p)})" if p else "")
    return "came by"


def name_in(event, games=None, portraits=None, parse_help=None, name_ok=None):
    """The (already screened) name a visit carried, if any."""
    kind, item = event.get("kind"), event.get("item") or ""
    try:
        if kind == "help" and parse_help:
            return (parse_help(item) or (None, None, None))[2]
        if kind == "game" and games:
            return (games.parse_item(item) or {}).get("name") or None
        if kind == "portrait" and portraits:
            return (portraits.parse(item, name_ok) or {}).get("name")
    except (TypeError, KeyError):
        return None
    return None


def update(world, events, describe, name_of):
    """Note each visit against its visitor. describe(event) -> a few words; name_of(event) -> a
    name or None. Visits with no fingerprint (old pages, the game stone's own runs) are skipped."""
    data = load(world)
    people = data.setdefault("people", {})
    for e in events:
        who = e.get("who") or ""
        if not WHO.fullmatch(who):
            continue
        at = dt.datetime.fromisoformat(e["time"])
        rec = people.setdefault(who, {"first": e["time"], "last": e["time"], "visits": 0, "days": [],
                                      "did": {}, "times": {}, "names": [], "since": [], "call": "", "note": ""})
        rec["visits"] += 1
        rec["last"] = max(rec["last"], e["time"])
        day = _day(at)
        if day not in rec["days"]:
            rec["days"] = (rec["days"] + [day])[-DAYS_KEPT:]
        what = describe(e)
        rec["did"][what] = rec["did"].get(what, 0) + 1
        part = _part(at)
        rec["times"][part] = rec["times"].get(part, 0) + 1
        name = name_of(e)
        if name and name not in rec["names"]:
            rec["names"] = (rec["names"] + [name])[-3:]
        rec["since"] = (rec["since"] + [what])[-6:]
        rec["pending"] = e["time"]
    if len(people) > KEEP_MOST:
        for who in sorted(people, key=lambda w: people[w]["last"])[:len(people) - KEEP_MOST]:
            del people[who]
    save(world, data)


def for_thoughts(world, now):
    """Who enters his thoughts this wake-up: people he has seen on REGULAR_DAYS+ different days who
    came since he last thought of them, regulars first, PER_WAKE at most. [(label, who, record)].
    Anyone still waiting past WAIT_DAYS is let go (they'll be back in his thoughts when they come again)."""
    data = load(world)
    cutoff = (now - dt.timedelta(days=WAIT_DAYS)).isoformat()
    changed = False
    for rec in data.get("people", {}).values():
        if rec.get("pending") and rec["pending"] < cutoff:
            rec["pending"], rec["since"], changed = None, [], True
    if changed:
        save(world, data)
    ready = [(who, rec) for who, rec in data.get("people", {}).items()
             if rec.get("pending") and len(rec.get("days", [])) >= REGULAR_DAYS]
    ready.sort(key=lambda wr: (len(wr[1]["days"]), wr[1]["last"]), reverse=True)
    return [(LABELS[i], who, rec) for i, (who, rec) in enumerate(ready[:PER_WAKE])]


def _when(rec):
    times = rec.get("times") or {}
    if not times:
        return ""
    top = max(times, key=times.get)
    total = sum(times.values())
    words = {"morning": "in the morning", "afternoon": "in the afternoon", "evening": "in the evening", "night": "at night"}
    return f", mostly {words[top]}" if times[top] / total >= 0.6 and total >= 3 else ", at all hours"


def lines(chosen):
    """The few people who came again, as plain facts and his own last note on them."""
    out = []
    for label, _, rec in chosen:
        first = dt.datetime.fromisoformat(rec["first"]) - dt.timedelta(hours=5)
        called = f"you call them '{rec['call']}'" if rec.get("call") else "you haven't a name for them yet"
        given = f"; they've given the name {', '.join(rec['names'])}" if rec.get("names") else ""
        now_did = list(dict.fromkeys(rec.get("since") or []))
        before = {k: v - (rec.get("since") or []).count(k) for k, v in (rec.get("did") or {}).items()}
        before = [f"{k}" + (f" (x{v})" if v > 1 else "") for k, v in sorted(before.items(), key=lambda kv: -kv[1]) if v > 0][:5]
        note = f"\n  Your note on them: \"{rec['note']}\"" if rec.get("note") else ""
        out.append(f"- [{label}] ({called}{given}): came on {len(rec['days'])} different days since "
                   f"{first.strftime('%b %d').replace(' 0', ' ')}{_when(rec)}. This time they "
                   f"{', '.join(now_did) or 'came by'}." + (f" Before: {'; '.join(before)}." if before else "")
                   + note)
    return "\n".join(out)


def settle(world, chosen, notes, now):
    """After he has thought of them: their moment is used, and any note he made is kept.
    notes: [{"who": "A", "call": "", "note": ""}] from his reply (anything else is ignored)."""
    if not chosen:
        return []
    data = load(world)
    people = data.get("people", {})
    by_label = {label: who for label, who, _ in chosen}
    kept = []
    for n in notes or []:
        if not isinstance(n, dict):
            continue
        who = by_label.get(str(n.get("who") or "").strip().strip("[]").upper())
        if not who or who not in people:
            continue
        note = re.sub(r"\s+", " ", str(n.get("note") or "")).strip()[:NOTE_CHARS]
        call = re.sub(r"\s+", " ", str(n.get("call") or "")).strip().strip("'\"")[:CALL_CHARS]
        if note:
            people[who]["note"], people[who]["noted"] = note, now.replace(microsecond=0).isoformat()
        if call:
            people[who]["call"] = call
        if note or call:
            kept.append((who, call, note))
    for who in by_label.values():
        if who in people:
            people[who]["pending"], people[who]["since"] = None, []
    save(world, data)
    return kept
