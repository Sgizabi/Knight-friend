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
KEEP_MOST = 400     # people remembered (see update for who is forgotten first)
LATEST_KEPT = 100   # of those, the latest to come always have a place, so someone new can still become known
DEEDS_TOLD = 10     # different things from one visit he is told about at most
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


def deed(event, gifts=None, games=None, fire=None):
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
    if kind == "sit":
        return "sat with you by the fire"
    return "came by"


def name_in(event, games=None, parse_help=None, fire=None):
    """The (already screened) name a visit carried, if any."""
    kind, item = event.get("kind"), event.get("item") or ""
    try:
        if kind == "help" and parse_help:
            return (parse_help(item) or (None, None, None))[2]
        if kind == "game" and games:
            return (games.parse_item(item) or {}).get("name") or None
        if kind == "sit" and fire:
            return (fire.parse_item(item) or {}).get("name") or None
    except (TypeError, KeyError):
        return None
    return None


FIRE_NOTES, FIRE_TOLD = 40, 5      # their answers at his fire kept per person; sittings remembered


def fire_update(rec, item, at, fire):
    """A sitting by his fire (fireside.parse_item): the questions he asked them, what they answered (a plain
    note each; a callback's new note goes beside the old one, which is marked as brought back), and what
    they did there. Only ids and the deck's own words: nothing they typed, nothing he said."""
    s = fire.parse_item(item) if fire else None
    if not s:
        return
    day = _day(at)
    f = rec.setdefault("fire", {"asked": {}, "notes": [], "told": []})
    for a in s["answers"]:
        if a["q"] == "cb":
            old = next((n for n in f["notes"] if n.get("q") == a["of"] and n.get("r") == a["or"]), None)
            f["asked"][f"cb:{a['of']}-{a['or']}"] = day
            if old:
                old["cb"] = True
            note = fire.note_of(a, (old or {}).get("note", ""))
            if note:
                f["notes"].append({"q": "cb", "of": a["of"], "r": a["r"], "day": day, "note": note[:NOTE_CHARS]})
        else:
            f["asked"][a["q"]] = day
            note = fire.note_of(a)
            if note:
                f["notes"] = [n for n in f["notes"] if not (n.get("q") == a["q"] and n.get("r") == a["r"])]
                f["notes"].append({"q": a["q"], "r": a["r"], "day": day, "note": note[:NOTE_CHARS]})
    f["notes"] = f["notes"][-FIRE_NOTES:]
    did = [p for p in s["asked"] if p != "quiet"]
    if did:
        f["told"] = (f["told"] + [{"day": day, "did": did}])[-FIRE_TOLD:]


def update(world, events, describe, name_of, fire=None):
    """Note each visit against its visitor. describe(event) -> a few words; name_of(event) -> a
    name or None. Visits with no fingerprint (old pages, the game stone's own runs) are skipped.
    fire: the fireside module, so a sitting's answers are kept (fire_update)."""
    data = load(world)
    people = data.setdefault("people", {})
    seen = set()
    for e in events:
        who = e.get("who") or ""
        if not isinstance(who, str) or not WHO.fullmatch(who):
            continue
        at = dt.datetime.fromisoformat(e["time"])
        rec = people.setdefault(who, {"first": e["time"], "last": e["time"], "visits": 0, "days": [],
                                      "did": {}, "times": {}, "names": [], "since": [], "call": "", "note": ""})
        rec["visits"] += 1
        rec["last"] = max(rec["last"], e["time"])
        day = _day(at)
        # A first visit can wait days for a return. Keep earlier deeds in the
        # totals, but only describe the newest batch/day as recent.
        if who not in seen or day not in rec["days"]:
            rec["since"] = []
            seen.add(who)
        if day not in rec["days"]:
            rec["days"] = (rec["days"] + [day])[-DAYS_KEPT:]
        what = describe(e)
        rec["did"][what] = rec["did"].get(what, 0) + 1
        part = _part(at)
        rec["times"][part] = rec["times"].get(part, 0) + 1
        name = name_of(e)
        if name and name not in rec["names"]:
            rec["names"] = (rec["names"] + [name])[-3:]
        rec["since"] = rec["since"] + [what]     # the whole visit: lines() tells earlier deeds apart by it
        rec["pending"] = e["time"]
        if e.get("kind") == "sit":
            fire_update(rec, e.get("item"), at, fire)
    if len(people) > KEEP_MOST:
        # The latest to come stay. Of the rest, those who came on the fewest days go first (the longest gone
        # among them), and people he has noted himself go last.
        def hold(who):
            rec = people[who]
            return bool(rec.get("note") or rec.get("call")), len(rec.get("days") or []), rec["last"]
        earlier = sorted(people, key=lambda w: people[w]["last"], reverse=True)[LATEST_KEPT:]
        for who in sorted(earlier, key=hold)[:len(people) - KEEP_MOST]:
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
             if WHO.fullmatch(who) and rec.get("pending") and len(rec.get("days", [])) >= REGULAR_DAYS]
    ready.sort(key=lambda wr: (len(wr[1]["days"]), wr[1]["last"]), reverse=True)
    return [(LABELS[i], who, rec) for i, (who, rec) in enumerate(ready[:PER_WAKE])]


