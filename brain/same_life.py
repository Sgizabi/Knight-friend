"""Does he live exactly the same life after the code has moved?

Lives the same days twice, once on the old code and once on the new: same saved world, same clock,
same chance rolls, same practice answers, same visitors, and no network. Then compares everything
that reached his mind (every word of every prompt, and its settings), everything printed (the log is
public) and every file saved, after every single check-in.

    py -X utf8 brain/same_life.py --old 0887d653                    # a git revision against this folder
    py -X utf8 brain/same_life.py --old REV --plant            # and prove that it notices small faults
    py -X utf8 brain/same_life.py --old 0887d653 --days 3 --worlds 187f6116 f7a167c8

The "workflow" runs do what GitHub does: ask what is due, then run exactly that with --mode, publishing, with
the real model code. Only the network and git are stand-ins, and every request and git command is compared.
(One thing it can't show: on GitHub those two commands are separate programs, and here they share one.)

Practice answers are partly sensible (llm.FakeBrain) and, in the "odd" runs, partly broken on purpose:
bad JSON, wrong types, empty replies, refused checks, a spent allowance, a crash halfway. It also
reports which lines of the new living code no run ever reached, because those are unproven.

It makes no model call and never touches the real world: everything happens in temporary copies.
"""

import argparse
import hashlib
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from itertools import count as numbers
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
# Real mornings from his own history (UTC 13:30 or so), early days to now.
WORLDS = ["1a3f4ee2", "0ff54c80", "187f6116", "da2293e0", "b0bff885", "6d092dc1", "f7a167c8", "newborn"]      # (newborn: an empty world)
WATCHED = ("living.py", "knight.py")
RUNS = numbers()
FLAVOURS = ("plain", "everyone", "odd", "workflow")


# --------------------------------------------------------------------------
# One life (run in its own process, so each side has its own modules)
# --------------------------------------------------------------------------

