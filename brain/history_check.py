"""Read-only, aggregate choice check on local Git history. No prompts or diary text in output."""
import argparse
from collections import Counter
import json
import subprocess


def compare(revision, count):
    rev = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options", revision + "^{commit}"],
                                  text=True).strip()
    commits = subprocess.check_output(["git", "log", "--first-parent", f"-{count + 1}", "--format=%H",
                                       rev, "--", "world/diary.jsonl"], text=True).splitlines()[::-1]
    if len(commits) != count + 1:
        raise ValueError("Need one preceding diary commit and the full sample")
    actions, labels, groups = Counter(), Counter(), Counter()
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as git:
        def blob(name):
            git.stdin.write(f"{commit}:world/{name}\n".encode())
            git.stdin.flush()
            header = git.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError(f"Missing {name} at {commit}")
            data = git.stdout.read(int(header[2]))
            if git.stdout.read(1) != b"\n":
                raise ValueError("Incomplete object")
            return data

        old_diary, old_evidence, old_buildings, had_counting = b"", b"", [], False
        for i, commit in enumerate(commits):
            diary, evidence = blob("diary.jsonl"), blob("evidence.jsonl")
            keep, memory = json.loads(blob("keep.json")), json.loads(blob("memory.json"))
            if i == 0:
                start_objects = len(keep["objects"])
            else:
                if not diary.startswith(old_diary) or not evidence.startswith(old_evidence):
                    raise ValueError(f"Non-append change at {commit}. Inspect separately.")
                entries = list(map(json.loads, diary[len(old_diary):].splitlines()))
                did = [e for e in map(json.loads, evidence[len(old_evidence):].splitlines()) if e["kind"] == "did"]
                if len(entries) != 1 or not did:
                    raise ValueError(f"Ambiguous interval ending at {commit}")
                label = entries[0]["activity"]
                labels[label] += 1
                actions.update((e["activity"], e.get("ok")) for e in did)
                groups[(len(did), label == (did[0]["activity"] if len(did) == 1 else "evening"),
                        len(old_buildings) == 4 and all(bool(b.get("finished")) for b in old_buildings),
                        all(e["before"]["rest"] > 5 for e in did), had_counting)] += 1
            old_diary, old_evidence = diary, evidence
            old_buildings = keep["buildings"]
            had_counting = any(p["slug"] == "stone-counting" for p in memory["pastimes"])
        git.stdin.close()
        if git.wait():
            raise RuntimeError("Git history read failed")
    print("Diary commits (exclusive, inclusive)", commits[0], commits[-1])
    print("Recorded activity and ok flag", dict(actions))
    print("Diary labels", dict(labels))
    print("Rounds, label matches, prior plots full, above spent, prior pastime present", dict(groups))
    print("Net new objects", len(keep["objects"]) - start_objects)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", nargs="?", default="HEAD")
    parser.add_argument("--count", type=int, default=60)
    args = parser.parse_args()
    if not 1 <= args.count <= 365:
        parser.error("Choose 1–365 intervals")
    compare(args.revision, args.count)