def _when(rec):
    times = rec.get("times") or {}
    if not times:
        return ""
    top = max(times, key=times.get)
    total = sum(times.values())
    words = {"morning": "in the morning", "afternoon": "in the afternoon", "evening": "in the evening", "night": "at night"}
    return f", mostly {words[top]}" if total >= 3 and times[top] / total >= 0.6 else ""


def day_count(rec):
    """Only the most recent visiting days are retained."""
    n = len(rec["days"])
    return f"at least {n}" if n >= DAYS_KEPT else str(n)


def lines(chosen):
    """The few people who came again, as plain facts and his own last note on them."""
    out = []
    for label, _, rec in chosen:
        first = dt.datetime.fromisoformat(rec["first"]) - dt.timedelta(hours=5)
        called = f"you call them '{rec['call']}'" if rec.get("call") else "you haven't a name for them yet"
        given = f"; they've given the name {', '.join(rec['names'])}" if rec.get("names") else ""
        now_did = list(dict.fromkeys(rec.get("since") or []))
        if len(now_did) > DEEDS_TOLD:
            now_did = now_did[:DEEDS_TOLD] + ["did a few other things"]
        before = {k: v - (rec.get("since") or []).count(k) for k, v in (rec.get("did") or {}).items()}
        before = [f"{k}" + (f" (x{v})" if v > 1 else "") for k, v in sorted(before.items(), key=lambda kv: -kv[1]) if v > 0][:5]
        note = f"\n  Your note on them: \"{rec['note']}\"" if rec.get("note") else ""
        told = [n["note"] for n in ((rec.get("fire") or {}).get("notes") or [])[-3:] if n.get("note")]
        if told:
            note = f"\n  By your fire they told you: {'; '.join(told)}." + note
        out.append(f"- [{label}] ({called}{given}): came on {day_count(rec)} different days since "
                   f"{first.strftime('%b %d').replace(' 0', ' ')}{_when(rec)}. Recently they "
                   f"{', '.join(now_did) or 'came by'}." + (f" Before: {'; '.join(before)}." if before else "")
                   + note)
    return "\n".join(out)


def unlabel(value, chosen, key=""):
    """His reply without the private [A] labels: what he calls that visitor, the name they gave, or
    'a visitor'. The label in a note's "who" stays, since settle() needs it."""
    if isinstance(value, dict):
        return {k: v if k == "who" else unlabel(v, chosen, k) for k, v in value.items()}
    if isinstance(value, list):
        return [unlabel(v, chosen, key) for v in value]
    if not isinstance(value, str):
        return value
    here = "".join(label for label, _, _ in chosen)
    if here:                                      # "[A, B]" is "[A] and [B]"
        value = re.sub(rf"(?<![\w\])])\[[{here}](?:\s*(?:,|&|and)\s*[{here}])+\]",
                       lambda m: " and ".join(f"[{l}]" for l in re.findall(rf"[{here}]", m[0])), value)
    for label, _, rec in chosen:
        tag = rf"(?<![\w\])])\[{label}\]"
        if key == "call" and re.fullmatch(tag, value.strip()):
            return ""                             # a label is no name for anyone
        names = [n for n in [rec.get("call"), *reversed(rec.get("names") or [])] if n]
        for name in names:                        # "[A] Mia" and "Mia [A]" already say who
            value = re.sub(rf"{tag}[\s,:]*(?={re.escape(name)}(?!\w))", "", value, flags=re.I)
            value = re.sub(rf"(?<!\w)({re.escape(name)})\s*{tag}", r"\1", value, flags=re.I)
        if not names:                             # "the visitor [A]" needs no second "visitor"
            value = re.sub(rf"\b(visitor)\s+{tag}", r"\1", value, flags=re.I)
        stand_in = names[0] if names else "a visitor"
        value = re.sub(rf"(^|[.!?]\s+){tag}", lambda m: m[1] + stand_in[0].upper() + stand_in[1:], value)
        value = re.sub(tag, lambda m: stand_in, value)
    return value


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
