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

fetch_visits = k.visits.fetch  # exercise the real reader under OfflineWorld's network guard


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
        self.prompts = {}

    def chat(self, messages, **kw):
        text = messages[-1]["content"]
        task = text.splitlines()[0].split()[-1]
        self.prompts[task] = messages
        if task == self.fail:
            raise k.LLMError("offline")
        reply = super().chat(messages, **kw)
        if task == "decide":
            self.options.append(ast.literal_eval(re.search(r"activity must be one of (\[.*?\])\.", text)[1]))
            request = next(self.choices)
            return json.dumps(request if isinstance(request, dict) else {"activity": request, "subject": "forge"})
        if task == "reflect":
            self.reflections.append(text)
        if task == "glance":
            return '{"thought":"Test", "change_plan":false}'
        return reply


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class OfflineWorld(unittest.TestCase):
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


class ReturningVisitorTest(OfflineWorld):
    A, B = "aaaaaaaaaaaa", "bbbbbbbbbbbb"

    def run_row(self, number, who, kind="gift", item="pebble"):
        tag = f"@{who} · " if who else ""
        return {"id": number, "event": "workflow_dispatch", "head_branch": "main",
                "conclusion": "success", "created_at": k.iso(Clock.at - dt.timedelta(minutes=10)),
                "display_title": f"Visit · {kind} · {tag}{item}"}

    def deliver(self, *pages):
        def fetch(since, until):
            replies = [io.BytesIO(json.dumps({"workflow_runs": rows}).encode()) for rows in pages]
            with patch.dict(os.environ, {"KNIGHT_PRACTICE": ""}), patch("urllib.request.urlopen", side_effect=replies):
                return fetch_visits(since, until, repo="fixture/keep")

        self.visits.side_effect = fetch
        knight = k.Knight(k.FakeBrain(), "short")
        knight.notice_visits()
        k.save("memory.json", knight.memory)
        k.save("needs.json", knight.needs)
        return knight

    def test_one_gift_across_pages_caps_and_restart(self):
        gift = self.run_row(810001, self.A)
        first = self.deliver([gift] * 100, [gift])
        self.assertEqual(first.memory["visits_today"]["gift"], 1)
        self.assertEqual(len(k.load("gifts.json", [])), 1)
        self.assertFalse(first.known_now)
        Clock.at += dt.timedelta(hours=1)
        again = self.deliver([gift])
        self.assertFalse(again.had_visitors)
        self.assertEqual(k.known.load(self.world)["people"][self.A]["visits"], 1)
        self.assertEqual(again.needs["spirit"], first.needs["spirit"])
        Clock.at -= dt.timedelta(hours=1)
        rewind = self.deliver([gift])
        self.assertEqual(rewind.memory["visits_seen_until"], again.memory["visits_seen_until"])
        Clock.at += dt.timedelta(hours=2)
        more = self.deliver([self.run_row(i, who) for i, who in enumerate([self.A, self.A, self.B], 2)])
        self.assertEqual(more.memory["visits_today"]["gift"], 3)
        self.assertEqual(len(k.load("gifts.json", [])), 3)
        self.assertNotIn(self.B, k.known.load(self.world)["people"])

    def test_return_after_gift_and_shared_name(self):
        self.deliver([self.run_row(1, self.A), self.run_row(2, self.B, "knock", "-")])
        Clock.at += dt.timedelta(days=1)
        visit = self.deliver([self.run_row(3, self.A, "sit", "hands:bye:Mia:-"),
                              self.run_row(4, self.B, "sit", "stick:bye:Mia:-"),
                              self.run_row(8, self.A, "game", "tictactoe:won:Mia:5"),
                              self.run_row(9, "", "game", "tictactoe:drew:Mia:9")])
        records = {who: (label, rec) for label, who, rec in visit.known_now}
        self.assertEqual(set(records), {self.A, self.B})
        self.assertEqual([rec["names"] for _, rec in records.values()], [["Mia"], ["Mia"]])
        lines = {row[1]: k.known.lines([row]) for row in visit.known_now}
        self.assertIn("Before: left a smooth pebble", lines[self.A])
        self.assertNotIn("pebble", lines[self.B])
        self.assertNotIn(self.A, visit.visit_news)
        self.assertNotIn(self.B, visit.visit_news)
        self.assertIn(f"[{records[self.B][0]}] Mia sat with you by the fire (they handed you a stick", visit.visit_news)
        self.assertIn(f"with [{records[self.A][0]}] Mia, you won", visit.visit_news)
        self.assertIn("with Mia, a draw", visit.visit_news)
        self.assertIn("Only matching labels link visitors here", visit.visit_news)
        self.assertEqual(set(visit.memory["games"]["tictactoe"]["people"]), {"mia"})
        k.known.settle(self.world, visit.known_now,
                       [{"who": records[self.A][0], "note": "A smooth stone."}], Clock.at)
        Clock.at += dt.timedelta(days=1)
        anonymous = self.deliver([self.run_row(5, "", "sit", "hands:bye:Mia:-")])
        self.assertFalse(anonymous.known_now)
        self.assertNotIn("stone", anonymous.visit_news)
        self.assertNotIn("pebble", anonymous.visit_news)
        Clock.at += dt.timedelta(hours=1)
        other = self.deliver([self.run_row(6, self.B, "knock", "-")])
        self.assertNotIn("stone", other.visit_news)
        self.assertNotIn("pebble", other.visit_news)
        Clock.at += dt.timedelta(hours=1)
        self.assertIn("stone", self.deliver([self.run_row(7, self.A, "knock", "-")]).visit_news)

    def test_uncertain_source_and_anonymous_gift(self):
        row = self.run_row(1, self.A)
        visit = self.deliver([row, self.run_row(1, self.B), row,
                              dict(row, id=None), dict(row, id=2, conclusion="failure"),
                              dict(row, id=3, head_branch="study"), dict(row, id=4, event="push"),
                              self.run_row(5, self.A, "help", f"ashwolves-202601050000:{self.B}:Mia"),
                              self.run_row(6, ""), dict(row, id=7, created_at="bad date")])
        self.assertEqual(k.known.load(self.world)["people"], {})
        self.assertEqual(visit.memory["visits_today"]["gift"], 1)
        self.assertIn("smooth pebble", visit.visit_news)
        self.assertEqual(set(k.load("gifts.json", [])[0]), {"item", "time", "number"})
        target = {"id": "ashwolves-202601050000", "start": k.iso(Clock.at - dt.timedelta(minutes=20)),
                  "end": k.iso(Clock.at + dt.timedelta(minutes=10))}
        help_row = {"kind": "help", "item": f"{target['id']}:{self.B}:Mia", "time": k.iso()}
        self.assertEqual(k.visits.help_for(target, [dict(help_row, who=self.A)])["count"], 0)
        self.assertEqual(k.visits.help_for(target, [help_row])["names"], ["Mia"])
        self.assertEqual(k.visits.help_for(target, [dict(help_row, who=self.B)])["names"], ["Mia"])

    def test_waiting_memory_is_not_a_new_visit(self):
        people = [c * 12 for c in "abcd"]
        self.deliver([self.run_row(i, who, "sit", "hands:bye:Mia:-") for i, who in enumerate(people, 1)])
        Clock.at += dt.timedelta(days=1)
        busy = self.deliver([self.run_row(i, who, "knock", "-") for i, who in enumerate(people, 5)])
        self.assertEqual(len(busy.known_now), 3)
        k.known.settle(self.world, busy.known_now, [], Clock.at)
        Clock.at += dt.timedelta(hours=1)
        quiet = self.deliver([])
        self.assertEqual(len(quiet.known_now), 1)
        self.assertFalse(quiet.had_visitors)
        self.assertNotIn("Since you last looked", quiet.visit_news)
        Clock.at += dt.timedelta(hours=1)
        stranger = self.deliver([self.run_row(9, "", "sit", "stick:bye:Mia:-")])
        self.assertIn("Earlier visits only", stranger.visit_news)
        self.assertNotIn("Familiar visitors this time", stranger.visit_news)
        self.assertNotIn("[A] Mia sat", stranger.visit_news)

    def test_a_busy_visit_stays_in_today(self):
        self.deliver([self.run_row(1, self.A, "knock", "-")])
        Clock.at += dt.timedelta(days=1)
        rows = [("gift", "pebble"), ("knock", "-"), ("candle", "-"), ("question", "d0"), ("gift", "oak"),
                ("game", "tictactoe:won:Mia:5"), ("game", "tictactoe:lost:Mia:7"), ("game", "tictactoe:drew:Mia:9"),
                ("sit", "hands:bye:Mia:-"), ("knock", "-")]
        visit = self.deliver([self.run_row(i, self.A, *row) for i, row in enumerate(rows, 2)])
        line = k.known.lines(visit.known_now)
        recently, before = line.split(" Before: ")
        self.assertIn("left a smooth pebble", recently)
        self.assertEqual(before, "knocked.")
        k.known.settle(self.world, visit.known_now, [], Clock.at)
        Clock.at += dt.timedelta(hours=1)
        again = k.known.lines(self.deliver([self.run_row(20, self.A, "candle", "-")]).known_now)
        self.assertIn("Recently they lit a candle in your window. Before:", again)
        self.assertIn("knocked (x3)", again)

    def test_a_crowd_does_not_displace_someone_he_noted(self):
        self.deliver([self.run_row(1, self.A, "knock", "-"), self.run_row(2, self.B, "knock", "-")])
        Clock.at += dt.timedelta(days=1)
        visit = self.deliver([self.run_row(3, self.A, "knock", "-"), self.run_row(4, self.B, "knock", "-")])
        label = next(label for label, who, _ in visit.known_now if who == self.A)
        k.known.settle(self.world, visit.known_now, [{"who": label, "note": "Kind."}], Clock.at)
        Clock.at += dt.timedelta(hours=1)
        crowd = [{"kind": "knock", "item": "-", "who": f"{i:012x}", "time": k.iso()} for i in range(500)]
        k.known.update(self.world, crowd, k.known.deed, lambda e: None)
        people = k.known.load(self.world)["people"]
        self.assertEqual(len(people), k.known.KEEP_MOST)
        self.assertLessEqual({self.A, self.B}, set(people))
        regulars = {f"{i:012x}": dict(people[self.B], last=k.iso()) for i in range(k.known.KEEP_MOST)}
        k.known.save(self.world, {"people": {self.A: people[self.A], **regulars}})   # his note, longest gone of all
        k.known.update(self.world, crowd[:1], k.known.deed, lambda e: None)
        self.assertIn(self.A, k.known.load(self.world)["people"])
        noted = {f"{i:012x}": dict(people[self.A], last=k.iso()) for i in range(k.known.KEEP_MOST + 5)}
        k.known.save(self.world, {"people": noted})
        k.known.update(self.world, crowd[:1], k.known.deed, lambda e: None)
        self.assertEqual(len(k.known.load(self.world)["people"]), k.known.KEEP_MOST)   # still bounded

    def test_someone_new_can_become_known_when_his_memory_is_full(self):
        known, day = k.known, dt.timedelta(days=1)
        old = {"first": k.iso(), "last": k.iso(), "visits": 9, "days": [f"2025{i:04d}" for i in range(9)], "did": {},
               "times": {}, "names": [], "since": [], "call": "", "note": "Came often.", "pending": None}
        friend = dict(old, note="", days=old["days"][:5], last=k.iso(Clock.at - 40 * day))
        twice = dict(old, note="", days=old["days"][:2])
        for crowd in (old, twice):               # full of people he has noted, or of people who came twice
            known.save(self.world, {"people": {self.B: friend, **{f"{i:012x}": dict(crowd) for i in range(known.KEEP_MOST - 1)}}})
            for days in (1, 2):
                Clock.at += day
                known.update(self.world, [{"kind": "knock", "item": "-", "who": self.A, "time": k.iso()}],
                             known.deed, lambda e: None)
            self.assertIn(self.A, [who for _, who, _ in known.for_thoughts(self.world, Clock.at)])
            self.assertEqual(len(known.load(self.world)["people"]), known.KEEP_MOST)
        self.assertIn(self.B, known.load(self.world)["people"])      # five days outlast a crowd who came on two

    def test_labels_written_other_ways(self):
        chosen = [("A", self.A, {"names": ["Mia"]}), ("B", self.B, {})]
        for wrote, reads in (("[A, B] came.", "Mia and a visitor came."), ("[B & A] came.", "A visitor and Mia came."),
                             ("Visitor [B] came.", "Visitor came."), ("I waved at the visitor [B].", "I waved at the visitor."),
                             ("The visitor [A] left.", "The visitor Mia left."), ("[A, D] and list[A, B]", "[A, D] and list[A, B]")):
            self.assertEqual(k.known.unlabel(wrote, chosen), reads)

    def test_help_counts_once_and_within_the_day(self):
        being = "ashwolves-202601050000"
        rows = [self.run_row(i, f"{i:012x}", "help", f"{being}:{i:012x}") for i in range(1, 91)]
        first = self.deliver(rows)
        cap = k.visits.DAILY_CAPS["help"]
        self.assertEqual(len(k.known.load(self.world)["people"]), cap)
        self.assertFalse(first.had_visitors)
        Clock.at += dt.timedelta(hours=1)
        self.deliver([self.run_row(200, self.A, "help", f"{being}:{self.A}")])   # the same day, already full
        self.assertNotIn(self.A, k.known.load(self.world)["people"])
        Clock.at += dt.timedelta(days=1)
        self.deliver([self.run_row(i, self.A, "help", f"{being}:{self.A}") for i in (301, 302)])
        self.assertEqual(k.known.load(self.world)["people"][self.A]["visits"], 1)
        target = {"id": being, "start": k.iso(Clock.at - dt.timedelta(minutes=20)),
                  "end": k.iso(Clock.at + dt.timedelta(minutes=10))}
        event = {"kind": "help", "item": f"{being}:{self.A}", "who": self.A, "time": k.iso()}
        self.assertEqual(k.visits.help_for(target, [event])["count"], 1)      # the meeting's own count is untouched

    def test_labels_stay_out_of_what_he_writes(self):
        self.deliver([self.run_row(1, self.A, "knock", "-"), self.run_row(2, self.B, "sit", "hands:bye:Mia:-")])
        Clock.at += dt.timedelta(days=1)
        rows = [self.run_row(3, self.A, "knock", "-"), self.run_row(4, self.B, "sit", "hands:bye:Mia:-")]
        knight = self.deliver(rows)
        a, b = (next(l for l, who, _ in knight.known_now if who == person) for person in (self.A, self.B))
        reply = {"diary": f"[{b}] Mia sat a while. [{a}] knocked. I nodded to [{a}] and to Mia [{b}]. shelf[{a}] stays.",
                 "plan": [{"thoughts": [f"Will [{b}] come back?"]}],
                 "visitors_noted": [{"who": f"[{a}]", "call": f"[{a}]", "note": f"[{a}] knocks softly."}]}
        with patch.object(knight.brain, "chat", return_value=json.dumps(reply)):
            said = knight.ask("reflect", "test")
        self.assertEqual(said["diary"], "Mia sat a while. A visitor knocked. I nodded to a visitor and to Mia. "
                                        f"shelf[{a}] stays.")
        self.assertEqual(said["plan"][0]["thoughts"], ["Will Mia come back?"])
        self.assertEqual(said["visitors_noted"], [{"who": f"[{a}]", "call": "", "note": "A visitor knocks softly."}])
        k.known.settle(self.world, knight.known_now, said["visitors_noted"], Clock.at)
        self.assertEqual(k.known.load(self.world)["people"][self.A]["note"], "A visitor knocks softly.")

    def test_legacy_save_has_no_inferred_giver(self):
        gift = {"time": k.iso(Clock.at - dt.timedelta(days=2)), "item": "pebble"}
        k.save("gifts.json", [gift])
        old = {"first": gift["time"], "last": gift["time"], "pending": gift["time"],
               "days": ["20260103", "20260104"], "visits": 2, "times": {"morning": 2},
               "names": ["Mia"], "did": {"knocked": 2}, "since": ["knocked"],
               "call": "the early one", "note": "I remember the knock."}
        k.known.save(self.world, {"people": {self.A: old, "oldtag": dict(old, note="Uncertain.")}})
        visit = self.deliver([self.run_row(1, self.A, "knock", "-")])
        self.assertIn("I remember the knock.", visit.visit_news)
        self.assertNotIn("Uncertain.", visit.visit_news)
        self.assertNotIn("pebble", visit.visit_news)
        self.assertEqual(k.load("gifts.json", []), [gift])

    def test_two_pebbles_from_same_named_visitors(self):
        rows = [self.run_row(91, self.A), self.run_row(92, self.B)]
        first = self.deliver(rows + rows)
        gifts = k.load("gifts.json", [])
        self.assertEqual([(g["number"], g["who"]) for g in gifts], [(1, self.A), (2, self.B)])
        self.assertEqual(gifts[0]["time"], gifts[1]["time"])
        self.assertFalse(first.known_now)
        Clock.at += dt.timedelta(days=1)
        visit = self.deliver([self.run_row(93, self.B, "sit", "hands:bye:Mia:-"),
                              self.run_row(94, self.A, "sit", "hands:bye:Mia:-")])
        labels = {who: label for label, who, _ in visit.known_now}
        visit.brain = Script({"activity": "draw", "subject": "shadows", "reference": "pebble-2",
                              "who": self.A, "impression": "invented"})
        decision = visit.decide(visit.context(None, ""), 0)
        prompt = visit.brain.prompts["decide"][-1]["content"]
        for n, who in enumerate((self.A, self.B), 1):
            self.assertIn(f"pebble-{n}: a smooth pebble from [{labels[who]}]", prompt)
            self.assertNotIn(who, prompt)
        with patch.object(visit, "ask", return_value="TITLE: Shade\nIMPRESSION: Too glossy.\n"
                          '```svg\n<svg><circle r="3"/></svg>\n```'), patch.object(
                              visit, "check", return_value=(True, "")) as check:
            visit.act(decision)
        self.assertIn("Too glossy.", str(check.call_args))
        before, used = k.load("gifts.json", [])
        self.assertEqual(before, gifts[0])
        self.assertEqual(used["who"], self.B)
        self.assertEqual(used["impression"], "Too glossy.")
        drawing = k.load("gallery.json", [])[-1]
        self.assertEqual(used["last_use"]["file"], drawing["file"])
        self.assertNotIn(self.B, str(drawing))
        self.assertEqual(k.read_lines("evidence.jsonl")[-1]["gift_number"], 2)
        visit.reflect(decision, "")
        self.assertIn(f"using a smooth pebble from [{labels[self.B]}] as a reference", visit.brain.reflections[0])
        self.assertNotIn(self.B, visit.brain.reflections[0])
        Clock.at += dt.timedelta(days=1)
        again = self.deliver([self.run_row(95, self.A, "knock", "-")])
        again.brain = Script({"activity": "draw", "reference": "pebble-1"})
        again.act(again.decide("", 0))
        one, two = k.load("gifts.json", [])
        self.assertEqual(two, used)
        self.assertEqual(one["who"], self.A)
        self.assertNotEqual(one["last_use"]["file"], two["last_use"]["file"])
        self.assertNotIn("Too glossy.", str(again.brain.prompts))

    def test_a_gift_beside_crafting_and_a_pastime(self):
        self.deliver([self.run_row(1, self.A), self.run_row(2, self.B)])
        origin = k.load("gifts.json", [])
        Clock.at += dt.timedelta(days=1)
        actor = self.deliver([self.run_row(3, self.B, "knock", "-")])
        actor.memory["pastimes"] = [{"slug": "stone-counting", "name": "Stone counting", "about": "counting",
                                     "place": "fire", "action": "sit", "kind": "thoughtful", "times": 3, "strength": 1.0}]
        label = next(l for l, who, _ in actor.known_now if who == self.B)
        actor.brain = Script({"activity": "craft", "subject": "a cup", "reference": "pebble-2"},
                             {"activity": "stone-counting", "reference": "pebble-2"},
                             {"activity": "craft", "subject": "a bowl"}, {"activity": "stone-counting"},
                             {"activity": "rest", "reference": "pebble-2"}, {"activity": k.INVENT, "reference": "pebble-2",
                              "new_pastime": {"name": "Humming", "about": "humming"}})
        design = {"name": "Cup", "about": "a cup", "placement": "table", "impression": "Cold and round.",
                  "parts": [{"shape": "box", "size": [.1, .1, .1], "pos": [0, .05, 0], "color": "#888888"}] * 3}
        real = actor.ask
        with patch.object(actor, "ask", side_effect=lambda task, *a, **kw: dict(design) if task == "craft"
                          else real(task, *a, **kw)) as ask, patch.object(actor, "check", return_value=(True, "")) as check:
            actor.act(actor.decide("", 0))
            told = next(c.args[1] for c in ask.call_args_list if c.args[0] == "craft")
            self.assertIn("a smooth pebble left at the gate. It stays as it is.", told)
            self.assertNotIn(f"[{label}]", told)
            self.assertIn("Cold and round.", check.call_args.args[2])
            one, two = k.load("gifts.json", [])
            self.assertEqual(one, origin[0])
            self.assertEqual({key: two[key] for key in origin[1]}, origin[1])       # where it came from never changes
            self.assertEqual((two["impression"], two["last_use"]["object"]), ("Cold and round.", "Cup"))
            actor.act(actor.decide("", 0))
            two = k.load("gifts.json", [])[1]
            self.assertEqual((two["impression"], two["last_use"]["pastime"]), ("Cold and round.", "stone-counting"))
            for event in actor.events:
                self.assertIn(f"You had a smooth pebble from [{label}] by you", event["reference_note"])
                self.assertNotIn("[", event["summary"])
            for _ in range(4):                       # not chosen, or not an activity it goes with
                actor.act(actor.decide("", 0))
                self.assertNotIn("gift_number", actor.events[-1])
            self.assertNotIn("impression", ask.call_args_list[-1].args[1])
            self.assertEqual(k.load("gifts.json", [])[1], two)
        uses = [e for e in k.read_lines("evidence.jsonl") if "gift_number" in e]
        self.assertEqual([(e["gift_number"], e.get("object"), e.get("pastime")) for e in uses],
                         [(2, "Cup", None), (2, None, "stone-counting")])
        self.assertNotIn(self.B, str(uses))

    def test_a_gift_beside_work_that_fails_or_is_held_back(self):
        self.deliver([self.run_row(1, self.A)])
        original = k.load("gifts.json", [])
        for fail in ("craft", "check"):
            actor = k.Knight(Script({"activity": "craft", "subject": "a cup", "reference": "pebble-1"}, fail=fail), "short")
            actor.act(actor.decide("", 0))
            self.assertNotIn("gift_number", actor.events[-1])
        self.assertEqual(k.load("gifts.json", []), original)

    def test_a_pastime_never_done_before_still_tells_of_the_gift(self):
        self.deliver([self.run_row(1, self.A)])
        actor = k.Knight(Script({"activity": "sorting", "reference": "pebble-1"}), "short")
        actor.memory["pastimes"] = [{"slug": "sorting", "name": "Sorting", "about": "sorting", "place": "fire",
                                     "action": "sit", "kind": "thoughtful", "times": 0, "strength": 1.0}]
        actor.act(actor.decide("", 0))
        self.assertEqual(k.load("gifts.json", [])[0]["last_use"]["pastime"], "sorting")
        self.assertEqual(k.read_lines("evidence.jsonl")[-1]["gift_number"], 1)
        self.assertIn("You had a smooth pebble", actor.events[-1]["reference_note"])

    def test_gift_records_are_only_the_engines(self):
        known, p = k.known, k.possessions
        actor = self.deliver([self.run_row(1, self.A)])
        gift, = k.load("gifts.json", [])
        actor.brain = Script({"activity": "draw", "_reference": ["pebble-1", gift]}, {"activity": "draw", "reference": "pebble-1"})
        self.assertNotIn("_reference", actor.decide("", 0))
        decision = actor.decide("", 0)
        k.save("gifts.json", [dict(gift, who=self.B)])           # changed since he chose it
        actor.act(decision)
        self.assertNotIn("gift_number", actor.events[-1])
        memory = {"gift_serial": 7}                              # an emptied pile never reuses a number
        row, = p.receive([], [{"item": "oak", "time": k.iso(), "who": "not a tag"}], memory)
        self.assertEqual((row["number"], memory["gift_serial"]), (8, 8))
        self.assertNotIn("who", row)

    def test_impressions_left_out_in_words(self):
        said = k.possessions.impression
        for text in (None, True, 7, {"a": "b"}, ["x"], "", " ", "...", "none", "None.", "(omitted)", "**", "N/A", "''"):
            self.assertEqual(said(text), "", text)
        self.assertEqual(said("** Dull,  but mine. "), "Dull, but mine.")
        self.assertEqual(said("滑らか"), "滑らか")
        self.assertEqual(len(said("a" * 500)), 120)
        self.deliver([self.run_row(1, self.A)])
        for line, kept in (("**IMPRESSION:** Dull.", "Dull."), ("IMPRESSION: (omitted)", "Dull."), (" *IMPRESSION*: Grey.", "Grey.")):
            actor = k.Knight(Script({"activity": "draw", "reference": "pebble-1"}), "short")
            decision = actor.decide("", 0)
            with patch.object(actor, "ask", return_value=f"TITLE: Stone\n{line}\n```svg\n<svg><circle r='5'/></svg>\n```"):
                actor.act(decision)
            self.assertEqual(k.load("gifts.json", [])[0]["impression"], kept)

    def test_only_explicit_successful_use_counts(self):
        self.deliver([self.run_row(1, self.A), self.run_row(2, "", item="log")])
        original = k.load("gifts.json", [])
        self.assertEqual(len(original), 1)
        for activity, ref in [("rest", "pebble-1"), ("draw", None), ("draw", "oak-1"),
                              ("draw", "pebble-99"), ("draw", ["pebble-1"])]:
            actor = k.Knight(Script({"activity": activity, "subject": "a smooth pebble",
                                     "reference": ref, "gift_number": 1}), "short")
            actor.act(actor.decide("", 0))
            self.assertNotIn("gift_number", k.read_lines("evidence.jsonl")[-1])
        for fail in ("draw", "check"):
            actor = k.Knight(Script({"activity": "draw", "reference": "pebble-1"}, fail=fail), "short")
            actor.act(actor.decide("", 0))
            self.assertNotIn("gift_number", k.read_lines("evidence.jsonl")[-1])
        self.assertEqual(k.load("gifts.json", []), original)

    def test_reference_does_not_displace_checker_input(self):
        actor = self.deliver([self.run_row(1, self.A)])
        actor.brain = Script({"activity": "draw", "reference": "pebble-1"})
        decision = actor.decide("", 0)
        svg = "<svg><text>" + "x" * 8890 + "MARKER</text></svg>"
        reply = "TITLE: Ink\nIMPRESSION: " + "a" * 120 + "\n```svg\n" + svg + "\n```"
        with patch.object(actor, "ask", return_value=reply):
            actor.act(decision)
        self.assertIn("MARKER", actor.brain.prompts["check"][-1]["content"])
        self.assertNotIn("impression", k.load("gifts.json", [])[0])
        actor.brain = Script({"activity": "draw", "reference": "pebble-1"})
        decision = actor.decide("", 0)
        with patch.object(actor, "ask", return_value=reply.replace("MARKER", "z" * 200)):
            actor.act(decision)
        self.assertNotIn("check", actor.brain.prompts)
        self.assertNotIn("gift_number", actor.events[-1])

    def test_impression_can_change_without_changing_origin(self):
        self.deliver([self.run_row(1, self.A)])
        original, = k.load("gifts.json", [])
        prior = None
        for line, expected in [("Dull.", "Dull."), ("", "Dull."), ("Interesting.", "Interesting.")]:
            actor = k.Knight(Script({"activity": "draw", "reference": "pebble-1"}), "short")
            decision = actor.decide("", 0)
            reply = f"TITLE: Stone\nIMPRESSION: {line}\n```svg\n<svg><circle r='5'/></svg>\n```"
            with patch.object(actor, "ask", return_value=reply) as ask:
                actor.act(decision)
            if prior:
                self.assertIn(prior, ask.call_args.args[1])
            gift, = k.load("gifts.json", [])
            self.assertEqual(gift.pop("impression"), expected)
            gift.pop("last_use")
            self.assertEqual(gift, original)
            prior = expected

    def test_unavailable_objects_and_forgotten_giver(self):
        actor = self.deliver([self.run_row(i, self.A, item=item)
                              for i, item in enumerate(("oak", "pebble", "candle", "feather"), 1)])
        gifts = k.load("gifts.json", [])
        actor.identity["wakeups"] = 0
        actor.known_now = [("A", self.A, {"first": k.iso()})]  # first known after these gifts
        actor.brain = Script({"activity": "draw", "reference": "feather-4"},
                             {"activity": "draw", "reference": "oak-1"},
                             {"activity": "draw", "reference": "oak-1"})
        actor.act(actor.decide("", 0))
        self.assertNotIn("from [A]", actor.brain.prompts["decide"][-1]["content"])
        self.assertNotIn("gift_number", actor.events[-1])
        actor.keeper_letter = True
        actor.act(actor.decide("", 0))
        self.assertNotIn("oak-1", actor.brain.prompts["decide"][-1]["content"])
        self.assertNotIn("gift_number", actor.events[-1])
        actor.keeper_letter = False
        decision = actor.decide("", 0)
        k.save("gifts.json", gifts + [dict(gifts[0], who=self.B)])
        actor.act(decision)
        self.assertNotIn("gift_number", actor.events[-1])
        self.assertNotIn("oak-1", k.possessions.references(k.load("gifts.json", [])))

    def test_interrupted_drawing_and_restart(self):
        self.deliver([self.run_row(1, self.A)])
        Clock.at += dt.timedelta(hours=2)
        request = {"activity": "draw", "reference": "pebble-1"}
        before = snapshot(self.root)
        with patch.object(k.Knight, "reflect", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.wake(request)
        self.assertEqual(snapshot(self.root), before)
        self.wake(request)
        gift, = k.load("gifts.json", [])
        self.assertEqual(gift["who"], self.A)
        self.assertTrue((self.root / "docs" / gift["last_use"]["file"]).is_file())
        self.assertEqual([e["gift_number"] for e in k.read_lines("evidence.jsonl") if "gift_number" in e], [1])
        state = json.loads((self.root / "docs/data/state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["gifts"], ["pebble"])
        self.assertNotIn(self.A, str(state))

    def test_display_move_draw_store_and_decline(self):
        self.deliver([self.run_row(1, self.A), self.run_row(2, self.B)])
        original = k.load("gifts.json", [])
        for destination in ("bookshelf", None, "workbench", "store"):
            actor = k.Knight(Script({"activity": "draw" if destination == "workbench" else "rest",
                                     "reference": "pebble-2", "arrange": ["pebble-2", destination]
                                     if destination else []}), "short")
            actor.known_now = [("B", self.B, {"first": original[1]["time"]})]
            actor.act(actor.decide("", 0))
            one, two = k.load("gifts.json", [])
            self.assertEqual(one, original[0])
            self.assertEqual({key: two[key] for key in original[1]}, original[1])
            self.assertEqual(two.get("display", "store"), destination or "bookshelf")
            event = k.read_lines("evidence.jsonl")[-1]
            self.assertEqual("arrangement" in event, bool(destination))
            if destination:
                self.assertEqual(event["arrangement"]["number"], 2)
                self.assertIn("pebble from [B]", actor.events[-1]["reference_note"])
            if destination in ("workbench", "store"):
                self.assertIn("last_use", two)
            if destination == "workbench":
                self.assertEqual(event["drawing"], two["last_use"]["file"])
            view = k.possessions.view([one, two])
            self.assertEqual(view["gifts"], ["pebble"] * (2 if destination == "store" else 1))
            self.assertNotIn(self.B, str(view) + str(event))
        self.assertEqual([e["arrangement"] for e in k.read_lines("evidence.jsonl") if "arrangement" in e],
                         [{"number": 2, "from": src, "to": dst} for src, dst in
                          [("store", "bookshelf"), ("bookshelf", "workbench"), ("workbench", "store")]])

    def test_reference_and_decoration_can_be_the_same_or_different(self):
        actor = self.deliver([self.run_row(1, self.A), self.run_row(2, self.B)])
        actor.memory["pastimes"] = [{"slug": "sorting", "name": "Sorting", "about": "sorting stones",
                                     "place": "fire", "action": "sit", "kind": "thoughtful", "times": 1}]
        actor.brain = Script({"activity": "craft", "subject": "a lantern", "reference": "pebble-2",
                              "arrange": ["pebble-2", "workbench"]},
                             {"activity": "sorting", "reference": "pebble-2",
                              "arrange": ["pebble-1", "bookshelf"]})
        actor.act(actor.decide("", 0))
        prompt = actor.brain.prompts["decide"][-1]["content"]
        self.assertIn("'craft' or an existing pastime", prompt)
        event = k.read_lines("evidence.jsonl")[-1]
        self.assertEqual((event["gift_number"], event["arrangement"]["number"]), (2, 2))
        self.assertEqual(event["object"], actor.keep["objects"][-1]["name"])
        self.assertIn("that same gift", actor.events[-1]["reference_note"])
        actor.act(actor.decide("", 1))
        one, two = k.load("gifts.json", [])
        self.assertEqual((one["who"], one["display"]), (self.A, "bookshelf"))
        self.assertNotIn("last_use", one)
        self.assertEqual((two["who"], two["display"], two["last_use"]["pastime"]),
                         (self.B, "workbench", "sorting"))
        event = k.read_lines("evidence.jsonl")[-1]
        self.assertEqual((event["gift_number"], event["pastime"], event["arrangement"]["number"]),
                         (2, "sorting", 1))
        self.assertIn("a different gift", actor.events[-1]["reference_note"])
        self.assertNotIn("pebble-", actor.events[-1]["reference_note"])

    def test_full_ledges_and_invalid_requests_leave_layout_untouched(self):
        actor = self.deliver([self.run_row(i, self.A) for i in range(1, 5)])
        actor.identity["wakeups"] = 0
        for key, dest in (("pebble-1", "bookshelf"), ("pebble-2", "workbench")):
            actor.brain = Script({"activity": "rest", "arrange": [key, dest]})
            actor.act(actor.decide("", 0))
        original = k.load("gifts.json", [])
        self.assertEqual(k.possessions.view(original)["display"], {"bookshelf": "pebble", "workbench": "pebble"})
        for move in (["pebble-3", "bookshelf"], ["pebble-1", "workbench"], ["pebble-1", "bookshelf"],
                     ["pebble-3", "store"], ["pebble-2", "door"], ["pebble-1", []], True, {},
                     ["pebble-1", "store", "other"], None):
            actor.brain = Script({"activity": "rest", "arrange": move, "_arrange": ["forged"]})
            actor.act(actor.decide("", 0))
            self.assertNotIn("arrangement", actor.events[-1])
        for letter, activity in [(True, "rest"), (False, "unavailable")]:
            actor.keeper_letter = letter
            actor.brain = Script({"activity": activity, "arrange": ["pebble-1", "store"]})
            actor.act(actor.decide("", 0))
        self.assertEqual(k.load("gifts.json", []), original)

    def test_no_arranging_unoffered_legacy_ambiguous_or_stale_gifts(self):
        actor = self.deliver([self.run_row(i, self.A) for i in range(1, 5)])
        actor.identity["wakeups"] = 0
        gifts = k.load("gifts.json", [])
        actor.brain = Script({"activity": "rest", "arrange": ["pebble-4", "workbench"]},
                             {"activity": "rest", "arrange": ["pebble-1", "workbench"]})
        self.assertNotIn("_arrange", actor.decide("", 0))
        decision = actor.decide("", 0)
        self.assertIn("_arrange", decision)
        for replacement in ([dict(gifts[0], who=self.B)], [gifts[0], gifts[0]],
                            [{"item": "pebble", "time": k.iso()}], [dict(gifts[0], display="bookshelf")]):
            k.save("gifts.json", replacement)
            actor.act(decision.copy())
            self.assertEqual(k.load("gifts.json", []), replacement)

    def test_arrangement_survives_repair_and_interruption(self):
        self.deliver([self.run_row(1, self.A, item="book:sea")])
        Clock.at += dt.timedelta(hours=2)
        request = {"activity": "repair", "subject": "doorway", "arrange": ["book:sea-1", "bookshelf"]}
        before = snapshot(self.root)
        with patch.object(k.Knight, "reflect", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.wake(request)
        self.assertEqual(snapshot(self.root), before)
        brain = self.wake(request)
        self.assertIn("on the bookshelf", brain.reflections[-1])
        self.assertEqual(len([e for e in k.read_lines("evidence.jsonl") if "arrangement" in e]), 1)
        for _ in range(2):
            Clock.at += dt.timedelta(hours=2)
            self.wake({"activity": "repair", "subject": "doorway"})
        state = json.loads((self.root / "docs/data/state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["keep"]["repairs"]["doorway"]["done"], 3)
        self.assertEqual(state["display"], {"bookshelf": "book:sea"})
        self.assertEqual(state["gift_count"], 1)
        self.assertEqual(state["gifts"], [])
        self.assertNotIn(self.A, str(state))

    def test_conflicting_locations_do_not_block_the_shelf(self):
        p = k.possessions
        gifts = [{"item": "oak", "time": k.iso(), "number": i, "display": "bookshelf"} for i in (1, 2)]
        self.assertEqual(p.view(gifts)["display"], {})
        self.assertTrue(p.arrange(gifts, "oak-1", gifts[0], "bookshelf"))
        self.assertEqual(p.view(gifts)["display"], {"bookshelf": "oak"})
        self.assertNotIn("display", gifts[1])
        self.assertTrue(p.arrange(gifts, "oak-2", gifts[1], "workbench"))
        self.assertEqual(p.view(gifts)["gifts"], [])

    def test_eligible_gift_rotation_ignores_busy_wakes(self):
        gifts = [{"item": "oak", "time": k.iso(), "number": i} for i in range(1, 41)]
        k.save("gifts.json", gifts)
        seen = set()
        for wake in range(56):
            actor = k.Knight(Script("rest"), "short")
            actor.identity["wakeups"] = wake
            actor.keeper_letter = wake % 4 != 0
            actor.decide("", 0)
            keys = re.findall(r"oak-\d+", actor.brain.prompts["decide"][-1]["content"])
            self.assertEqual(len(keys), 0 if actor.keeper_letter else 3)
            seen.update(keys)
            k.save("memory.json", actor.memory)
        self.assertEqual(seen, set(k.possessions.references(gifts)))

    def test_a_damaged_claim_does_not_revive_when_its_rival_ages_out(self):
        gifts = [{"item": "pebble", "time": str(n), "number": n + 1} for n in range(40)]
        gifts[0]["display"] = gifts[20]["display"] = "bookshelf"      # two claims: neither is on view
        kept = k.possessions.receive(gifts, [{"item": "oak", "time": "new"}], {})
        self.assertNotIn(1, [g["number"] for g in kept])               # the first aged out ...
        self.assertEqual(k.possessions.displayed(kept), {})            # ... and the other didn't appear by itself

    def test_displayed_gifts_outlast_a_full_pile(self):
        p = k.possessions
        memory = {}
        gifts = p.receive([], [{"item": "oak", "time": k.iso(), "who": self.A},
                               {"item": "feather", "time": k.iso()}], memory)
        for g, place in zip(gifts, ("bookshelf", "workbench")):
            g["display"] = place
        for day in range(180):
            gifts = p.receive(gifts, [{"item": "candle", "time": k.iso()}] * 12, memory)
            offered, _, _ = p.options(gifts, day, [])
            self.assertTrue({"oak-1", "feather-2"} <= offered.keys())
            self.assertLessEqual(len(offered), 5)
            self.assertEqual(len(p.references(gifts)), min(40, 2 + (day + 1) * 12))
        self.assertEqual(len(gifts), 40)
        self.assertEqual(p.view(gifts)["gift_count"], 40)
        self.assertEqual(p.view(gifts)["display"], {"bookshelf": "oak", "workbench": "feather"})
        self.assertNotIn("who", gifts[1])
        self.assertTrue(p.arrange(gifts, "oak-1", gifts[0], "store"))
        gifts = p.receive(gifts, [{"item": "pebble", "time": k.iso()}], memory)
        self.assertEqual(p.references(gifts)["oak-1"]["who"], self.A)
        self.assertIn("oak", p.view(gifts)["gifts"])

    def test_six_months_of_returns(self):
        for day in range(180):
            row = self.run_row(day + 1, self.A)
            visit = self.deliver([row, row])
            k.known.settle(self.world, visit.known_now, [], Clock.at)
            Clock.at += dt.timedelta(days=1)
        rec = k.known.load(self.world)["people"][self.A]
        self.assertEqual(rec["visits"], 180)
        self.assertEqual(len(rec["days"]), k.known.DAYS_KEPT)
        self.assertEqual(len(k.load("gifts.json", [])), 40)
        self.assertEqual([g["number"] for g in k.load("gifts.json", [])], list(range(141, 181)))
        self.assertIn("at least 30 different days", visit.visit_news)
        self.assertIn("at least 30 different days", k.visits.fireside.known_line(rec))


class WakeTest(OfflineWorld):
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

    # A full courtyard closes new building only with the northern sites closed
    # (their opening, keeper 12-17, is covered in session4_test.test_north_sites).
    @patch.object(k.life, "NORTH_OPEN", False)
    def test_choices(self):
        # Same needs and context for every request. At 11 standard time felling is open, fishing closed.
        baseline = {"draw", "write", "study", "build", "craft", "rest", "sleep", "wander",
                    "raise", "fell", "invent", "stone-counting"}
        source = self.root
        for full, spent, timber in ((False, False, 3), (False, False, 0), (True, False, 0), (True, True, 0)):
            for request in ("craft", "study", "rest", "stone-counting", "obsolete", "invent", "raise"):
                with self.subTest(full=full, spent=spent, timber=timber, request=request), tempfile.TemporaryDirectory() as tmp, \
                        patch.multiple(k, ROOT=Path(tmp), WORLD=Path(tmp) / "world", DOCS=Path(tmp) / "docs"):
                    shutil.copytree(source, tmp, dirs_exist_ok=True)
                    random.seed(17)
                    brain = Script(request)
                    knight = k.Knight(brain, "short")
                    knight.needs.update(dict.fromkeys(k.life.NEEDS, 50))
                    knight.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
                    knight.keep["objects"], knight.keep["buildings"] = [], []
                    knight.keep["wood"]["timber"] = timber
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
                    self.assertEqual(evidence["requested"], None if request == "obsolete" else request)
                    self.assertEqual(evidence["accepted"], accepted)
                    self.assertEqual(bool(evidence.get("fallback")), request not in expected or request == "invent")
                    self.assertTrue(evidence["ok"])
                    if done == "raise":
                        self.assertEqual(k.life.under_way(knight.keep)["done"], 1)
                    self.assertEqual(evidence["after"]["rest"] - evidence["before"]["rest"],
                                     {"rest": 12, "craft": -6 if full else -8, "stone-counting": -3,
                                      "study": -5, "wander": -3, "raise": -12}[done])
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
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["label"], "craft attempt")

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


class DecisionTest(OfflineWorld):
    def test_study(self):
        self.wake("study")
        self.assertTrue(k.read_lines("evidence.jsonl")[-1]["ok"])
        Clock.at += dt.timedelta(hours=2)
        self.study.return_value = None
        self.wake("study")
        self.assertFalse(k.read_lines("evidence.jsonl")[-1]["ok"])
        self.assertEqual(k.read_lines("diary.jsonl")[-1]["label"], "study attempt")

    def test_rest_and_substitutions(self):
        for request, done, reason in (("rest", "rest", None), ("obsolete private text", "rest", "invalid"),
                                      ("raise", "rest", "unavailable"), ("invent", "wander", "invention")):
            with self.subTest(request=request):
                brain = self.wake({"activity": request, "subject": "wall", "fallback": "forged",
                                   "requested": "forged", "waking_thought": "I finished the wall."})
                e = k.read_lines("evidence.jsonl")[-1]
                self.assertEqual((e["activity"], e.get("fallback")), (done, reason))
                self.assertTrue(e["ok"])
                self.assertEqual(e["requested"], None if reason == "invalid" else request)
                if reason:
                    self.assertNotIn("obsolete private", json.dumps(e))
                    self.assertIn("by default", brain.reflections[0])
                    self.assertNotIn("I finished the wall", brain.reflections[0])
                    self.assertEqual(e["subject"], "")
                    self.assertIn("by default", k.read_lines("diary.jsonl")[-1]["label"])
            Clock.at += dt.timedelta(hours=2)

    def test_repeated_defaults(self):
        for _ in range(4):
            self.wake("obsolete")
            Clock.at += dt.timedelta(hours=2)
        knight = k.Knight(Script(), "short")
        self.assertNotIn("most of your recent", knight.context(None, None))
        self.assertIn("by default", knight.context(None, None))
        knight.condense()
        self.assertIn("by default", knight.brain.prompts["condense"][1]["content"])

    def test_pastime_subject(self):
        memory = k.load("memory.json", {})
        memory["pastimes"] = [{"slug": "stone-counting", "name": "Counting stones", "kind": "thoughtful",
                               "about": "Test", "times": 2, "place": "fire", "action": "sit", "strength": 2}]
        k.save("memory.json", memory)
        brain = self.wake({"activity": "stone-counting", "subject": "courtyard wall stones",
                           "intention": "check the stair later"})
        self.assertEqual(k.read_lines("evidence.jsonl")[-1]["subject"], "courtyard wall stones")
        self.assertIn("courtyard wall stones", brain.reflections[0])
        self.assertNotIn("Counting stones: check the stair", brain.reflections[0])
        self.assertEqual(k.Knight(Script(), "short").memory["pastimes"][0]["times"], 3)

    def test_keep(self):
        brain = Script("rest")
        knight = k.Knight(brain, "short")
        self.assertIn("fallen stair", knight.context(None, None))
        knight.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
        knight.memory["summary"] = "I remember when my roof was open."
        knight.keep["objects"] = [{"name": "Holder", "about": a, "placement": "table"}
                                  for a in ("three feet", "four feet")]
        knight.decide(knight.context(None, None), 0)
        self.assertNotIn("The keep is half fallen", brain.prompts["decide"][0]["content"])
        facts = brain.prompts["decide"][1]["content"]
        self.assertIn("tower stair: mended", facts)
        self.assertNotIn("fallen stair", facts)
        self.assertIn("three feet", facts)
        self.assertIn("four feet", facts)
        self.assertIn("when my roof was open", facts)
        b = k.life.start_building(knight.keep, "forge")
        while not b["finished"]:
            k.life.raise_work(knight.keep)
        knight.answer_letters("What have you built?")
        self.assertIn(b["name"], brain.prompts["letter"][1]["content"])
        knight.glance()
        self.assertNotIn("ruined keep", brain.prompts["glance"][0]["content"])
        self.assertIn(b["name"], brain.prompts["glance"][1]["content"])

    def test_blocked_offers(self):
        for storm in (False, True):
            with self.subTest(storm=storm):
                brain = Script("raise")
                knight = k.Knight(brain, "short")
                knight.keep["repairs"]["doorway"] = 3
                knight.needs["rest"] = 50 if storm else 5
                if storm:
                    knight.sky = {"periods": [{"start": k.iso(), "end": k.iso(Clock.at + dt.timedelta(hours=1)),
                                               "kind": "storm", "intensity": .9}]}
                decision = knight.decide(knight.context(None, None), 0)
                self.assertFalse({"fell", "raise"} & set(brain.options[0]))
                self.assertEqual(decision["activity"], "rest")
                prompt = brain.prompts["decide"][1]["content"]
                self.assertNotIn("You could start one", prompt)
                self.assertNotIn("take the axe", prompt)

    def test_keeper_history(self):
        for kind in ("keeper", "visitor"):
            k.append_line("letters.jsonl", {"kind": kind, "letter": f"{kind} story", "time": k.iso()})
        context = k.Knight(Script(), "short").context(None, "A new letter")
        self.assertIn("keeper story", context)
        self.assertNotIn("visitor story", context)

    def appearances(self, *items):
        os.environ["KNIGHT_CREATURES"] = "on"
        k.save("creatures.json", {"planned": ["2026-01-05", "2026-01-06"], "appearances": [
            {"kind": kind, "id": kind, "day": "2026-01-05", "start": k.iso(Clock.at.replace(hour=start)),
             "end": k.iso(Clock.at.replace(hour=end)), **fields} for kind, start, end, fields in items]})

    def test_perception(self):
        self.appearances(("thorn", 7, 8, {}), ("axolotl", 13, 14, {}), ("golem", 15, 16, {"queued": True}),
                         ("bloom", 7, 8, {"witnessed": True}))
        knight = k.Knight(Script(), "short")
        night, day, queued, old = k.creatures.load(self.world)["appearances"]
        self.assertIs(night["witnessed"], False)
        self.assertTrue(day["witnessed"])
        self.assertTrue(old["witnessed"])
        self.assertNotIn("witnessed", queued)
        self.assertTrue(queued["grace_used"])
        self.assertEqual(set(k.creatures.load_bestiary(self.world)["kinds"]), {"axolotl"})
        self.assertEqual(len(knight.memory["beings_since"]), 2)
        self.assertIn("glimpsed", knight.context(None, None))
        k.save("memory.json", knight.memory)
        Clock.at += dt.timedelta(minutes=21)
        for _ in range(2):
            knight = k.Knight(Script(), "short")
            k.save("memory.json", knight.memory)
            self.assertEqual(len(knight.memory["beings_since"]), 3)
            self.assertEqual(k.creatures.load_bestiary(self.world)["kinds"]["golem"]["count"], 1)

    def test_diary_told_who_came(self):
        self.appearances(("axolotl", 13, 14, {}))        # glimpsed before this wake
        brain = self.wake("write")
        diary, choice = brain.reflections[-1], brain.prompts["decide"][1]["content"]
        news = "Since your last diary entry, beings came to the keep:"
        self.assertEqual((diary.count(news), choice.count(news)), (1, 1))      # told once in each
        did, came, may, write = (diary.index(x) for x in (
            "What you did just now:", news, "Your diary can mention this or not, as you like.", "write in your diary"))
        self.assertTrue(did < came < may < write)
        self.assertIn("glimpsed", diary[came:may])
        self.assertNotIn("can mention this or not", choice)                     # (only where he writes)
        self.assertEqual(k.load("memory.json", {})["beings_since"], [])
        Clock.at += dt.timedelta(hours=2)
        self.assertNotIn(news, self.wake("write").reflections[-1])              # nothing came: nothing said

    def test_diary_told_how_it_ended(self):
        ends = iter(["It bows. " * 60 + "First.", "It turns. " * 60 + "Second.", "It leaves a bright pebble."])
        scene = k.encounters.scene
        self.appearances(("axolotl", 16, 17, {}))
        real = k.encounters.resolve

        def told_at_length(*a, **kw):
            out = real(*a, **kw)
            out["text"] = next(ends)
            out["ends"] = "pebble" in out["text"]
            return out

        with patch.object(k.encounters, "resolve", told_at_length), patch.object(k.minds, "can_think", return_value=False), \
                patch.object(k.encounters, "scene", lambda *a, **kw: scene(*a, **kw) + " Mist." * 200):
            self.wake()
        text = k.load("memory.json", {})["beings_since"][0]["text"]
        self.assertLessEqual(len(text), k.NEWS_CHARS)
        for part in ("First.", "Second.", "It leaves a bright pebble."):
            self.assertIn(part, text)
        self.assertTrue(text.endswith("It leaves a bright pebble."))

    def test_diary_after_a_night_visit(self):
        knight = k.Knight(Script(), "short")
        knight.memory["beings_since"] = [{"time": k.iso(), "kind": "thorn",
                                          "text": "You slept through it. On waking you found a torn hedge."}]
        knight.events = [{"activity": "rest", "summary": "rested by the fire", "ok": True}]
        knight.reflect({"activity": "rest", "waking_thought": "", "mood": "content"}, None)
        text = knight.brain.reflections[-1]
        self.assertIn("a torn hedge", text)
        self.assertNotIn(k.creatures.KINDS["thorn"]["name"], text[text.index("What you did just now:"):])   # never told what it was

    def test_late_planning(self):
        os.environ["KNIGHT_CREATURES"] = "on"
        k.save("creatures.json", {"planned": ["2026-01-06"]})
        visit = {"id": "late", "kind": "thorn", "day": "2026-01-05",
                 "start": k.iso(Clock.at.replace(hour=7)), "end": k.iso(Clock.at.replace(hour=8))}
        with patch.object(k.creatures, "plan_day", return_value=visit), \
                patch.object(k.creatures, "second_spawn", return_value=None), \
                patch.object(k.creatures, "road_day", return_value=None), \
                patch.object(k.neighbours, "plan_day", return_value=None):
            self.assertEqual(len(k.Knight(Script(), "short").memory["beings_since"]), 1)
        self.assertFalse(k.creatures.load(self.world)["appearances"][0]["witnessed"])
        self.assertEqual(k.creatures.load_bestiary(self.world)["points"], 0)

    def test_daytime_sleep(self):
        self.appearances(("thorn", 14, 15, {}))
        k.save("plan.json", {"start": k.iso(Clock.at.replace(hour=14)),
                            "steps": [{"place": "bedroll", "action": "sleep", "minutes": 90}]})
        knight = k.Knight(Script(), "short")
        self.assertEqual(k.creatures.load_bestiary(self.world)["points"], 0)
        self.assertNotIn("glimpsed", knight.context(None, None))

    def test_encounter_default(self):
        self.appearances(("axolotl", 16, 17, {}))
        chat = Script.chat

        def invalid(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: encounter\n"):
                return '{"choice":"obsolete", "how":"I built a boat."}'
            return chat(brain, messages, **kw)

        with patch.object(Script, "chat", invalid):
            self.wake()
        step = k.read_lines("encounters.jsonl")[-1]["steps"][0]
        self.assertEqual(step["choice"], "watch")
        self.assertEqual(step["how"], "")
        text = k.load("memory.json", {})["beings_since"][0]["text"]
        self.assertNotIn("You chose", text)
        self.assertIn("by default", text)

    def test_nap_interruption(self):
        self.appearances(("axolotl", 16, 17, {}))
        k.save("plan.json", {"start": k.iso(), "steps": [
            {"action": "sleep", "place": "bedroll", "minutes": 90}]})
        self.assertEqual(k.check_in_mode("short"), "encounter")
        self.wake()
        self.assertFalse(k.read_lines("encounters.jsonl")[-1]["woke"])  # weekly night cap
        self.assertIn("nap", k.load("memory.json", {})["beings_since"][0]["text"])

    def test_future_partner(self):
        self.appearances(("axolotl", 16, 18, {"with": "golem", "with_kind": "golem", "stance": "team up"}),
                         ("golem", 17, 19, {"with": "axolotl", "with_kind": "axolotl", "second": True}))
        brain = self.wake()
        self.assertNotIn("with", k.read_lines("encounters.jsonl")[-1])
        self.assertNotIn("not alone", brain.prompts["encounter_after"][1]["content"])
        self.assertNotIn("not alone", k.load("memory.json", {})["beings_since"][0]["text"])
        Clock.at += dt.timedelta(hours=1)
        self.wake()
        self.assertEqual(k.read_lines("encounters.jsonl")[-1]["with"], "axolotl")

    def test_names_one_of_two(self):
        self.appearances(("axolotl", 16, 18, {"with": "golem", "with_kind": "golem", "stance": "team up"}),
                         ("golem", 16, 18, {"with": "axolotl", "with_kind": "axolotl", "second": True}))
        seen = {}
        for _ in range(2):
            brain = self.wake()
            seen[k.read_lines("encounters.jsonl")[-1]["kind"]] = brain.prompts["encounter_after"][1]["content"]
        self.assertEqual(set(seen), {"axolotl", "golem"})
        for kind, other in (("axolotl", "golem"), ("golem", "axolotl")):
            line = next(x for x in seen[kind].splitlines() if "This record is about one" in x)
            self.assertIn(k.encounters.character(kind)["looks"], line)
            self.assertNotIn(k.encounters.character(other)["looks"], line)

    def test_names_the_only_one(self):
        self.appearances(("axolotl", 16, 18, {}))
        self.assertNotIn("This record is about", self.wake().prompts["encounter_after"][1]["content"])

    def test_repair_after_damage(self):
        knight = k.Knight(Script("repair"), "short")
        knight.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
        k.life.harm(knight.keep, "window", "has a crack")
        decision = knight.decide(knight.context(None, None), 0)
        self.assertIn("repair", knight.brain.options[0])
        knight.act(decision)
        self.assertTrue(k.life.intact(knight.keep, "window"))
        self.assertNotIn("glass long gone", knight.events[-1]["summary"])

    def test_study_without_notes(self):
        knight = k.Knight(Script(), "short")
        with patch.object(knight, "ask", return_value={"notes": [], "sparks": 3}):
            result = knight.do_study({"subject": "a book"})
        self.assertFalse(result["ok"])

    def test_evening_and_new_pastime(self):
        Clock.at = Clock.at.replace(hour=2, minute=30) + dt.timedelta(days=1)
        self.wake("craft", {"activity": "invent", "new_pastime": {"name": "Polishing shells"}},
                  "obsolete", "study")
        rows = [e for e in k.read_lines("evidence.jsonl") if e["kind"] == "did"][-4:]
        self.assertEqual([e["activity"] for e in rows], ["craft", "polishing-shells", "rest", "study"])
        self.assertEqual([e["accepted"] for e in rows], ["craft", "invent", "rest", "study"])
        self.assertEqual([e.get("fallback") for e in rows], [None, None, "invalid", None])
        self.assertEqual(len(k.life.load_keep(self.world)["objects"]), 1)
        self.assertIn("rest by default", k.read_lines("diary.jsonl")[-1]["label"])

    def test_attempt_recall(self):
        self.study.return_value = None
        for _ in range(4):
            self.wake("study")
            Clock.at += dt.timedelta(hours=2)
        self.study.return_value = ("Book", "Test")
        prompt = self.wake("study").reflections[0]
        self.assertIn("study attempt", prompt)
        self.assertNotIn("You did this before too (study", prompt)
        self.assertNotIn("most of your recent", prompt)

    def test_glimpse_is_not_an_introduction(self):
        person = k.people.pedlar("tinker")
        self.appearances(("pedlar", 13, 14, {"person": person}), ("axolotl", 13, 14, {}))
        k.Knight(Script(), "short")
        book = k.creatures.load_bestiary(self.world)
        entry = book.get("people", {}).get(person["id"], {})
        self.assertNotIn("met them before (", k.encounters.knowledge(entry, True))
        scene = k.encounters.person_scene({"kind": "pedlar", "person": person}, entry, "here", [])
        self.assertIn("give their name", scene)
        self.assertNotIn("met this", k.encounters.knowledge(book["kinds"]["axolotl"]))

    def test_future_partner_cannot_wake_him(self):
        Clock.at = Clock.at.replace(hour=5)
        self.appearances(("axolotl", 5, 7, {"with": "ashwolves", "with_kind": "ashwolves"}),
                         ("ashwolves", 6, 8, {"with": "axolotl", "with_kind": "axolotl", "second": True}))
        self.assertFalse(k.encounters.is_loud("axolotl"))
        self.assertTrue(k.encounters.is_loud("ashwolves"))
        self.assertIsNone(k.encounters.due(self.world, asleep=True, queue=False))
        Clock.at += dt.timedelta(hours=1)
        self.assertIsNotNone(k.encounters.due(self.world, asleep=True, queue=False))

    # A full courtyard closes new building only with the northern sites closed
    # (their opening, keeper 12-17, is covered in session4_test.test_north_sites).
    @patch.object(k.life, "NORTH_OPEN", False)
    def test_routine_and_reversals(self):
        # 180 synthetic days. Hold the opportunity set constant, including time of day
        # and rest. Exercise real decisions, effects, reflection and periodic reloading.
        requests = ["stone-counting"] * 1000 + ["rest", "study", "craft", "stone-counting"] * 110
        brain = Script(*requests)
        knight = k.Knight(brain, "short")
        knight.memory["pastimes"] = [{"slug": "stone-counting", "name": "Counting stones", "strength": 1,
                                      "times": 1, "about": "Counting stones", "place": "fire",
                                      "action": "sit", "kind": "thoughtful"}]
        knight.keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
        for key in k.life.STRUCTURES:
            b = k.life.start_building(knight.keep, key)
            while not b["finished"]:
                k.life.raise_work(knight.keep)
        expected = {"draw", "write", "study", "build", "craft", "rest", "sleep", "wander",
                    "fell", "invent", "stone-counting"}
        start = Clock.at
        with patch.object(k.Knight, "save_body"), patch.object(k, "preview"):
            for i, request in enumerate(requests):
                Clock.at = start + dt.timedelta(days=i // 8, minutes=(i % 8) * 30)
                knight.events = []
                knight.needs.update(dict.fromkeys(k.life.NEEDS, 50))
                decision = knight.decide(knight.context(None, None), 0)
                self.assertEqual(set(brain.options[-1]), expected)
                knight.act(decision)
                self.assertEqual(knight.events[-1]["activity"], request)
                knight.reflect(decision, None)
                if knight.memory["entries_since_condense"] >= 8:
                    knight.condense()
                if i + 1 in (240, 720, 1000, 1440):
                    k.save("memory.json", knight.memory)
                    k.life.save_keep(self.world, knight.keep)
                    knight = k.Knight(brain, "short")
        rows = [e for e in k.read_lines("evidence.jsonl") if e["kind"] == "did"][-len(requests):]
        self.assertEqual([e["activity"] for e in rows], requests)
        self.assertEqual([e["activity"] for e in knight.diary[-len(requests):]], requests)
        self.assertTrue(all(e["ok"] and not e.get("fallback") for e in rows))
        self.assertEqual(len(knight.keep["objects"]), 110)
        self.assertEqual(knight.memory["pastimes"][0]["times"], 1111)


if __name__ == "__main__":
    unittest.main()