def live_out(brain_dir, root, out, seed, days, flavour):
    import contextlib
    import datetime
    import socket
    import time

    sys.path.insert(0, brain_dir)
    os.environ.update(KNIGHT_ROOT=root, KNIGHT_SCHEDULED="1", KNIGHT_CREATURES="on", KNIGHT_ROUND_PAUSE="0",
                      KNIGHT_ENCOUNTER_PAUSE="0")
    for name in ("GITHUB_ACTIONS", "GITHUB_REPOSITORY", "GROQ_API_KEY", "GEMINI_API_KEY", "KNIGHT_PRACTICE"):
        os.environ.pop(name, None)
    if flavour == "everyone":
        os.environ["KNIGHT_ALL_BEINGS"] = "on"

    if flavour == "workflow":                   # as on GitHub, before the code loads (made-up keys; no network below)
        os.environ.update(GITHUB_ACTIONS="true", GITHUB_REPOSITORY="test/test", GITHUB_TOKEN="test", GROQ_API_KEY="test-groq",
                          GEMINI_API_KEY="test-gemini")

    # the clock: it stands still during a check-in and is moved on between them
    real = datetime.datetime
    clock = {"now": real.fromisoformat(json.loads((Path(root) / "start.json").read_text())["start"])}

    class Clock(real):
        @classmethod
        def now(cls, tz=None):
            return clock["now"].astimezone(tz) if tz else clock["now"].replace(tzinfo=None)

    datetime.datetime = Clock
    time.time = lambda: clock["now"].timestamp()

    def sleep(seconds):                         # (the real model code paces itself by the clock, so there it must move)
        if flavour == "workflow":
            clock["now"] += datetime.timedelta(seconds=max(seconds, .01))

    time.sleep = sleep

    # chance: everything unseeded comes from one numbered sequence
    seeded, count = random.Random, [0]

    class Chance(seeded):
        def __init__(self, x=None):
            if x is None:
                count[0] += 1
                x = f"{seed}:{count[0]}"
            super().__init__(x)

    random.Random = Chance

    def offline(*a, **k):
        raise OSError("no network in this test")

    socket.socket.connect = offline
    socket.create_connection = offline

    reached = {}
    if hasattr(sys, "monitoring"):
        mon = sys.monitoring
        mon.use_tool_id(mon.COVERAGE_ID, "same_life")

        def line(code, number):
            name = os.path.basename(code.co_filename)
            if name in WATCHED:
                reached.setdefault(name, set()).add(number)
            return mon.DISABLE

        mon.register_callback(mon.COVERAGE_ID, mon.events.LINE, line)
        mon.set_events(mon.COVERAGE_ID, mon.events.LINE)

    at_start = io.StringIO()                    # (what loading the code says, before any command)
    with contextlib.redirect_stdout(at_start), contextlib.redirect_stderr(at_start):
        import knight
        import llm
    dice = seeded(f"{seed}:what happens")          # (the test's own events: never the code's sequence)
    record, prompts = [], []

    class Recorded(llm.FakeBrain):
        """The practice answers, with everything he is asked written down."""

        def chat(self, messages, max_tokens=1500, model=None, json_mode=False, effort="low", temperature=1.0):
            prompts.append([messages, max_tokens, model, json_mode, effort, temperature])
            task = re.search(r"TASK: (\w+)", messages[-1]["content"])
            task = task.group(1) if task else ""
            if flavour == "odd":
                roll = dice.random()
                if roll < .02:
                    raise llm.DailyLimit(self.models["main"], 90000, 90000)
                if roll < .05:
                    raise llm.LLMError("practice failure")
                if roll < .055:
                    raise RuntimeError("practice crash")
                if roll < .08:
                    return dice.choice(["", "[]", "{", "not json at all", "null"])
            reply = super().chat(messages, max_tokens, model, json_mode, effort, temperature)
            if task == "check" and dice.random() < (.3 if flavour == "odd" else .05):
                return json.dumps({"verdict": "block", "reason": "practice refusal"})
            if not json_mode:
                if flavour == "odd" and dice.random() < .2:
                    self.last_finish = "length"
                    return dice.choice([reply, reply[:80], reply + "x" * 9000])
                self.last_finish = "stop"
                return reply
            data = json.loads(reply)
            if task == "decide":
                data.update(plot=dice.choice([0, 1, 4, 5, "4", None]), waking_thought=dice.choice(["", "Again?", "Rain."]))
                if dice.random() < .5:                     # (the practice answers alone seldom build, mend or fish)
                    data["activity"] = dice.choice([*sorted(knight.ACTIVITIES), "raise", "repair", "fish", "fell"])
                    data["subject"] = dice.choice(["", "own", "a low hut for drying herbs", *sorted(knight.life.STRUCTURES)[:2]])
                keys = re.findall(r"^(\S+): .* \((?:stored|bookshelf|workbench)\)$", messages[-1]["content"], re.M)
                if keys:
                    data["reference"] = dice.choice(keys)
                    data["arrange"] = [dice.choice(keys), dice.choice(["store", "bookshelf", "workbench", "moon"])]
                slugs = re.findall(r"^- \[([a-z0-9-]+)\] The Lighthouse", messages[-1]["content"], re.M)
                if slugs and dice.random() < .5:
                    data["project"] = slugs[0]
                data["works"] = dice.choice([None, {"action": "pause"}, {"action": "resume"}, {"action": "abandon"},
                                             {"action": "note", "text": "a wider door"}])
            if task == "reflect":
                n = dice.randrange(10 ** 6)
                data["diary"] = dice.choice([
                    f"Counted {n} stones. Not much else changed.", f"Row {n} done. Not much else changed today.",
                    f"The kettle boiled over at step {n}. I laughed, then mopped.", ""])
                data["interests"] = dice.sample(["stones", "candles", "weather", "owls", "bread", "maps"], 3)
                data["project_done"] = dice.random() < .3
                data["close_ask"] = dice.random() < .3
                data["self_description"] = dice.choice(["", "", "Someone who counts."])
                data["visitors_noted"] = [{"who": "A", "call": "the quiet one", "note": "comes at dusk"}]
                if dice.random() < .3:
                    data["plan"] = dice.choice([[], None, [{"place": "moon", "action": "fly", "minutes": "x"}],
                                                [{"place": "lake", "action": "sit", "minutes": 500, "thoughts": ["Cold."]}]])
            if task == "condense":
                data["add"] = data.get("add", []) + [{"section": "values", "text": "keeps count", "seen": "stones"}]
                data["drop"] = dice.choice([[], ["talks to the bookshelf"]])
            if flavour == "odd" and dice.random() < .15 and data:
                data[dice.choice(list(data))] = dice.choice([None, 7, "", [], {}, ["x"], "x" * 3000])
            return json.dumps(data)

    knight.FakeBrain = Recorded
    outside, workflow = [], flavour == "workflow"       # what left this process: requests and commands
    if workflow:
        import email.message
        import subprocess as programs
        import urllib.request
        answers = Recorded()

        class Reply(io.BytesIO):
            headers = email.message.Message()

        def urlopen(request, timeout=None):
            body = json.loads(request.data) if request.data else None
            outside.append(["request", request.full_url, sorted(request.header_items()), body, timeout])
            if not body or "messages" not in body:
                raise OSError("nothing there in this test")
            json_mode = "response_format" in body or "JSON" in body["messages"][-1]["content"]
            text = answers.chat(body["messages"], 0, body["model"], json_mode)
            return Reply(json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                                     "usage": {"total_tokens": 900}}).encode())

        def run(command, *a, **k):                  # (where it runs and whether a failure stops him matter too)
            plain = lambda x: str(x).replace(str(Path(root)), "ROOT").replace(str(root), "ROOT")  # noqa: E731
            outside.append(["command", [plain(c) for c in command], [plain(x) for x in a], {key: plain(k[key]) for key in sorted(k)}])
            return programs.CompletedProcess(command, 1 if "--quiet" in command else 0, "", "")

        urllib.request.urlopen, programs.run = urlopen, run
    knight.craft.wiki_random = lambda: {"title": "Tide tables", "extract": "Lists of high and low water."} if dice.random() < .6 else None
    knight.craft.wiki_study = lambda subject: ("Lighthouse", f"On {subject}: a tower with a light.") if dice.random() < .8 else None

    visits = knight.visits
    came = []

    def fetch(since, until=None, repo=None, token=None):
        if flavour == "odd" and dice.random() < .1:
            return None
        return [e for e in came if e["time"] >= since and (until is None or e["time"] < until)]

    visits.fetch = fetch
    people = ["3f9a0c1d2e4b", "aa0011bb22cc", "0123456789ab"]

    def someone_comes(at):
        """A few visits of every sort, a letter now and then."""
        stamp = at.replace(microsecond=0).isoformat()
        kind = dice.choice(visits.KINDS)
        world = Path(root) / "world"
        item = "-"
        if kind == "gift":
            item = dice.choice(list(visits.GIFTS))
        elif kind == "question":
            item = f"d{dice.randrange(40)}"
        elif kind == "game":
            item = f"{dice.choice(list(visits.games.GAMES))}:{dice.choice(['won', 'lost', 'drew', 'left'])}:{dice.choice(['-', 'Kit'])}:{dice.randrange(5, 40)}"
        elif kind == "answer":
            ask = (json.loads((world / "asks.json").read_text(encoding="utf-8")) if (world / "asks.json").exists() else {}).get("current")
            item = f"{ask['id']}:{dice.choice(['o0', 'o1', 't:the stair, always'])}" if ask else "-"
        elif kind == "help":
            state = json.loads((world / "creatures.json").read_text(encoding="utf-8")) if (world / "creatures.json").exists() else {}
            near = [a for a in state.get("appearances", []) if a.get("start", "") > stamp[:10]]
            who = dice.choice(people)
            if near:
                for n in range(dice.choice([1, visits.HELP_FULL])):
                    tag = f"{n:012x}" if n else who
                    came.append({"kind": "help", "item": f"{near[-1]['id']}:{tag}", "time": stamp, "who": tag})
            return
        came.append({"kind": kind, "item": item, "time": stamp, "who": dice.choice(people)})
        if dice.random() < .15:
            inbox = world / "inbox"
            inbox.mkdir(exist_ok=True)
            (inbox / f"{at:%Y%m%d%H%M}-{dice.randrange(100)}.json").write_text(json.dumps(
                {"time": stamp, "from": dice.choice(["Kit", "Sam"]), "letter": f"Hello! Did the roof hold? ({dice.randrange(99)})"}), encoding="utf-8")
        if dice.random() < .1:
            (world / "letters.md").write_text(f"<!-- write below -->\n---\nHow is the wall? Number {dice.randrange(999)}.", encoding="utf-8")

    def hardship():
        """Now and then he is worn out, hurt, or his allowance is nearly spent."""
        world = Path(root) / "world"
        roll = dice.random()
        if not (world / "needs.json").exists():                    # (not born yet)
            return
        if roll < .12:
            needs = json.loads((world / "needs.json").read_text(encoding="utf-8"))
            needs["rest"] = dice.choice([2, 10, 14])
            (world / "needs.json").write_text(json.dumps(needs), encoding="utf-8")
        elif roll < .2:
            (world / "body.json").write_text(json.dumps({"injuries": [{
                "what": "a wrenched shoulder", "severity": 2, "by": "wyrm",
                "heals": (clock["now"] + datetime.timedelta(days=2)).isoformat()}]}), encoding="utf-8")
        elif roll < .23:
            (world / "usage.json").write_text(json.dumps({"date": clock["now"].strftime("%Y-%m-%d"), "wakeups": 5,
                                                          "tokens": dice.choice([100000, 131000, 150000])}), encoding="utf-8")

    known = {}

    def files():
        got = {}
        for path in sorted(Path(root).rglob("*")):
            if path.is_file():
                stat, key = path.stat(), path.relative_to(root).as_posix()
                mark = (stat.st_mtime_ns, stat.st_size, stat.st_ino)
                if known.get(key, [None])[0] != mark:
                    known[key] = (mark, hashlib.sha256(path.read_bytes()).hexdigest()[:16])
                got[key] = known[key][1]
        return got

    before = files()
    began = clock["now"]
    for n in range(days * 72):
        if n:
            clock["now"] = max(clock["now"], began + datetime.timedelta(minutes=20 * n))
            random.seed(f"{seed}:{n}")
            if dice.random() < .2:
                someone_comes(clock["now"] - datetime.timedelta(minutes=8))
            if flavour != "plain" and dice.random() < .05:
                hardship()
        else:
            random.seed(f"{seed}:0")
        prompts.clear()
        by_hand = n % 97 == 50 and not workflow                             # (now and then, woken by hand)
        os.environ["KNIGHT_SCHEDULED"] = "" if by_hand else "1"
        runs, todo = [], [["--is-due"]]
        if not workflow:
            todo.append(["--fake"])
        while todo:                                    # each command by itself: what it says, how it ends, what it leaves
            command = todo.pop(0)
            said, warned, ended = io.StringIO(), io.StringIO(), ""
            sys.argv = ["knight", *command]
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(warned):
                try:
                    knight.main()
                except BaseException as err:                       # noqa: BLE001 (what it raises is compared too)
                    ended = f"{type(err).__name__}: {err}"
            after = files()
            changed = {k: after.get(k) for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)}
            before = after
            runs.append({"command": command, "said": said.getvalue(), "warned": warned.getvalue(), "ended": ended, "files": changed})
            due = re.search(r"^mode=(\w+)\ndue=true$", said.getvalue(), re.M)
            if workflow and command == ["--is-due"] and due:
                todo.append(["--mode", due[1]])
        clean = lambda text: text.replace(root, "<root>").replace(brain_dir, "<brain>")  # noqa: E731
        for r in runs:
            r.update({k: re.sub(r"knight-work-\w+", "knight-work", clean(r[k])) for k in ("said", "warned", "ended")})
        record.append({"at": clock["now"].isoformat(), "runs": runs, "prompts": json.loads(json.dumps(prompts)),
                       "outside": json.loads(re.sub(r"knight-work-\w+", "knight-work", json.dumps(outside))),
                       "died": next((r["ended"] for r in runs if r["ended"]), "")})
        outside.clear()
    record[0]["runs"].append({"command": ["loading"], "said": at_start.getvalue().replace(root, "<root>").replace(brain_dir, "<brain>")})
    Path(out).write_text(json.dumps({"record": record, "reached": {k: sorted(v) for k, v in reached.items()}}), encoding="utf-8")


