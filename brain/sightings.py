"""What he wrote in his diary about a being he only caught sight of, for its page in the Bestiary.
Read-only. It quotes his own public words or nothing at all: no model, no guess.

A diary entry doesn't say which being it is about, so a passage counts only when
  - he wrote it within twelve hours after a sighting the Bestiary has on record,
  - it holds at least two telling words from the description he was given of that being, and
  - no other being's description fits the same passage as well.
A telling word is in few descriptions, and was not an everyday word in the diary he had written before."""
import re
from bisect import bisect_right
from collections import Counter
from datetime import timedelta
from functools import lru_cache

import beings
import creatures
from home import keep_time

WITHIN = timedelta(hours=12)
BEFORE = 300        # how many of his earlier entries show which words are everyday ones
LONGEST = 4         # sentences
PLAIN = frozenset("""about above acros after along among another around before behind being beneath beside between beyond
call closer come each else enough every everyth feel find first four goes going gone have hear held hold inside into
itself just made many more near nearly never noth once other outside past place real rest second side somewhere sure
taking themselv then there they thing three time upon very well where which while without word work your""".split())


def stem(word):
    for end in ("ing", "ed", "es", "s"):
        if word.endswith(end) and len(word) - len(end) > 3:
            return word[:-len(end)]
    return word


def telling(text):
    plain = str(text).lower().replace("\u2019", "'").replace("'s", "")
    return {stem(w) for w in re.findall("[a-z]+", plain) if len(w) > 3} - PLAIN


@lru_cache(maxsize=1)
def descriptions():
    found = {k: telling(beings.CHARACTERS.get(k, {}).get("looks") or "") for k in creatures.RELEASED}
    shared = Counter(w for words in found.values() for w in words)
    return {k: {w for w in words if shared[w] <= 5} for k, words in found.items()}


def passage(kind, text, everyday=frozenset()):
    """The sentences of an entry that are about this kind, or ""."""
    about = {k: words - everyday for k, words in descriptions().items()}
    mine = about.get(kind) or set()
    sentences = [s for s in re.split(r"(?<=[.!?\u2026])\s+", str(text).strip()) if s]
    words = [telling(s) for s in sentences]
    for i, first in enumerate(words):
        pair = first | (words[i + 1] if i + 1 < len(words) else set())
        fits = len(pair & mine)
        if not first & mine or fits < 2 or any(len(pair & w) >= fits for k, w in about.items() if k != kind):
            continue
        last = i
        while last + 1 < len(words) and last + 1 - i < LONGEST and words[last + 1] & mine:
            last += 1
        return ("\u2026 " if i else "") + " ".join(sentences[i:last + 1]) + (" \u2026" if last + 1 < len(words) else "")
    return ""


def written(kind, moments, diary):
    """[(when he wrote it, his words)], newest first: at most one for each sighting. diary: oldest first."""
    found = {}
    entries = sorted({(t, d["text"]) for d in diary if isinstance(d, dict) and isinstance(d.get("text"), str)
                      and (t := keep_time(d.get("time")))})         # (the same entry may be given twice)
    for seen in {m for m in map(keep_time, moments) if m}:
        start = bisect_right(entries, seen, key=lambda e: e[0])
        earlier = entries[max(0, start - BEFORE):start]
        often = Counter(w for _, text in earlier for w in telling(text))
        everyday = frozenset(w for w, n in often.items() if n > max(2, len(earlier) // 50))
        for when, text in entries[start:]:
            if when - seen > WITHIN:
                break
            if words := passage(kind, text, everyday):
                found[when] = words
                break
    return sorted(found.items(), reverse=True)
