"""Offline release step. Read public snapshots at changes to the saved keep.

Run from a full checkout of public main. Review the generated file before
including it in a release. Never run git from a wake or the Streamlit app.
"""
import io
import json
import subprocess
import sys
from pathlib import Path

from chronicle import encode, index_exports


def snapshots():
    if subprocess.check_output(["git", "rev-parse", "--is-shallow-repository"]).strip() != b"false":
        raise SystemExit("Use a full checkout for the historical import.")
    revisions = subprocess.check_output(["git", "log", "--first-parent", "--reverse", "--format=%H",
                                         "HEAD", "--", "world/keep.json"]).decode().split()
    for start in range(0, len(revisions), 64):
        batch = revisions[start:start + 64]
        paths = "".join(f"{rev}:docs/data/state.json\n" for rev in batch)
        stream = io.BytesIO(subprocess.check_output(["git", "cat-file", "--batch"], input=paths.encode()))
        for _ in batch:
            header = stream.readline().split()
            if header[-1] == b"missing":
                continue
            blob = stream.read(int(header[-1]))
            stream.read(1)
            yield json.loads(blob)


if __name__ == "__main__":
    data = index_exports(snapshots())
    if not data["born"]:
        raise SystemExit("No dated public exports.")
    with Path(sys.argv[1]).open("x", encoding="utf-8") as out:
        out.write(encode(data))
    print(len(data["objects"]), "works and", len(data["maps"]), "recorded layouts")