# --------------------------------------------------------------------------
# Two lives, side by side
# --------------------------------------------------------------------------

def git(*args):
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, check=True).stdout


def export(revision, folder, *paths):
    """The files of a revision, without a checkout."""
    import tarfile
    folder.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(git("archive", revision, *paths))) as tar:
        tar.extractall(folder, filter="data")
    return folder


def one(brain, saved, tmp, name, seed, days, flavour):
    root = tmp / name
    shutil.copytree(saved, root)
    out = tmp / f"{name}.json"
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    return out, root, subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "--life", str(brain), str(root), str(out),
                                        str(seed), str(days), flavour], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def finish(run):
    out, root, process = run
    text = process.communicate(timeout=400)[0].decode("utf-8", "replace")
    if process.returncode or not out.exists():
        raise SystemExit(f"a life did not run:\n{text[-3000:]}")
    return json.loads(out.read_text(encoding="utf-8"))


def difference(a, b):
    """The first thing that differs, in words; "" if nothing does."""
    if len(a) != len(b):
        return f"{len(a)} check-ins against {len(b)}"
    for x, y in zip(a, b):
        for part in ("prompts", "outside", "runs"):
            if x[part] == y[part]:
                continue
            if part == "prompts" and len(x[part]) == len(y[part]):
                for p, q in zip(x[part], y[part]):
                    if p != q:
                        s, t = json.dumps(p, ensure_ascii=False), json.dumps(q, ensure_ascii=False)
                        i = next((i for i, (c, d) in enumerate(zip(s, t)) if c != d), min(len(s), len(t)))
                        return f"{x['at']}: a prompt differs: ...{s[max(0, i - 80):i + 80]!r} against ...{t[max(0, i - 80):i + 80]!r}"
            if part == "runs":
                for r, q in zip(x[part], y[part]):
                    for k in r:
                        if r[k] != q.get(k):
                            return f"{x['at']}: {r['command']} {k} differs: {str(r[k])[-300:]!r} against {str(q.get(k))[-300:]!r}"
            return f"{x['at']}: {part} differs: {str(x[part])[-300:]!r} against {str(y[part])[-300:]!r}"
    return ""


