"""Offline Session 4 drills. All world, visitor, Git and model I/O is isolated."""
import contextlib
import inspect
import io
import datetime as dt
import json
import random
import re
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import continuity
import courtyard
import field_guide
import field_journal as journal
from reliability_test import Clock, OfflineWorld, Script, k, snapshot


def plan(op, **kw):
    return dict(activity="rest", works=dict(op=op, **kw))


DESIGN = dict(place="forge", purpose="reading", fitting="bench")


LIFE = " I keep the fire, mend what the wind takes and count the stones by the gate." * 3     # (long enough for a life story)

class Projects(OfflineWorld):
    def setUp(self):
        super().setUp()
        keep = k.life.load_keep(self.world)
        keep["repairs"] = {key: r["needed"] for key, r in k.life.REPAIRS.items()}
        k.life.save_keep(self.world, keep)

    def full(self):
        keep = k.life.load_keep(self.world)
        for key in k.life.STRUCTURES:
            b = k.life.start_building(keep, key)
            while not b["finished"]:
                k.life.raise_work(keep)
        k.life.save_keep(self.world, keep)
        return keep

    def step(self, decision):
        # Hold the opportunity constant, varying the day to force a fresh wake.
        k.life.save_needs(self.world, dict.fromkeys(k.life.NEEDS, 90))
        brain = self.wake(decision)
        Clock.at += dt.timedelta(days=1)
        return brain

    def test_full_comparison(self):
        full = self.full()
        original = snapshot(self.root)
        # With the northern sites closed (the Session 4 starting point), and open (keeper, 12-17).
        for op, north in [(op, False) for op in ("renovate", "extend", "decline", "outer")] + [
                (op, True) for op in ("renovate", "extend", "decline")]:
            with self.subTest(op=op, north=north), tempfile.TemporaryDirectory() as tmp, patch.multiple(
                    k, ROOT=Path(tmp), WORLD=Path(tmp)/"world", DOCS=Path(tmp)/"docs"), patch.object(
                    k.life, "NORTH_OPEN", north):
                for path, content in original.items():
                    (Path(tmp)/path).parent.mkdir(parents=True, exist_ok=True)
                    (Path(tmp)/path).write_bytes(content)
                random.seed(17)
                brain = Script({"activity": "stone-counting"} if op == "decline" else
                               {"activity": "raise", "plot": 4, "subject": "own"} if op == "outer" else
                               plan(op, **DESIGN))
                n = k.Knight(brain, "short")
                n.memory["pastimes"] = [dict(slug="stone-counting", name="Stones", kind="thoughtful",
                                             place="fire", action="sit", strength=1, times=1, about="stones")]
                before = deepcopy(n.keep)
                d = n.decide(n.context(None, None), 0)
                (self.assertIn if north else self.assertNotIn)("raise", brain.options[-1])
                self.assertIn("stone-counting", brain.options[-1])
                n.act(d)
                if op in courtyard.PART:
                    self.assertEqual(n.keep.pop("alteration")["done"], 0)
                    self.assertIn("no building work", n.events[-1]["summary"])
                elif op == "decline":
                    self.assertEqual(n.events[-1]["activity"], "stone-counting")
                else:
                    self.assertEqual(n.events[-1]["fallback"], "unavailable")
                self.assertEqual(n.keep, before)
                self.assertEqual(n.keep["buildings"], full["buildings"])

    def test_alteration_and_recovery(self):
        full = self.full()
        for op in ("renovate", "extend"):
            self.step(plan(op, **DESIGN))
            self.assertIn("no building work", k.read_lines("diary.jsonl")[-1]["construction"][0])
            self.step("raise")
            self.step(plan("pause"))
            self.assertNotIn("raise", self.step("rest").options[0])
            self.step(plan("revise", fitting="shelves", purpose="study"))
            paused = k.life.load_keep(self.world)["alteration"]
            self.assertTrue(paused["paused"])
            self.assertEqual(paused["done"], 1)
            self.step(plan("resume"))
            for _ in range(paused["needed"] - 2):
                self.step("raise")
            k.life.save_needs(self.world, dict.fromkeys(k.life.NEEDS, 90))
            before = snapshot(self.root)
            with patch.object(k.Knight, "reflect", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                self.wake("raise")
            self.assertEqual(snapshot(self.root), before)
            self.wake("raise")
            saved = snapshot(self.root)
            self.wake()
            self.assertEqual(snapshot(self.root), saved)
            Clock.at += dt.timedelta(days=1)
            keep = k.life.load_keep(self.world)
            self.assertNotIn("alteration", keep)
            full["buildings"][1][courtyard.PART[op]] = dict(purpose="study", fitting="shelves")
            self.assertEqual(keep["buildings"], full["buildings"])
            self.assertIn("finished", k.read_lines("diary.jsonl")[-1]["construction"][0])
            self.assertIn("study with shelves", k.life.describe_keep(keep))
        rows = k.read_lines("construction.jsonl")
        self.assertEqual(sum(r["change"] == "finished" for r in rows), 2)
        work = [e for e in k.read_lines("evidence.jsonl") if e.get("activity") == "raise"]
        self.assertEqual(len(work), 6)
        self.assertTrue(all(e["before"]["rest"] - e["after"]["rest"] == 9 for e in work))

    def test_legacy_build_and_released_plot(self):
        self.step(dict(activity="raise", subject="forge", plot=2))
        self.step(plan("pause"))
        self.assertNotIn("raise", self.step("rest").options[0])
        self.step(plan("resume"))
        self.step("raise")
        self.step(plan("abandon"))
        self.assertFalse(k.life.load_keep(self.world)["buildings"])
        last = k.read_lines("construction.jsonl")[-1]
        self.assertEqual((last["plan"]["done"], last["plan"]["plot"]), (2, 2))
        self.step(dict(activity="raise", subject="woodshed", plot=2))
        self.assertEqual(k.life.under_way(k.life.load_keep(self.world))["plot"], 2)

    def test_own_design_and_freeze(self):
        design = dict(name="Map room", about="A place to draw coastlines", kind="creative",
                      look=dict(roof="gable", walls="stone", size="medium", accent="ochre", feature="bench"))
        chat = Script.chat
        def respond(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: design"):
                return json.dumps(design)
            return chat(brain, messages, **kw)
        with patch.object(Script, "chat", respond):
            self.step(dict(activity="raise", subject="Map room", plot=3))
        self.step(plan("pause"))
        keep = k.life.load_keep(self.world)
        rows = k.read_lines("construction.jsonl")
        with patch.object(courtyard, "PLANNING", False):
            self.assertNotIn("raise", self.step(plan("resume")).options[0])
            self.assertEqual(k.life.load_keep(self.world)["buildings"], keep["buildings"])
            self.assertEqual(k.read_lines("construction.jsonl"), rows)
        self.step(plan("revise", purpose="drawing", fitting="worktable"))
        self.step(plan("resume"))
        for _ in range(3):
            self.step({"activity": "raise", "subject": "Map room"})
        b = k.life.finished_buildings(k.life.load_keep(self.world))[0]
        self.assertEqual({key: b[key] for key in design}, design)
        self.assertEqual(b["interior"]["purpose"], "drawing")
        self.assertEqual((b["plot"], b["done"]), (3, 4))

    def test_north_sites(self):
        """Keeper, 12-17: the surveyed northern sites open to his own designs (review findings 3 and 4)."""
        self.full()
        design = dict(name="Rain shelter", about="Somewhere to hear the rain", kind="restful",
                      look=dict(roof="lean-to", walls="timber", size="small", accent="sea blue", feature="bench"))
        chat, asked = Script.chat, []
        def respond(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: design"):
                asked.append(messages[-1]["content"])
                return json.dumps(design)
            return chat(brain, messages, **kw)
        with patch.object(Script, "chat", respond):
            brain = self.step(dict(activity="raise", subject="Rain shelter", plot="5"))
        offered = brain.prompts["decide"][1]["content"]
        self.assertIn("Free building plots: 4 (north path, just outside the walls)", offered)
        self.assertNotIn("- [forge]", offered)                     # every catalogue building is built
        self.assertIn("on the north path, just outside the walls", asked[0])
        b = k.life.under_way(k.life.load_keep(self.world))
        self.assertEqual((b["plot"], b["key"], b["done"]), (5, "own", 1))
        self.assertIn("north path", k.read_lines("diary.jsonl")[-1]["construction"][0])
        with patch.object(k.life, "NORTH_OPEN", False):            # closing the sites never strands a build
            self.assertIn("raise", self.step("raise").options[0])
            self.assertEqual(k.life.free_plots(k.life.load_keep(self.world)), [])
        for _ in range(2):
            self.step({"activity": "raise", "subject": "Rain shelter"})
        keep = k.life.load_keep(self.world)
        self.assertEqual(k.life.finished_buildings(keep)[-1]["plot"], 5)
        self.assertIn("Rain shelter [rain-shelter] (on the north path, just outside the walls", k.life.describe_keep(keep))
        self.assertEqual(k.life.free_plots(keep), [4, 6])
        self.assertEqual(k.life.free_plots(keep, own=False), [])
        self.assertIn("rain-shelter", courtyard.targets(keep))     # it can be refitted like the others
        # a refused plan is reported, and leaves no plan or construction record
        rows = k.read_lines("construction.jsonl")
        told = self.step(plan("renovate", place="forge", purpose="music", fitting="bench")).reflections[-1]
        self.assertIn("plan was not recorded (purpose must be one of", told)
        self.assertEqual(k.read_lines("construction.jsonl"), rows)
        self.assertNotIn("alteration", k.life.load_keep(self.world))
        self.step(plan("Renovate", place="forge", purpose="Reading", fitting="BENCH"))
        self.assertEqual(k.life.load_keep(self.world)["alteration"]["purpose"], "reading")

    def test_controls_preserve_history(self):
        goal = dict(date="2026-01-01", state="open", text="Where do the gulls go?")
        yearly = dict(since="2025-01-05", text="The sea")
        state = dict(personal_goal=goal, tradition=yearly)
        original = deepcopy(state)
        day = dt.date(2026, 1, 5)
        with patch.multiple(continuity, GOALS=False, BOOKMARKS=False, CALENDAR=False):
            self.assertFalse(continuity.prompt(state, day))
            self.assertFalse(continuity.reminders(state, day))
            for op in ("abandon", "lapse"):
                entry = {}
                continuity.update(state, entry, dict(bookmark=True, personal=dict(op=op)), day)
                self.assertFalse(entry)
        self.assertEqual(state, original)
        self.assertIn("Anniversary", continuity.reminders(state, day))
        with patch.object(journal, "THEORIES", False):
            page = journal.page_for(dict(note="Two fins", theory="wind"), None, None)
            self.assertEqual(page, {"observation": "Two fins"})

    def test_invalid_sites_and_damage(self):
        n = k.Knight(Script(dict(activity="raise", subject="forge", plot=4)), "short")
        before = deepcopy(n.needs)
        n.act(n.decide(n.context(None, None), 0))
        self.assertTrue(all(before[key] == n.needs[key] for key in k.life.NEEDS))
        self.assertFalse(n.keep["buildings"])
        keep = k.life.load_keep(self.world)
        for site in (True, "1", -1, 4, 99):
            self.assertIsNone(k.life.start_building(keep, "forge", plot=site))
        k.life.start_building(keep, "forge", plot=1)
        refused = lambda r: bool(r and r.get("refused") and "plan" not in r)  # noqa: E731
        self.assertTrue(refused(courtyard.manage(keep, dict(op="abandon", plot=True), k.iso())))
        self.assertIsNotNone(k.life.under_way(keep))
        keep = self.full()
        self.assertTrue(refused(courtyard.manage(keep, dict(op="extend", plot=2, **DESIGN), k.iso())))
        self.assertTrue(refused(courtyard.manage(keep, dict(op="extend", **dict(DESIGN, place="unknown")), k.iso())))
        self.assertIsNone(courtyard.manage(keep, dict(op="", place="", purpose="", fitting=""), k.iso()))
        self.assertNotIn("alteration", keep)
        self.step(plan("extend", **DESIGN))
        keep = k.life.load_keep(self.world)
        k.life.harm(keep, "forge", "dented")
        self.assertFalse(courtyard.available(keep))
        k.life.save_keep(self.world, keep)
        self.assertNotIn("raise", self.step(plan("abandon")).options[0])
        after = k.life.load_keep(self.world)
        self.assertNotIn("alteration", after)
        self.assertEqual(after["buildings"], keep["buildings"])

    def test_held_visitor_and_plan(self):
        self.step(dict(activity="raise", subject="forge"))
        n = k.Knight(Script(dict(plan("abandon"), waking_thought="sentinel")), "short")
        n.visitors = [{"from": "Test", "letter": "sentinel", "file": self.world / "inbox" / "fixture.json"}]
        d = n.decide(n.context(None, None), 0)
        self.assertNotIn('"works":', n.brain.prompts["decide"][1]["content"])
        n.act(d)
        with patch.object(n, "check", return_value=(False, "held")):
            n.reflect(d, None)
        self.assertNotIn("sentinel", json.dumps(n.diary[-1]))
        self.assertEqual(k.life.under_way(n.keep)["done"], 1)
        self.assertEqual(len(k.read_lines("construction.jsonl")), 1)

    def test_blank_condensation(self):
        n = k.Knight(Script(), "short")
        identity = deepcopy(n.identity)
        n.diary[-1]["text"] = "I count the stairs twice, always."
        n.memory["entries_since_condense"] = 1
        reply = dict(summary=" ", add=[dict(section="traits", text="new", seen="count the stairs")])
        with patch.object(n, "ask", return_value=reply):
            for _ in range(2):
                with self.assertRaises(k.LLMError):
                    n.condense()
                self.assertEqual(n.identity, identity)
            reply["summary"] = "My story." + LIFE
            reply["add"] *= 2
            n.condense()
            self.assertEqual(len(n.identity["added"]["traits"]), 1)

    def test_retelling_sees_his_records_and_keeps_old_versions(self):
        n = k.Knight(Script(), "short")
        n.diary = [dict(time=k.iso(), text=f"page {i}.", activity="rest") for i in range(60)]
        n.memory.update(summary="The old story.", pastimes=[
            dict(slug="a", name="Kite Mending", times=1, invented="2026-12-01T00:00:00+00:00"),
            dict(slug="b", name="Never Tried", times=0, invented="2026-12-01T00:00:00+00:00")])
        k.save("bestiary.json", {"kinds": {"fog": {"name": "Old Grey", "first": "2026-11-22T00:00:00+00:00", "count": 2},
                                           "golem": {"name": "", "first": "2026-11-24T00:00:00+00:00", "count": 1},
                                           "hill": {"name": "Unmet Hill", "count": 0}}})
        prompts = []

        def ask(task, prompt, **_):
            prompts.append(prompt)
            return dict(summary=f"Story {len(prompts)}." + LIFE, add=[], drop=[])
        with patch.object(n, "ask", side_effect=ask):
            for _ in range(4):
                n.memory["entries_since_condense"] = 8
                n.condense()
        for p in prompts:
            self.assertIn("Kite Mending (since 2026-12-01, 1 time)", p)
            self.assertIn("Old Grey (2026-11-22, 2 times)", p)
            for absent in ("Never Tried", "Unmet Hill", "None"):
                self.assertNotIn(absent, p)
        # from pages and records, never beside his last version (he copies it word for word) ...
        for p, last in zip(prompts, ("The old story.", "Story 1.", "Story 2.", "Story 3.")):
            self.assertIn("older pages of your diary:\n- 2026-01-05 UTC: page ", p)
            self.assertNotIn(last, p)
        # ... unless there are no older pages yet
        n.diary = n.diary[:8]
        n.memory["entries_since_condense"] = 8
        with patch.object(n, "ask", side_effect=ask):
            n.condense()
        self.assertIn("Story 4.", prompts[4])
        self.assertEqual([s["text"] for s in k.read_lines("stories.jsonl")],
                         ["The old story."] + [f"Story {i}." + LIFE for i in range(1, 5)])
        k.wake_store.validate(k.WORLD)

    def test_retelling_records_leave_visitors_out_and_stay_short(self):
        source = inspect.getsource(continuity.records)
        for name in ("gifts", "letters", "load(", "read_lines"):
            self.assertNotIn(name, source)
        best = {"people": {f"pedlar-{i}": {"name": f"Pedlar number {i} of the long road", "first": "2027-01-01",
                                           "last": f"2027-01-{i % 28 + 1:02}", "count": 9, "note": "x" * 400} for i in range(500)}}
        keep = {"repairs": {}, "buildings": [], "objects": [{"name": "a stool"}] * 900}
        text = continuity.records(keep, best, {"pastimes": []}, [{"title": f"Tale {i}"} for i in range(300)])
        self.assertNotIn("900", text)
        self.assertLess(len(text), 3500)
        text = continuity.records({"repairs": {}}, {}, {}, [{"title": "To Fire", "form": "Letter", "time": "2026-12-03T01:00"}])
        self.assertIn("To Fire (letter, 2026-12-03)", text)
        self.assertEqual(continuity.records({"repairs": {}}, {}, {}, []), "")
        self.assertEqual(continuity.older([], 0), "")

    def test_new_trait_needs_a_page_that_shows_it(self):
        n = k.Knight(Script(), "short")
        n.diary = [dict(time=k.iso(), text=t, activity="rest") for t in
                   ["Quiet day.", "Quiet day.", "I hummed at the forge.", *("Quiet day." for _ in range(18)), "I count the stairs\u2019 edge, twice."]]
        for seen, kept in (("", 0), (None, 0), (["x"], 0), ("the stairs", 0), ("I hum while I work", 0),
                           ("Quiet day. I count", 0), ("Quiet day. Quiet day", 0),
                           ("2026-01-05 UTC", 0), ("UTC: I hummed at", 0), ("Count the stairs' edge", 1), ("hummed at the FORGE", 1)):
            n.identity["added"] = {}
            n.memory["entries_since_condense"] = 1
            reply = dict(summary="Me." + LIFE, add=[dict(section="quirks", text="new", seen=seen)], drop=[])
            with patch.object(n, "ask", return_value=reply):
                n.condense()
            self.assertEqual(len(n.identity["added"]["quirks"]), kept, seen)

    def test_interests_are_answered_unseen(self):
        n = k.Knight(Script(), "short")
        n.memory["interests"] = {"repair": 24.0, "craft": 24.0}
        n.events = [dict(activity="rest", summary="You rested.", ok=True)]
        self.assertIn("repair (24.0)", n.context(None, None))              # (he still sees them when he decides)
        prompts = []

        def ask(task, prompt, **_):
            prompts.append(prompt)
            return dict(diary="A day.", mood="content", interests=["Kites", ""], plan=[])
        with patch.object(n, "ask", side_effect=ask):
            n.reflect(dict(activity="rest", mood="content", waking_thought="", intention=""), None)
        self.assertNotIn("on your mind lately", prompts[0])
        self.assertNotIn("24.0", prompts[0])
        self.assertEqual(n.memory["interests"], {"repair": 23.04, "craft": 23.04, "kites": 1.0})

    def test_an_odd_record_never_costs_him_the_wake(self):
        n = k.Knight(Script(), "short")
        n.diary = [dict(time=k.iso(), text=f"page {i}.", activity="rest") for i in range(30)]
        k.save("bestiary.json", {"kinds": {"fog": {"name": "Grey", "first": "2026-12-01", "count": None}}})
        n.memory["entries_since_condense"] = 8
        out = io.StringIO()
        with contextlib.redirect_stdout(out), patch.object(n, "ask", return_value=dict(summary="Me." + LIFE, add=[], drop=[])) as ask:
            n.condense()
        self.assertEqual(n.memory["summary"], "Me." + LIFE)
        self.assertIn("without the records list", out.getvalue())
        self.assertIn("older pages", ask.call_args.args[1])

    def test_interests_in_odd_shapes(self):
        for said, want in ((None, {}), ("roof", {}), ({"a": 1}, {}), (5, {}), ([None, 3, ["x"], " Kites "], {"kites": 1.0}),
                           (["Kites", "kites ", "KITES", "Roof"], {"kites": 1.0, "roof": 1.0})):
            n = k.Knight(Script(), "short")
            n.memory["interests"] = {}
            n.events = [dict(activity="rest", summary="You rested.", ok=True)]
            with patch.object(n, "ask", return_value=dict(diary="A day.", mood="content", interests=said, plan=[])):
                n.reflect(dict(activity="rest", mood="content", waking_thought="", intention=""), None)
            self.assertEqual(n.memory["interests"], want, said)

    def test_older_pages_move_along(self):
        diary = [dict(time=k.iso(), text=f"p{i}.", activity="rest") for i in range(300)]
        tellings = [re.findall(r"p(\d+)\.", continuity.older(diary, 8, turn)) for turn in range(60)]
        for picks in tellings:
            self.assertEqual(len(set(picks)), 6)
            self.assertEqual(picks, sorted(picks, key=int))
            self.assertLess(int(picks[-1]), 292)
        seen = [p for picks in tellings for p in picks]
        self.assertLess(max(seen.count(p) for p in seen), 8)               # (of 60: none is always there)
        self.assertGreater(len(set(seen)), 200)                            # ... and most of his days come round
        for size in range(9, 20):
            self.assertEqual(len(continuity.older(diary[:size], 8, 3).splitlines()), min(6, size - 8))

    def test_echo_is_noticed_and_only_logged(self):
        memory, out = {}, io.StringIO()
        story = "I woke on cold stone and mended the roof in the rain before supper."
        with contextlib.redirect_stdout(out):
            for _ in range(continuity.SAME_STORY - 1):
                continuity.notice_echo(memory, "story", story, story)
            for _ in range(continuity.SAME_INTERESTS + 5):
                continuity.notice_echo(memory, "interests", [], [])         # blank is an answer, not an echo
            self.assertEqual(out.getvalue(), "")
            continuity.notice_echo(memory, "story", story, story.replace("supper", "dinner"))
        self.assertIn("::warning::His story came out the same 3 times", out.getvalue())
        continuity.notice_echo(memory, "story", story, "Something else entirely happened to me today.")
        self.assertEqual(memory["echo"], {"story": 0, "interests": 0})
        n = k.Knight(Script(), "short")
        n.memory["echo"] = {"story": 9, "interests": 99}
        self.assertNotIn("99", n.context(None, None))

    def test_a_damaged_echo_count_starts_again(self):
        for echo in (None, [], "x", 5, {"story": "x"}, {"story": None}):
            memory = {"echo": echo}
            continuity.notice_echo(memory, "story", "the same words", "the same words")
            self.assertEqual(memory["echo"], {"story": 1}, echo)

    def test_a_scrap_never_replaces_his_story(self):
        n = k.Knight(Script(), "short")
        n.diary = [dict(time=k.iso(), text=f"page {i}.", activity="rest") for i in range(30)]
        n.memory.update(summary="The old story.", entries_since_condense=8)
        added = dict(n.identity.get("added") or {})
        with patch.object(n, "ask", return_value=dict(summary="I mend things.", add=[], drop=[])):
            with self.assertRaises(k.LLMError):                             # (the wake carries on: he tries next time)
                n.condense()
        self.assertEqual((n.memory["summary"], n.memory["entries_since_condense"]), ("The old story.", 8))
        self.assertEqual(n.identity.get("added") or {}, added)
        self.assertEqual(k.read_lines("stories.jsonl"), [])
        with patch.object(n, "ask", return_value=dict(summary="I mended the old roof at dusk. " * 200, add=[], drop=[])):
            n.condense()
        self.assertLessEqual(len(n.memory["summary"]), 2000)
        self.assertTrue(n.memory["summary"].endswith("roof at dusk."))
        self.assertEqual(continuity.whole("x" * 2500), "x" * 2000)

    def test_the_same_story_twice_still_moves_his_sources(self):
        n = k.Knight(Script(), "short")
        n.diary = [dict(time=k.iso(), text=f"p{i}.", activity="rest") for i in range(60)]
        k.save("bestiary.json", {"kinds": {kind: {"name": f"Name-{i}", "note": f"Mine {i}.", "first": "2026-12-01", "count": 1}
                                           for i, kind in enumerate(list(field_guide.PORTRAITS)[:12])}})
        with patch.object(n, "ask", return_value=dict(summary="Me." + LIFE, add=[], drop=[])) as ask:
            for _ in range(2):
                n.memory["entries_since_condense"] = 8
                n.condense()
                n.diary += [dict(time=k.iso(), text="new.", activity="rest") for _ in range(8)]
        first, second = (set(re.findall(r"Mine \d+\.", call.args[1])) for call in ask.call_args_list)
        self.assertEqual(len(first), 4)
        self.assertNotEqual(first, second)

    def test_retelling_brings_every_note_round(self):
        for size in (1, 3, 4, 7, 22):
            kinds = list(field_guide.PORTRAITS)[:size]
            best = {"kinds": {kind: {"name": f"Name-{i}.", "note": f"Mine {i}.", "first": f"2026-12-{i + 1:02}", "count": 1}
                              for i, kind in enumerate(kinds)}}
            seen = set()
            for turn in range(size + 4):
                text = continuity.records({"repairs": {}}, best, {}, [], turn)
                notes = re.findall(r"Your note on Name-(\d+)\.: Mine \1\.", text)
                self.assertEqual(len(notes), len(set(notes)))
                self.assertEqual(len(notes), min(4, size))
                seen.update(notes)
            self.assertEqual(len(seen), size)
        best = {"kinds": {"fog": {"name": "Old Grey", "note": "Seen with the hill: mist.", "first": "2026-12-01", "count": 1}}}
        self.assertNotIn("Your note", continuity.records({"repairs": {}}, best, {}, []))

    def test_light_review_fixes(self):
        """Codex's light review, 12-20: odd digits in a plot, the north path when a design is declined,
        malformed and paused plans, and a report shown as told, not as 'last time'."""
        self.full()
        # "²" passes str.isdigit() but not int(): it once stopped a wake, top level or nested
        self.assertEqual(courtyard.plot_number(" 4 "), 4)
        for odd in ("\u00b2", "\u0664"):
            self.assertEqual(courtyard.plot_number(odd), odd)
        self.step(dict(activity="rest", plot="\u00b2"))
        self.assertIn("plot must be a number", self.step(plan("pause", plot="\u00b2")).reflections[-1])
        self.assertIn("unavailable", self.step(dict(activity="raise", subject="Bell tower", plot="\u00b2")).reflections[-1])
        # a declined design on a northern site is remembered there, not in the courtyard
        chat = Script.chat
        design = dict(name="Bell tower", about="To ring the hours", kind="creative",
                      look=dict(roof="spire", walls="stone", size="small", accent="ochre", feature="bench"))
        answer = [json.dumps({})]
        def respond(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: design"):
                return answer[0]
            return chat(brain, messages, **kw)
        with patch.object(Script, "chat", respond):
            told = self.step(dict(activity="raise", subject="Bell tower", plot=5)).reflections[-1]
            self.assertIn("- paced out a building spot on the north path, just outside the walls, and sketched", told)
            self.assertNotIn("paced out the courtyard", told)
            answer[0] = json.dumps(design)
            self.step(dict(activity="raise", subject="Bell tower", plot=5))
        # malformed works are reported; left-out ones stay quiet
        self.assertIn("works must be a JSON object, as in the reply format", self.step(dict(activity="rest", works="pause")).reflections[-1])
        for quiet in (" ", False, 0, None):
            self.assertNotIn("not recorded", self.step(dict(activity="rest", works=quiet)).reflections[-1])
        self.assertNotIn("not recorded", self.step(dict(activity="rest")).reflections[-1])
        # a paused plan is called paused
        self.step(plan("pause"))
        self.assertIn("the paused plan is for Bell tower",
                      self.step(plan("renovate", place="forge", **{k_: DESIGN[k_] for k_ in ("purpose", "fitting")})).reflections[-1])
        self.assertIn("the plan for Bell tower is paused",
                      self.step(plan("renovate", purpose="reading", fitting="bench")).reflections[-1])
        self.assertTrue(k.life.under_way(k.life.load_keep(self.world))["paused"])
        # what he was told comes back as an earlier report, without saying who said it or when he last met
        k.append_line("encounters.jsonl", dict(time="2026-01-01T19:00:00+00:00", kind="axolotl", id="told",
                                               steps=[{}], journal={"report": "The miller said it came at dawn."}))
        seen = []
        def listen(brain, messages, **kw):
            seen.append(messages[-1]["content"])
            return chat(brain, messages, **kw)
        a = dict(id="z", kind="axolotl", day="2026-01-05", drive="", start=k.iso(Clock.at),
                 end=k.iso(Clock.at + dt.timedelta(hours=1)))
        k.save("creatures.json", {"appearances": [a]})
        with patch.object(Script, "chat", listen):
            k.Knight(Script(), "short").encounter(a)
        shown = [s for s in seen if "The miller said it came at dawn." in s]
        self.assertTrue(shown)
        self.assertIn("An earlier report (2026-01-01 UTC; what you were told, not something you saw)", shown[0])
        self.assertFalse(any("last time" in s for s in shown))

    def test_field_encounter(self):
        old = Script.chat
        chat = []
        def reply(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: encounter_after"):
                chat.append(messages[-1]["content"])
                if len(chat) == 4:
                    return json.dumps(dict(name=["bad"], note="It swam off into the reeds. " * 12, report="y"*170))
                return json.dumps(dict(name="Blue", note="I saw\u2028blue.", theory="Perhaps wind?") if len(chat) < 3 else
                                  dict(note="It was green.", correction=True, withdraw=True))
            return old(brain, messages, **kw)

        for i in range(4):
            n = k.Knight(Script(), "short")
            a = dict(id=str(i), kind="axolotl", day="2026-01-05", drive="",
                     start=k.iso(Clock.at + dt.timedelta(minutes=10 if i == 0 else 0)),
                     end=k.iso(Clock.at + dt.timedelta(hours=1)))
            appearances = [a]
            if not i:
                a.update({"with": "partner", "with_kind": "thorn"})
                appearances.append(dict(a, id="partner", kind="thorn", companion=True,
                                        **{"with": a["id"], "with_kind": a["kind"]}))
            k.save("creatures.json", {"appearances": appearances})
            with patch.object(Script, "chat", reply):
                n.encounter(a)
            state = k.creatures.load(self.world)
            best = k.creatures.load_bestiary(self.world)
            k.creatures.witness(state, best, Clock.at + dt.timedelta(hours=2))
            self.assertTrue(state["appearances"][0]["witnessed"])
            if not i:   # begun in its signs, ten minutes early: it comes into sight during the meeting (keeper, 12-20)
                row = k.read_lines("encounters.jsonl")[0]
                self.assertTrue(row["steps"][0]["signs"] and not any(s.get("signs") for s in row["steps"][1:]))
                self.assertTrue(state["appearances"][1]["witnessed"])   # its companion came with it
                self.assertIn("thorn", best["kinds"])
                self.assertIn("journal", row)
                self.assertIn("Then you see it", chat[0])
            Clock.at += dt.timedelta(days=1)
        self.assertIn("Earlier guess", chat[2])
        self.assertNotIn("Earlier guess", chat[-1])
        self.assertEqual(best["kinds"]["axolotl"]["name"], "Blue")
        self.assertEqual(best["kinds"]["axolotl"]["note"], ("It swam off into the reeds. " * 10).rstrip())  # trimmed, not lost (review 12-17)
        self.assertEqual([r["id"] for r in k.encounters.recent(self.world)], ["0", "1", "2", "3"])
        self.assertEqual(len((self.world / "encounters.jsonl").read_text(encoding="utf8").splitlines()), 4)
        rows = k.read_lines("encounters.jsonl")
        pages = list(journal.pages(rows, "axolotl"))
        self.assertEqual([p["observation"] for p in pages], ["I saw\u2028blue.", "I saw\u2028blue.", "It was green.", ("It swam off into the reeds. " * 10).rstrip()])
        self.assertEqual(pages[-1]["report"], "y"*159 + "\u2026")
        self.assertNotIn("corrects", pages[-1])
        self.assertEqual(pages[-2]["corrects"], "1")
        self.assertIsNone(journal.previous(rows, "axolotl")[1])

    def test_arrives_mid_meeting(self):
        """Keeper, 12-20 (option A): a meeting begun in its signs has one step with nothing in sight,
        a plain outcome with no dice, and then it comes into sight and the meeting goes on as usual."""
        old, real, met = Script.chat, k.encounters.resolve, k.outdoors.where_met
        for first in ("speak", "prepare", "hide"):
            kind, where = ("bloom", "lake") if first == "hide" else ("axolotl", None)
            second = "bogus" if first == "speak" else "watch"       # (an unclear choice once it is here, too)
            prompts, ctxs, picks, efforts = [], [], iter([first, second, "watch"]), []
            def reply(brain, messages, **kw):
                if messages[-1]["content"].startswith("TASK: encounter\n"):
                    prompts.append(messages[-1]["content"])
                    efforts.append(kw.get("effort"))
                    return json.dumps(dict(thought="Hm.", choice=next(picks), how="I wait and see."))
                return old(brain, messages, **kw)
            def resolve(a, choice, how, ctx, rng=None):
                ctxs.append(ctx)
                return real(a, choice, how, ctx, rng)
            a = dict(id=first, kind=kind, day="2026-01-05", drive="", start=k.iso(Clock.at + dt.timedelta(minutes=15)),
                     end=k.iso(Clock.at + dt.timedelta(hours=1)))
            k.save("creatures.json", {"appearances": [a]})
            with patch.object(Script, "chat", reply), patch.object(k.encounters, "resolve", resolve), \
                    patch.object(k.outdoors, "where_met", lambda *x: where or met(*x)):
                n = k.Knight(Script(), "short")
                n.encounter(a)
            self.assertIn("It hasn't reached you yet", prompts[0])   # (its signs may be plain to see: review 12-21)
            self.assertNotIn("in sight yet", prompts[0])
            if kind == "axolotl":
                self.assertIn("A soft pink shape in the flooded meadow", prompts[0])
            self.assertNotIn("Then you see it", prompts[0])
            self.assertNotIn("risks and rewards", prompts[0])
            self.assertEqual(re.findall(r"^- \[([a-z_]+)\] ", prompts[0], re.M), ["prepare", "watch", "hide", "leave"])
            self.assertIn("Then you see it", prompts[1])
            self.assertIn("risks and rewards", prompts[1])
            self.assertNotIn("- [prepare]", prompts[1])
            self.assertEqual(efforts[:2], ["low", "medium"])           # the careful thought goes to the first sight of it
            row = k.read_lines("encounters.jsonl")[-1]
            s0 = row["steps"][0]
            self.assertTrue(s0["signs"])
            self.assertEqual(s0["result"], "neutral")
            self.assertLessEqual(len(row["steps"]), k.encounters.STEPS_MOST)
            self.assertEqual(len(ctxs), len(row["steps"]) - 1)          # dice only once it is here
            self.assertTrue(k.creatures.load(self.world)["appearances"][0]["seen"])
            self.assertIn("journal", row)
            if first == "speak":   # not on offer before it arrives: the unclear-choice default, as for any other
                self.assertEqual((s0["choice"], s0.get("fallback")), ("watch", "invalid"))
                self.assertEqual(s0["happened"], "You watch for whatever is coming. Then it is here.")
                self.assertFalse(ctxs[0]["prepared"])
                self.assertEqual(row["steps"][1].get("fallback"), "invalid")
            elif first == "prepare":   # getting ready keeps its one effect: halved odds of a bad turn, later on
                self.assertEqual(s0["choice"], "prepare")
                self.assertTrue(ctxs[0]["prepared"])
            else:                  # at the lake there is no door or fire to go to (review 12-21)
                self.assertIn("- [hide] take cover where you are and keep still", prompts[0])
                self.assertIn("- [hide] take cover where you are and keep still", prompts[1])
                self.assertEqual(s0["happened"], "You take cover where you are and keep still. Then it is here.")
                self.assertIn("- [prepare] get ready before it arrives: gather your things", prompts[0])
                options = "".join(re.findall(r"^- \[.*$", prompts[0] + prompts[1], re.M))
                for keep_words in ("bar the door", "by the fire", "bank the fire", "see to the door"):
                    self.assertNotIn(keep_words, options + json.dumps(row))
            # Next time, it remembers only what it saw: nothing from before it came, and no intent read into
            # an unclear choice (review 12-21).
            past = "\n".join(k.minds.history(self.world, kind, Clock.at))
            last = past.splitlines()[-1]
            self.assertEqual(last.count("; then "), len(row["steps"]) - 2)
            self.assertNotIn("()", past)
            self.assertNotIn(f"he chose to {first}", last)
            if first == "speak":
                self.assertIn(": he stood watching, and it went", last)
            else:                  # (a clear choice once it is here: remembered as his choice, with how)
                self.assertIn(": he chose to watch (I wait and see.), and it went", last)
            Clock.at += dt.timedelta(days=1)

    def test_rare_recall_and_backlog(self):
        brain = Script("rest")
        n = k.Knight(brain, "short")
        n.diary = [dict(time=k.iso(), text=f"page {i}.", activity="rest") for i in range(1008)]
        n.diary[0].update(text="sea-glass", bookmark=True, mood="curious")
        n.diary[-12].update(attempt=True, label="study attempt")
        before = deepcopy(n.diary)
        n.memory["entries_since_condense"] = 12
        n.condense()
        self.assertEqual(n.memory["entries_since_condense"], 2)
        story = brain.prompts["condense"][1]["content"]
        self.assertIn("[study attempt] page 996.", story)
        self.assertNotIn("page 1006.", story)
        self.assertNotIn("sea-glass", story)
        self.assertNotIn("Earlier diary you marked", story)
        n.decide(n.context(None, None), 0)
        self.assertIn("sea-glass", brain.prompts["decide"][1]["content"])
        for _ in range(180):
            self.assertIn("mood then: curious", continuity.recall(n.diary)[0])
        self.assertEqual(before, n.diary)
        self.assertFalse(continuity.recall(n.diary[:-1])[0])
        batch, left = continuity.pending(before, 8)
        self.assertEqual((batch.count("page "), left), (8, 0))

    def test_goals_restart_and_fallback(self):
        chat = Script.chat
        for op in ("set", "pause", "revise", "resume", "invalid", "abandon"):
            def respond(brain, messages, **kw):
                raw = chat(brain, messages, **kw)
                if messages[-1]["content"].startswith("TASK: reflect"):
                    return json.dumps(dict(json.loads(raw), bookmark=True, personal=dict(
                        op="abandon" if op == "invalid" else op, text=op + " a question")))
                return raw
            with patch.object(Script, "chat", respond):
                self.step("obsolete" if op == "invalid" else "rest")
            state = k.load("memory.json", {}).get("personal_goal")
            entry = k.read_lines("diary.jsonl")[-1]
            self.assertEqual(bool(entry.get("bookmark")), op != "invalid")
            if op == "abandon":
                self.assertIsNone(state)
            else:
                self.assertEqual(state["state"], "paused" if op in ("pause", "revise") else "open")
                if op in ("resume", "invalid"):
                    self.assertEqual(state["text"], "revise a question")


class Records(unittest.TestCase):
    def test_growing_book(self):
        diary = []
        cursor = 0
        for i in range(180):
            diary += [dict(text=str(i), time=k.iso(), bookmark=j == 0) for j in range(8)]
            _, cursor = continuity.recall(diary, cursor)
            self.assertEqual(cursor, 8*i + 1)

    def test_anniversary(self):
        state = {}
        def choose(date, op):
            entry = {}
            continuity.update(state, entry, dict(personal=dict(op=op, text="One line")), dt.date.fromisoformat(date))
            return entry.get("personal")
        choose("2028-02-29", "remember")
        self.assertFalse(choose("2029-02-28", "mark"))
        self.assertEqual(choose("2029-03-02", "mark")["anniversary"], "2029-03-01")
        self.assertFalse(choose("2029-03-02", "mark"))
        choose("2030-03-01", "change")
        self.assertTrue(choose("2030-03-01", "skip"))
        self.assertFalse(choose("2030-03-01", "mark"))
        self.assertFalse(choose("2031-03-03", "mark"))
        self.assertTrue(choose("2032-02-29", "mark"))
        choose("2032-02-29", "lapse")
        self.assertFalse(state)
        choose("2032-12-31", "remember")
        self.assertEqual(choose("2034-01-01", "mark")["anniversary"], "2033-12-31")
        self.assertEqual(continuity.today(dt.datetime(2030, 7, 1, 4, tzinfo=dt.timezone.utc)), dt.date(2030, 7, 1))

    def test_reminder_words(self):
        """Review finding 7: the decision's own intention field is what the page shows he's doing."""
        state = dict(personal_goal=dict(date="2026-12-10", state="open", text="Name the stars."),
                     tradition=dict(since="2025-12-17", text="The first stone was laid."))
        day = dt.date(2026, 12, 17)
        for text in (continuity.reminders(state, day), continuity.prompt(state, day)):
            self.assertNotIn("intention", text.lower())
        self.assertIn("aim or question you set yourself", continuity.reminders(state, day))
        self.assertIn("was laid. Mark it", continuity.reminders(state, day))

    def test_journal(self):
        report = journal.page_for(dict(report="I was told the water froze."), None, None)
        self.assertEqual(report, {"report": "I was told the water froze."})
        told = dict(time="2026-12-13T19:00:00+00:00", kind="pedlar", id="p", person="wim", steps=[{}], journal=report)
        later = dict(told, id="q", time="2026-12-14T19:00:00+00:00", journal={"observation": "He came back."})
        self.assertEqual(journal.last_report([told, later], "pedlar", "wim")["event"], "p")
        self.assertIsNone(journal.last_report([told, later], "pedlar", "someone else"))
        self.assertEqual(journal.fit("One two three. Four five six.", 20), "One two three.")
        self.assertEqual(journal.fit("aaaa bbbb cccc dddd", 12), "aaaa bbbb\u2026")
        self.assertLessEqual(len(journal.fit("z" * 400, 300)), 300)
        # a decimal point is no sentence end (Codex 12-20): "rose 1." lost the measure and its ellipsis
        river = ("We walked the bank at dusk and counted the herons that came back to the reeds, and the miller "
                 "said the river rose 1.5 metres last spring before the dam was mended by the village")
        trimmed = journal.fit(river, 160)
        self.assertTrue(len(trimmed) <= 160 and trimmed.endswith("\u2026") and "1.5" in trimmed)
        self.assertEqual(journal.fit('He said "Go home." Then he left the bridge for good.', 30), 'He said "Go home."')
        first = dict(time=k.iso(), kind="axolotl", id="a", steps=[{}], why="hidden",
                     journal=journal.page_for(dict(note="I mistook the tail.", theory="Perhaps rain?"), None, None))
        rows = [first, first, dict(first, id="b", steps=[]), dict(first, id="c", person="other"),
                dict(first, id="d", kind="other"), dict(first, id="e", journal=None, note="hearsay")]
        latest, guess = journal.previous(rows, "axolotl")
        for _ in range(180):
            text = journal.prompt(latest, guess)
            self.assertIn("still uncertain", text)
            self.assertFalse("hidden" in text or "hearsay" in text)
        rows.append(dict(first, id="f", journal=journal.page_for(
            dict(note="I was wrong.  Two fins.", correction=True, theory="Perhaps cold?"), latest, guess)))
        pages = list(journal.pages(json.loads(json.dumps(rows)), "axolotl"))
        self.assertEqual([p["observation"] for p in pages], ["I mistook the tail.", "I was wrong.  Two fins."])
        self.assertEqual((pages[-1]["corrects"], pages[-1]["revises"]), ("a", "a"))
        rows.append(dict(first, id="g", journal=journal.page_for(
            dict(withdraw=True), *journal.previous(rows, "axolotl"))))
        self.assertIsNone(journal.previous(rows, "axolotl")[1])


if __name__ == "__main__":
    unittest.main()
