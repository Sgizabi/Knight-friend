"""Reads state.json: every line said, side by side, and how alike the closest pairs are.  py -X utf8 studies/kin-voices/read.py"""
import collections, json, re, sys
from difflib import SequenceMatcher
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "brain"))
import kin  # noqa: E402

log = json.loads((HERE / "state.json").read_text(encoding="utf-8"))["log"]
for kind in dict.fromkeys(v["kind"] for v in log):
    rows = [(v["at"], s["choice"], s["says"]) for v in log if v["kind"] == kind for s in v["steps"] if s["says"]]
    said = json.loads((HERE / "state.json").read_text(encoding="utf-8"))["state"]["kin"][kind]["said"]
    n = sum(v["kind"] == kind for v in log)
    print(f"\n## {kind}: {n} visits, {len(rows)} lines, {sum(1 for v in log if v['kind'] == kind and not any(s['says'] for s in v['steps']))} silent visits")
    pairs = sorted(((SequenceMatcher(None, " ".join(kin._words(a)), " ".join(kin._words(b))).ratio(), a, b) for i, a in enumerate(said) for b in said[:i]), reverse=True)[:3]
    for r, a, b in pairs:
        print(f"   closest {r:.2f}: {a}  ||  {b}")
    print("   first words:", collections.Counter(kin._words(x)[0] for x in said if kin._words(x)).most_common(6))
    words = collections.Counter(w for x in said for w in set(kin._words(x)) if w not in kin.PLAIN and len(w) > 3)
    print("   commonest:", words.most_common(10))
    if "-a" in sys.argv:
        for r in rows: print("  ", *r)
