"""Gifts kept at the gate. Arrival facts come only from accepted visits."""
from collections import Counter
import re

import known
import visitors

KEPT = 40  # existing gift pile limit
SHOWN = 3  # rotate a few references through the decision, without another call
LEDGES = ("bookshelf", "workbench")


def receive(gifts, arrivals, memory):
    """Number each physical gift once in the same wake as the visit boundary.

    Local numbers outlast changes of position and don't expose workflow IDs.
    Leave pre-existing unnumbered gifts alone, even if a deed looks identical.
    """
    number = max([memory.get("gift_serial", 0)] + [g.get("number", 0) for g in gifts
                                                  if type(g.get("number")) is int])
    kept = [g.copy() for g in gifts]
    for event in arrivals:
        if event["item"] == "log":  # already went on the fire
            continue
        number += 1
        gift = {"item": event["item"], "time": event["time"], "number": number}
        who = event.get("who")
        if isinstance(who, str) and known.WHO.fullmatch(who):
            gift["who"] = who
        kept.append(gift)
        memory["gift_serial"] = number
    # A displayed object cannot quietly disappear when another gift arrives.
    if len(kept) > KEPT:
        shown = displayed(kept)
        clear_conflicts(kept, shown)
        stored = [g for g in kept if g not in shown.values()]
        for gift in stored[:len(kept) - KEPT]:
            kept.remove(gift)
    return kept


def references(gifts):
    """Only unambiguous objects can serve as references. Never match on prose."""
    counts = Counter(g["number"] for g in gifts if type(g.get("number")) is int)
    return {f"{g['item']}-{g['number']}": g for g in gifts
            if type(g.get("number")) is int and g["number"] > 0 and counts[g["number"]] == 1
            and g["item"] in visitors.GIFTS and g["item"] != "log"}


def displayed(gifts):
    """A ledge holds one unambiguous gift. Conflicting claims stay off view."""
    claims = [g for g in references(gifts).values() if g.get("display") in LEDGES]
    counts = Counter(g["display"] for g in claims)
    return {g["display"]: g for g in claims if counts[g["display"]] == 1}


def clear_conflicts(gifts, shown):
    # Before changing membership, don't let a damaged claim spring back to life
    # when its rival moves elsewhere or ages out.
    for gift in gifts:
        if gift not in shown.values():
            gift.pop("display", None)


def view(gifts):
    """Keep private fields out of the scene. Each row belongs to just one place."""
    shown = displayed(gifts)
    return {"gift_count": len(gifts),
            "gifts": [g["item"] for g in gifts if g not in shown.values()][-24:],
            "display": {place: g["item"] for place, g in shown.items()}}


def description(gift, recognised):
    """Use the same temporary attribution in choice and reflection, never in a file."""
    # Forgetting a visitor and meeting them afresh must not restore an older link.
    source = next((f" from [{label}]" for label, who, rec in recognised
                   if who == gift.get("who") and rec["first"] <= gift["time"]), " from the gate")
    return visitors.GIFTS[gift["item"]][0] + source


def impression(text):
    """His own few words on an object, or "" when he left them out in so many words (or it isn't words at all)."""
    if not isinstance(text, str):
        return ""
    said = re.sub(r"\s+", " ", text).strip().strip("*_\"' ")[:120].strip()
    plain = re.sub(r"[^\w ]", "", said).strip().lower()
    return "" if plain in ("", "none", "omit", "omitted", "na", "no impression", "nothing") else said


def options(gifts, after, recognised):
    # Advance only on eligible wakes. Number order survives a return to storage.
    choices = sorted(references(gifts).items(), key=lambda pair: pair[1]["number"])
    if not choices:
        return {}, "", after
    shown = displayed(gifts)
    stored = [(key, g) for key, g in choices if g not in shown.values()]
    start = next((i for i, (_, g) in enumerate(stored) if g["number"] > after), 0)
    batch = (stored[start:] + stored[:start])[:SHOWN]
    offered = dict(batch)
    # Both displayed pieces remain reachable even when the pile is full.
    offered.update({key: g for key, g in choices if g in shown.values()})
    lines = ["Gifts (keys for selection only). Optional with any activity: arrange = [] for no "
             "change or [key, destination]. Use 'bookshelf' or 'workbench' to display or move "
             "one gift to an empty spot (one per place), 'store' to put it away. For 'draw', "
             "'craft' or an existing pastime of your own, reference may be one exact key to "
             "have that gift by you to look at without using it up. Otherwise leave it empty."]
    for key, gift in offered.items():
        where = gift["display"] if gift in shown.values() else "stored"
        lines.append(f"{key}: {description(gift, recognised)} ({where})")
    return offered, "\n".join(lines), batch[-1][1]["number"] if batch else after


def arrange(gifts, key, selected, destination):
    """Recheck origin and location after the activity. Use and impressions may have changed."""
    gift = references(gifts).get(key)
    if gift is None or any(gift.get(k) != selected.get(k) for k in ("who", "time", "display")):
        return None
    shown = displayed(gifts)
    old = gift["display"] if gift in shown.values() else "store"
    if destination not in (*LEDGES, "store") or destination == old or destination in shown:
        return None
    clear_conflicts(gifts, shown)
    if destination == "store":
        gift.pop("display")
        # Return it to the recent end, even if it spent months on the shelf.
        gifts.remove(gift)
        gifts.append(gift)
    else:
        gift["display"] = destination
    return {"number": gift["number"], "from": old, "to": destination}