def code_lines(path):
    """Every line that can run."""
    found, todo = set(), [compile(path.read_text(encoding="utf-8"), str(path), "exec")]
    while todo:
        code = todo.pop()
        found |= {n for _, _, n in code.co_lines() if n and n != code.co_firstlineno}
        todo += [c for c in code.co_consts if hasattr(c, "co_lines")]
    return found


# small faults, one at a time: (file, what to find, what to put there). Each must be noticed.
FAULTS = [
    ("llm.py", 'f"Bearer {self.key}"', 'f"Bearer {self.models}"'),
    ("llm.py", 'body["reasoning_effort"] = effort', "pass"),
    ("knight.py", 'print(f"mode={mode}")', 'print(f"mode={mode}"); print("odd", file=sys.stderr)'),
    ("knight.py", "mode = args.mode or check_in_mode(args.session)", 'mode = "none" if args.mode else check_in_mode(args.session)'),
    ("knight.py", 'git("push", "-q")', "pass"),
    ("knight.py", 'subprocess.run(["git", *args], cwd=ROOT, check=check)', 'subprocess.run(["git", *args], cwd=ROOT, check=not check)'),
    ("knight.py", 'subprocess.run(["git", *args], cwd=ROOT, check=check)', 'subprocess.run(["git", *args], cwd=WORLD, check=check)'),
    ("living.py", "        life.live_out_plan(self.needs, plan, self.keep, self.sky)", "        pass"),
    ("knight.py", "usage[\"tokens\"] += brain.tokens_used\n        usage[\"wakeups\"]", "usage[\"wakeups\"]"),
    ("living.py", "What do you feel like doing now?", "What will you do now?"),
    ("living.py", '"spirit": 8 if', '"spirit": 7 if'),
    ("living.py", "v * 0.96 for k, v", "v * 0.95 for k, v"),
    ("living.py", '"entries_since_condense", 0) >= 8', '"entries_since_condense", 0) >= 7'),
    ("living.py", 'effort="medium" if first_sight else "low"', 'effort="low"'),
    ("living.py", 'group["name"] = name', "pass"),
    ("living.py", "self.WOKE_BY}", "self.GENERIC}"),
    ("knight.py", "out = self.diary_held or own", "out = own"),
    ("knight.py", "Visitors see them float above your helm.", "Visitors see them."),
    ("living.py", 'self.memory["last_glance"] = iso()', "pass"),
    ("living.py", "self.trip_first(steps)", "steps"),
    ("living.py", "temperature=0.9))", "temperature=0.8))"),
    ("living.py", 'last_plan["applied_until"] = iso()', "pass"),
    ("living.py", 'self.append_line("diary.jsonl", entry)\n\n', "pass\n\n"),
    ("living.py", "encounters.heal(self.body)", "pass"),
    ("living.py", 'life.change(self.needs, {"spirit": 20})', 'life.change(self.needs, {"spirit": 19})'),
    ("living.py", "fished the lake from the bank into the evening and caught", "fished the lake into the evening and caught"),
]


