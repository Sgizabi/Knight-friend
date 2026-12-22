"""Gifts kept at the gate. Arrival facts come only from accepted visits."""
from collections import Counter
import re

import known
import visitors

KEPT = 40  # existing gift pile limit
SHOWN = 3  # rotate a few references through the decision, without another call


def receive(gifts, arrivals, memory):
    """Number each physical gift once in the same wake as the visit boundary.

    Local numbers outlast changes of position and don't expose workflow IDs.
    Leave pre-existing unnumbered gifts alone, even if a deed looks identical.
    """
    number = max([memory.get("gift_serial", 0)] + [g.get("number", 0) for g in gifts
                                                  if type(g.get("number")) is int])
    kept = list(gifts)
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
    return kept[-KEPT:]


def references(gifts):
    """Only unambiguous objects can serve as references. Never match on prose."""
    counts = Counter(g["number"] for g in gifts if type(g.get("number")) is int)
    return {f"{g['item']}-{g['number']}": g for g in gifts
            if type(g.get("number")) is int and g["number"] > 0 and counts[g["number"]] == 1
            and g["item"] in visitors.GIFTS and g["item"] != "log"}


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


def options(gifts, wake, recognised):
    choices = list(references(gifts).items())
    if not choices:
        return {}, ""
    start = (wake * SHOWN) % len(choices)
    offered = dict((choices[start:] + choices[:start])[:SHOWN])
    lines = ["For 'draw', 'craft' or a pastime of your own you may have one of these gifts by you: something to "
             "look at, not used up. To have one, put its exact key in reference; otherwise leave it empty. "
             "Keys are for selection only."]
    for key, gift in offered.items():
        lines.append(f"{key}: {description(gift, recognised)}")
    return offered, "\n".join(lines)
