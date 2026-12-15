"""Offline wake and recovery drills. Run python brain/reliability_test.py."""
import ast
import contextlib
import datetime as dt
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

import knight as k
import llm


class Clock(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls.at.astimezone(tz) if tz else cls.at.replace(tzinfo=None)


class Script(k.FakeBrain):
    def __init__(self, *choices, fail=None):
        super().__init__()
        self.choices = iter(choices)
        self.fail = fail
        self.options = []
        self.reflections = []

    def chat(self, messages, **kw):
        text = messages[-1]["content"]
        task = text.splitlines()[0].split()[-1]
        if task == self.fail:
            raise k.LLMError("offline")
        reply = super().chat(messages, **kw)
        if task == "decide":
            self.options.append(ast.literal_eval(re.search(r"activity must be one of (\[.*?\])\.", text)[1]))
            return json.dumps({"activity": next(self.choices), "subject": "forge"})
        if task == "reflect":
            self.reflections.append(text)
        if task == "glance":
            return '{"thought":"Test", "change_plan":false}'
        return reply


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class WakeTest(unittest.TestCase):
    def setUp(self):
        stack = self.enterContext(contextlib.ExitStack())
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.world = self.root / "world"
        stack.enter_context(patch.multiple(k, ROOT=self.root, WORLD=self.world, DOCS=self.root / "docs",
                                           ROUND_PAUSE=0, ENCOUNTER_PAUSE=0, LONG_ROUNDS=4, DAILY_BUDGET=160000))
        stack.enter_context(patch.dict(os.environ, {"KNIGHT_SCHEDULED": "1", "KNIGHT_PRACTICE": "1",
                                                     "KNIGHT_ROOT": str(self.root)}, clear=True))
        stack.enter_context(patch("datetime.datetime", Clock))
        stack.enter_context(patch("urllib.request.urlopen", side_effect=AssertionError("network")))
        stack.enter_context(patch("subprocess.run", side_effect=AssertionError("Git")))
        stack.enter_context(patch.object(k.visits, "display_counts", return_value=None))
        self.visits = stack.enter_context(patch.object(k.visits, "fetch", return_value=[]))
        stack.enter_context(patch.object(k.craft, "wiki_random", return_value=None))
        self.study = stack.enter_context(patch.object(k.craft, "wiki_study", return_value=("Book", "Test")))
        stack.enter_context(patch.object(k.weather, "update", return_value={"periods": []}))
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.callback(random.setstate, random.getstate())
        random.seed(17)
        Clock.at = Clock(2026, 1, 5, 14, tzinfo=dt.timezone.utc)
        self.wake("rest")  # first use
        Clock.at += dt.timedelta(hours=2)

    def wake(self, *choices, fail=None):
        brain = Script(*choices, fail=fail)
        with patch.object(k, "FakeBrain", return_value=brain), patch.object(sys, "argv", ["knight", "--fake"]):
            k.main()
        return brain

    def test_corruption_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "backup"
            shutil.copytree(self.root, good)
            for name, damage in (("identity.json", None), ("memory.json", "{"), ("keep.json", "[]"),
                                 ("usage.json", None), ("plan.json", None), ("needs.json", "{}"),
                                 ("diary.jsonl", '{"time":'), ("known.json", "null"), ("meta.json", "{"),
                                 ("body.json", "{"), ("creatures.json", "{"), ("bestiary.json", "{")):
                with self.subTest(name=name):
                    path = self.world / name
                    if damage is None:
                        path.unlink()
                    else:
                        path.write_text(damage, encoding="utf-8")
                    before = snapshot(self.root)
                    with self.assertRaisesRegex(ValueError, re.escape(name)):
                        self.wake("craft")
                    self.assertEqual(snapshot(self.root), before)
                    path.unlink(missing_ok=True)
                    shutil.copytree(good, self.root, dirs_exist_ok=True)
            self.assertEqual(snapshot(self.root), snapshot(good))
            self.wake("craft")
            self.assertEqual(k.load("identity.json", {})["wakeups"], 2)

    def test_failed_glance_counts_minutes_once(self):
        Clock.at -= dt.timedelta(minutes=90)
        self.assertEqual(k.check_in_mode("short"), "glance")
        self.wake(fail="glance")
        after = k.load("needs.json", {})
        self.assertEqual(k.load("health.json", {})["failed_in_row"], 1)
        self.wake()
        self.assertEqual([k.load("needs.json", {})[n] for n in k.life.NEEDS], [after[n] for n in k.life.NEEDS])
        self.assertFalse(k.load("health.json", {})["unwell"])

    def test_interrupted_construction(self):
        keep = k.life.load_keep(self.world)
        keep["repairs"]["doorway"] = 3
        k.life.save_keep(self.world, keep)
        self.visits.return_value = [{"time": k.iso(Clock.at - dt.timedelta(minutes=10)),
                                     "kind": "gift", "item": "pebble", "who": "aaaaaaaaaaaa"}]
        before = snapshot(self.root)
        with patch.object(k.Knight, "reflect", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.wake("raise")
        self.assertEqual(snapshot(self.root), before)
        self.wake("raise")
        saved = snapshot(self.root)
        self.wake()
        self.assertEqual(snapshot(self.root), saved)
        self.assertEqual([b["done"] for b in k.life.load_keep(self.world)["buildings"]], [1])
        self.assertEqual(len(k.load("gifts.json", [])), 1)
        self.assertEqual(len(k.read_lines("diary.jsonl")), 3)
        self.assertEqual(sum(e.get("activity") == "raise" for e in k.read_lines("evidence.jsonl")), 1)

    def test_publication_failure_is_visible(self):
        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "KNIGHT_PRACTICE": ""}):
            def git(cmd, **kw):
                if cmd[1] == "push":
                    raise subprocess.CalledProcessError(1, cmd)
                return subprocess.CompletedProcess(cmd, int(cmd[1] == "diff"))

            with patch("subprocess.run", side_effect=git) as run, patch("time.sleep"):
                with self.assertRaises(subprocess.CalledProcessError):
                    k.checkpoint("test")
                calls = [c.args[0][1] for c in run.call_args_list]
                self.assertEqual(calls.count("commit"), 1)
                self.assertEqual(calls.count("push"), 3)

    def test_restart_during_install(self):
        inbox = self.world / "inbox"
        inbox.mkdir()
        (inbox / "fixture.json").write_text(json.dumps({"time": k.iso(), "from": "Test",
                                                       "letter": "How goes the garden?"}), encoding="utf-8")
        replace = Path.replace

        def interrupt(path, dest):
            if dest == self.world / "memory.json":
                raise OSError("stopped during installation")
            return replace(path, dest)

        with patch.object(Path, "replace", interrupt), self.assertRaisesRegex(OSError, "installation"):
            self.wake("craft")
        self.assertTrue((self.root / ".knight-ready").exists())
        (inbox / "later.json").write_text('{"from":"Other","letter":"Hello there."}', encoding="utf-8")
        self.wake()  # finishes installation before reading the schedule
        self.assertFalse((self.root / ".knight-ready").exists())
        self.assertEqual([p.name for p in inbox.iterdir()], ["later.json"])
        self.assertEqual(len(k.read_lines("letters.jsonl")), 1)
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)
        self.assertEqual(k.today_usage()["wakeups"], 2)
        self.assertEqual(k.load("recent.json", []), k.read_lines("diary.jsonl"))

    def test_model_outage_then_recovery(self):
        for i in range(4):
            with self.assertRaises(k.LLMError):
                self.wake("craft", fail="reflect")
            self.assertEqual(k.load("health.json", {})["failed_in_row"], i + 1)
            self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 0)
        self.assertTrue(k.load("health.json", {})["unwell"])
        spent = k.today_usage()["tokens"]
        self.assertGreater(spent, 4000)
        self.wake("craft")
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)
        self.assertGreater(k.today_usage()["tokens"], spent)
        self.assertFalse(k.load("health.json", {})["unwell"])

    def test_day(self):
        # Each call reopens disk. Miss the 18:00 check, cross UTC midnight
        # and the keeper's midnight, sleep, then read yesterday's work.
        schedule = [(16, "wake"), (16.5, "glance"), (20, "wake"), (22, "wake"), (24, "wake"),
                    (26.5, "wake"), (27, "glance"), (29, "sleep"), (31, "sleep"), (33, "sleep"),
                    (35, "sleep"), (37, "wake")]
        for hour, mode in schedule:
            Clock.at = Clock(2026, 1, 5, tzinfo=dt.timezone.utc) + dt.timedelta(hours=hour)
            self.assertEqual(k.check_in_mode(k.pick_session("short")), mode)
            before = len(k.read_lines("diary.jsonl"))
            choices = ("craft", "study", "rest", "wander") if hour == 26.5 else ("rest",)
            brain = self.wake(*choices)
            self.assertEqual(len(brain.options), len(choices) if mode == "wake" else 0)
            self.assertEqual(len(k.read_lines("diary.jsonl")), before + int(mode == "wake"))
            if hour == 26.5:
                self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], "evening")
                self.assertIn("made A small lantern", brain.reflections[0])
                self.assertIn("studied 'Book'", brain.reflections[0])
            if hour == 20:
                lived = [e for e in k.read_lines("evidence.jsonl") if e["kind"] == "lived"][-1]
                self.assertEqual(k.minutes_since(lived["since"]), 210)
            if hour == 24:
                self.assertEqual(k.today_usage()["wakeups"], 1)
            saved = snapshot(self.root)
            self.wake()
            self.assertEqual(snapshot(self.root), saved)
        knight = k.Knight(None, "short")
        self.assertEqual(knight.identity["nights_slept_through"], 4)
        self.assertEqual(len(knight.keep["objects"]), 1)
        self.assertEqual(knight.diary, k.load("recent.json", []))
        self.assertEqual(knight.identity["wakeups"], 7)

    def test_dst_elapsed(self):
        for month, day in ((3, 8), (11, 1)):  # Eastern spring and autumn transitions in 2026
            start = Clock(2026, month, day, 5, 30, tzinfo=dt.timezone.utc)
            Clock.at = start + dt.timedelta(hours=2)
            k.save("plan.json", {"start": k.iso(start), "steps": [{"place": "fire", "action": "sit", "minutes": 120}]})
            k.save("needs.json", dict.fromkeys(k.life.NEEDS, 40) | {"updated": k.iso(start)})
            self.assertEqual(k.minutes_since(k.iso(start)), 120)
            self.wake()
            self.assertEqual(k.load("needs.json", {})["rest"], 46)
            self.wake()
            self.assertEqual(k.load("needs.json", {})["rest"], 46)

    def test_choices(self):
        # Same needs and context for every request. At 11 standard time felling is open, fishing closed.
        baseline = {"draw", "write", "study", "build", "craft", "rest", "sleep", "wander",
                    "raise", "fell", "invent", "stone-counting"}
        source = self.root
        for full, spent in ((False, False), (True, False), (True, True)):
            for request in ("craft", "study", "rest", "stone-counting", "obsolete", "invent"):
                with self.subTest(full=full, spent=spent, request=request), tempfile.TemporaryDirectory() as tmp, \
                        patch.multiple(k, ROOT=Path(tmp), WORLD=Path(tmp) / "world", DOCS=Path(tmp) / "docs"):
                    shutil.copytree(source, tmp, dirs_exist_ok=True)
                    random.seed(17)
                    brain = Script(request)
                    knight = k.Knight(brain, "short")
                    knight.needs.update(dict.fromkeys(k.life.NEEDS, 50))
                    knight.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
                    knight.keep["objects"], knight.keep["buildings"] = [], []
                    knight.keep["wood"]["timber"] = 0
                    knight.memory["pastimes"] = [{"slug": "stone-counting", "name": "Counting stones",
                                                  "kind": "thoughtful", "about": "Test", "times": 1,
                                                  "place": "fire", "action": "sit", "strength": 1}]
                    expected = baseline.copy()
                    if full:
                        for key in k.life.STRUCTURES:
                            building = k.life.start_building(knight.keep, key)
                            while not building["finished"]:
                                k.life.raise_work(knight.keep)
                        expected.remove("raise")
                    if spent:
                        knight.needs["rest"] = 5
                        expected -= {"craft", "build", "fell"}
                    decision = knight.decide(knight.context(None, None), 0)
                    self.assertEqual(set(brain.options[0]), expected)
                    accepted = request if request in expected else "rest"
                    self.assertEqual(decision["activity"], accepted)
                    knight.act(decision)
                    event = knight.events[-1]
                    done = "wander" if accepted == "invent" else accepted
                    self.assertEqual(event["activity"], done)
                    self.assertEqual(len(knight.keep["objects"]), int(done == "craft"))
                    self.assertEqual(knight.memory["pastimes"][0]["times"], 1 + int(done == "stone-counting"))
                    if done == "study":
                        self.assertIn("studied 'Book'", event["summary"])
                    evidence = k.read_lines("evidence.jsonl")[-1]
                    self.assertEqual(evidence["activity"], done)
                    self.assertEqual(evidence["after"]["rest"] - evidence["before"]["rest"],
                                     {"rest": 12, "craft": -6 if full else -8, "stone-counting": -3,
                                      "study": -5, "wander": -3}[done])
                    knight.reflect(decision, None)
                    self.assertIn(event["summary"], brain.reflections[0])
                    self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], done)

    def test_failed_study_and_craft(self):
        self.study.return_value = None
        study = self.wake("study")
        self.assertIn("found nothing", study.reflections[0])
        Clock.at += dt.timedelta(hours=2)
        failed = self.wake("craft", fail="craft")
        self.assertIn("tried to craft", failed.reflections[0])
        self.assertFalse(k.read_lines("evidence.jsonl")[-1]["ok"])
        self.assertEqual(k.life.load_keep(self.world)["objects"], [])
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], "craft")

    def test_decline(self):
        games = k.visits.games
        table = games.Table(speak=lambda *a: '{"play":false}', record=self.fail)
        state = json.loads((k.DOCS / "data/state.json").read_bytes())
        state["status"] = {"awake": True, "since": k.iso(), "place": "desk", "action": "write"}
        with patch.object(games.threading.Thread, "start", games.threading.Thread.run):
            self.assertTrue(table.invite("test", "", "tictactoe", state, {})[0])
        self.assertEqual(table.view("test")["table"]["reason"], "choice")

    def test_refresh_failure(self):
        index = k.DOCS / "index.html"
        before = index.read_bytes()
        with patch.object(k.site_builder, "build", side_effect=OSError("display")):
            self.wake("craft")
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)
        Clock.at += dt.timedelta(hours=2)
        self.wake("rest")
        self.assertNotEqual(index.read_bytes(), before)

    def test_retirement_and_limit(self):
        # Only dummy HTTP responses, no API keys or live model access.
        brain = llm.Brain("fixture", world=self.world)
        old = brain.models["main"]
        other = llm.LADDER["main"][1]
        gone = urllib.error.HTTPError("fixture", 404, "", {}, io.BytesIO())
        reply = io.BytesIO(b'{"choices":[{"message":{"content":"ok"}}]}')
        reply.headers = {}
        with patch("urllib.request.urlopen", side_effect=[gone, reply]) as http, \
                patch.object(llm, "available_models", return_value={other}), patch.object(llm, "LIVE", True):
            self.assertEqual(brain.chat([]), "ok")
            self.assertEqual(http.call_count, 2)
        self.assertNotEqual(other, old)
        self.assertEqual(llm.chosen_models(self.world)["main"], other)
        with patch.object(Script, "chat", side_effect=llm.DailyLimit(other, 80000)):
            self.wake()
        self.assertEqual(k.daily_budget(), 70000)
        self.assertTrue(k.today_usage()["limit_reached"])
        Clock.at += dt.timedelta(hours=2)
        self.assertFalse(self.wake().options)
        Clock.at += dt.timedelta(days=1)
        self.assertEqual(len(self.wake("rest").options), 1)

    def test_limit_before_birth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.multiple(k, ROOT=root, WORLD=root / "world", DOCS=root / "docs"):
                with patch.object(Script, "chat", side_effect=k.DailyLimit(llm.MAIN_MODEL)):
                    self.wake()
                self.assertTrue(k.today_usage()["limit_reached"])
                self.assertFalse(k.load("identity.json", {}))
                Clock.at += dt.timedelta(days=1)
                self.wake("rest")
                self.assertEqual(k.load("identity.json", {})["wakeups"], 1)

    def test_limit_mid_wake(self):
        (self.world / "letters.md").write_text("A test letter.", encoding="utf-8")
        with patch.object(k.Knight, "reflect", side_effect=k.DailyLimit(llm.MAIN_MODEL)):
            self.wake("craft")
        self.assertTrue(k.today_usage()["limit_reached"])
        self.assertEqual(k.load("plan.json", {})["steps"][0]["action"], "sleep")
        self.assertFalse(k.life.load_keep(self.world)["objects"])
        self.assertFalse(k.load("memory.json", {})["letters_seen"])
        Clock.at += dt.timedelta(days=1)
        self.wake("craft")
        self.assertEqual(len(k.read_lines("letters.jsonl")), 1)
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)

    def full_help(self):
        os.environ["KNIGHT_CREATURES"] = "on"
        a = {"id": "ashwolves-202601051600", "kind": "ashwolves", "day": "2026-01-05",
             "start": k.iso(), "end": k.iso(Clock.at + dt.timedelta(hours=1))}
        k.save("creatures.json", {"appearances": [a]})
        self.visits.return_value = [{"kind": "help", "item": f"{a['id']}:k{i}aaaa",
                                     "time": k.iso(Clock.at - dt.timedelta(minutes=15))}
                                    for i in range(k.visits.HELP_FULL)]

    def test_drive_off(self):
        self.full_help()
        before = snapshot(self.root)
        with patch.object(sys, "argv", ["knight", "--is-due"]):
            k.main()
        unchanged = before == snapshot(self.root)
        self.wake()
        self.assertEqual(len(k.read_lines("encounters.jsonl")), 1)
        self.assertEqual(len(k.load("memory.json", {})["beings_since"]), 1)
        self.assertTrue(unchanged)
        self.wake("rest")
        self.assertEqual(len(k.read_lines("encounters.jsonl")), 1)

    def test_interrupted_encounter(self):
        os.environ["KNIGHT_CREATURES"] = "on"
        k.save("creatures.json", {"appearances": [{"kind": "ashwolves", "id": "ashwolves-202601051600",
                "day": "2026-01-05", "start": k.iso(), "end": k.iso(Clock.at + dt.timedelta(hours=1))}]})

        def interrupted(knight, being):
            knight.brain.tokens_by_model["fake"] = 501
            knight.keep["repairs"]["wall"] += 1
            raise k.LLMError("lost second step")

        tokens = k.today_usage()["tokens"]
        with patch.object(k.Knight, "encounter", interrupted):
            self.wake()
        self.assertEqual(k.today_usage()["tokens"], tokens + 501)
        self.assertEqual(k.life.load_keep(self.world)["repairs"]["wall"], 0)
        self.assertFalse(k.read_lines("encounters.jsonl"))
        chat = Script.chat

        def limit(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: encounter_after"):
                raise k.DailyLimit(llm.MAIN_MODEL)
            return chat(brain, messages, **kw)

        with patch.object(Script, "chat", limit):
            self.wake()
        self.assertTrue(k.today_usage()["limit_reached"])
        self.assertEqual(len(k.read_lines("encounters.jsonl")), 1)

    def test_malformed_reflection(self):
        tokens = k.today_usage()["tokens"]
        chat = Script.chat

        def malformed(brain, messages, **kw):
            reply = chat(brain, messages, **kw)
            return "null" if messages[-1]["content"].startswith("TASK: reflect") else reply

        with patch.object(Script, "chat", malformed), self.assertRaises(k.LLMError):
            self.wake("craft")
        self.assertGreater(k.today_usage()["tokens"], tokens)
        self.assertFalse(k.life.load_keep(self.world)["objects"])
        self.assertEqual(k.load("health.json", {})["failed_in_row"], 1)

    def test_preview_and_transient_push(self):
        before = snapshot(self.world)
        pushes, commits = [], []

        def git(cmd, **kw):
            if cmd[1] == "commit":
                commits.append(snapshot(self.world))
            if cmd[1] == "push":
                pushes.append(cmd)
                if len(pushes) == 3:
                    raise subprocess.CalledProcessError(1, cmd)
            return subprocess.CompletedProcess(cmd, int(cmd[1] == "diff"))

        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "KNIGHT_PRACTICE": ""}), \
                patch("subprocess.run", side_effect=git), patch("time.sleep"):
            self.wake("craft")
        self.assertEqual(commits, [before, before, snapshot(self.world)])
        self.assertEqual(len(pushes), 4)
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)

    def test_failed_pull_blocks_push(self):
        def git(cmd, **kw):
            if cmd[1] == "pull":
                raise subprocess.CalledProcessError(1, cmd)
            self.assertNotEqual(cmd[1], "push")
            return subprocess.CompletedProcess(cmd, 0)

        with patch.dict(os.environ, {"GITHUB_ACTIONS": "true", "KNIGHT_PRACTICE": ""}), \
                patch("subprocess.run", side_effect=git), patch("time.sleep"), \
                self.assertRaises(subprocess.CalledProcessError):
            k.checkpoint("test")

    def test_provider_retries(self):
        with patch("urllib.request.urlopen", side_effect=TimeoutError) as http, \
                patch.object(llm, "LIVE", True), patch("time.sleep"):
            with self.assertRaisesRegex(k.LLMError, "gave up"):
                llm.Brain("fixture", world=self.world).chat([])
            self.assertEqual(http.call_count, 6)

    def test_condensation_failure_after_reflection(self):
        memory = k.load("memory.json", {})
        memory["entries_since_condense"] = 7
        k.save("memory.json", memory)
        self.wake("craft", fail="condense")
        self.assertEqual(k.load("memory.json", {})["entries_since_condense"], 8)
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], "craft")
        self.wake()
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)

    def test_optional_replies_after_reflection(self):
        memory = k.load("memory.json", {})
        memory.update(summary="Existing history", entries_since_condense=7)
        k.save("memory.json", memory)
        chat = Script.chat

        def malformed(brain, messages, **kw):
            task = messages[-1]["content"].splitlines()[0]
            if task == "TASK: condense":
                return '{"summary":"Incomplete", "add":1}'
            if task == "TASK: questions":
                return "null"
            return chat(brain, messages, **kw)

        with patch.object(Script, "chat", malformed):
            self.wake("craft")
        self.assertEqual(k.load("memory.json", {})["summary"], "Existing history")
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], "craft")
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)

    def test_help_survives_other_failure(self):
        self.full_help()
        with patch.object(k, "check_in_mode", return_value="wake"), self.assertRaises(k.LLMError):
            self.wake("craft", fail="reflect")
        self.assertEqual(len(k.read_lines("encounters.jsonl")), 1)
        self.assertEqual(len(k.load("memory.json", {})["beings_since"]), 1)
        self.assertFalse(k.life.load_keep(self.world)["objects"])

    def test_limit_after_action(self):
        chat = Script.chat

        def limit(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: questions"):
                raise k.DailyLimit(llm.MAIN_MODEL)
            return chat(brain, messages, **kw)

        with patch.object(Script, "chat", limit):
            self.wake("craft")
        self.assertTrue(k.today_usage()["limit_reached"])
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["activity"], "craft")
        self.assertEqual(k.load("identity.json", {})["wakeups"], 2)


if __name__ == "__main__":
    unittest.main()