def compare(old, new, worlds, days, tmp, quiet=False, flavours=FLAVOURS):
    """Every world in three flavours. Returns (differences, lines reached in the new code, check-ins, prompts)."""
    wrong, reached, checks, asked, broken = [], {}, 0, 0, []
    jobs = [(w, f) for w in worlds for f in flavours if (w, f) != ("newborn", "workflow")]      # (GitHub never starts a new life)
    work = tmp / f"run-{next(RUNS)}"
    work.mkdir()

    def pair(job):
        w, flavour = job
        tag = f"{w}-{flavour}"
        both = [one(side, tmp / "worlds" / w, work, f"{tag}-{name}", tag, days, flavour) for name, side in (("old", old), ("new", new))]
        return tag, both, [finish(run) for run in both]

    with ThreadPoolExecutor(max(1, ((os.cpu_count() or 4) - 2) // 2)) as pool:      # (leaves the computer some room)
        for tag, (a, b), (first, second) in pool.map(pair, jobs):
            gap = difference(first["record"], second["record"])
            checks += len(first["record"])
            asked_here = sum(len(r["prompts"]) for r in first["record"])
            asked += asked_here
            for name, lines in second["reached"].items():
                reached.setdefault(name, set()).update(lines)
            if gap:
                wrong.append(f"{tag}: {gap}")
            if not quiet:
                deaths = sum(1 for r in first["record"] if r["died"])
                modes = {r["command"][-1] for x in first["record"] for r in x["runs"]}
                enough = asked_here >= days * 15 and (not tag.endswith("workflow") or {"wake", "glance", "sleep"} <= modes)
                if not enough:
                    broken.append(f"{tag}: too little happened to prove anything ({asked_here} prompts, {sorted(modes)})")
                if deaths and not tag.endswith("odd"):
                    broken.append(f"{tag}: {next(r['died'] for r in first['record'] if r['died'])}")
                print(f"  {'DIFFERENT' if gap else 'same'}  {tag}: {len(first['record'])} check-ins, "
                      f"{sum(len(r['prompts']) for r in first['record'])} prompts, {deaths} failed" + (f"\n     {gap}" if gap else ""), flush=True)
            for run in (a, b):
                shutil.rmtree(run[1], ignore_errors=True)
                run[0].unlink(missing_ok=True)
    for b in broken:
        print(f"  NOT PROVEN, a life that should have gone well did not: {b}")
    wrong += broken
    return wrong, reached, checks, asked


def notices(old, new, worlds, days, tmp, flavours=FLAVOURS):
    """Plant each fault in a copy of its own and live there until something differs. Returns the ones nobody noticed."""
    work = tmp / "planted"
    work.mkdir()
    jobs = [(w, f"{w}-{f}", f) for f in ("workflow", "plain", "odd", "everyone") if f in flavours for w in worlds if (w, f) != ("newborn", "workflow")]
    room = max(1, (os.cpu_count() or 4) - 2)
    with ThreadPoolExecutor(room) as pool:                       # the old lives are the same for every fault
        lives = list(pool.map(lambda j: finish(one(old, tmp / "worlds" / j[0], work, f"{j[1]}-old", j[1], days, j[2])), jobs))

    def plant(numbered):
        n, (file, find, put) = numbered
        side = work / f"fault-{n}" / "brain"
        shutil.copytree(new, side)
        text = (side / file).read_text(encoding="utf-8")
        if find not in text:
            return find, "TEXT NOT FOUND"
        (side / file).write_text(text.replace(find, put, 1), encoding="utf-8")
        for (w, tag, flavour), life in zip(jobs, lives):
            run = one(side, tmp / "worlds" / w, work, f"{tag}-{n}", tag, days, flavour)
            if difference(life["record"], finish(run)["record"]):
                return find, "noticed"
        return find, "MISSED"

    missed = []
    with ThreadPoolExecutor(room) as pool:
        for find, how in pool.map(plant, enumerate(FAULTS)):
            print(f"  {how}: {find[:60]!r}", flush=True)
            if how != "noticed":
                missed.append(find)
    return missed


def main():
    if sys.argv[1:2] == ["--life"]:
        _, _, brain, root, out, seed, days, flavour = sys.argv
        return live_out(brain, root, out, seed, int(days), flavour)
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--old", required=True, help="the revision to compare this folder with")
    parser.add_argument("--worlds", nargs="*", default=WORLDS, help="revisions whose saved world to start from")
    parser.add_argument("--days", type=int, default=3)
    parser.add_argument("--flavours", nargs="*", default=FLAVOURS, choices=FLAVOURS, help="(everyone: also beings that are not released)")
    parser.add_argument("--plant", action="store_true", help="also plant small faults and check each is noticed")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="same-life-", ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)
        old = export(args.old, tmp / "old", "brain") / "brain"
        new = tmp / "new" / "brain"
        shutil.copytree(HERE, new, ignore=shutil.ignore_patterns("__pycache__"))
        for w in args.worlds:
            born = w == "newborn"
            saved = export(WORLDS[-2] if born else w, tmp / "worlds" / w, "world", "docs")
            if born:
                shutil.rmtree(saved / "world")
                (saved / "world").mkdir()
            shutil.rmtree(saved / "docs/dev", ignore_errors=True)
            stamp = git("log", "-1", "--format=%cI", WORLDS[-2] if born else w).decode().strip()
            (saved / "start.json").write_text(json.dumps({"start": stamp.replace("Z", "+00:00")}), encoding="utf-8")
        print(f"Old {args.old} against this folder, {args.days} days from each of {len(args.worlds)} real saves:")
        wrong, reached, checks, asked = compare(old, new, args.worlds, args.days, tmp, flavours=args.flavours)
        print(f"{checks} check-ins, {asked} prompts, {len(wrong)} lives differ.")
        for name in WATCHED:
            if (new / name).exists():
                missed = sorted(code_lines(new / name) - reached.get(name, set()))
                total = len(code_lines(new / name))
                print(f"{name}: {total - len(missed)} of {total} lines were lived through. Not reached: {missed}")
        missed_faults = notices(old, new, args.worlds[-2:], args.days, tmp, args.flavours) if args.plant and not wrong else []
        if wrong or missed_faults:
            raise SystemExit(1)
        print("The same life.")


if __name__ == "__main__":
    main()
