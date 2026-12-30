"""Offline drills for the six callers (kin.py). All world, visitor, Git and model I/O is isolated.
    py -X utf8 brain/kin_test.py"""
import datetime as dt
import json
import random
import unittest
from unittest.mock import patch

import kin
import minds
from reliability_test import Clock, OfflineWorld, Script, k

NOON = dt.datetime(2026, 1, 5, 17, tzinfo=dt.timezone.utc)      # noon, the keeper's clock


class Callers(OfflineWorld):
    def setUp(self):
        super().setUp()
        p = patch.dict(k.os.environ, {"KNIGHT_ALL_BEINGS": "on", "KNIGHT_CREATURES": "on"})
        p.start()
        self.addCleanup(p.stop)
        Clock.at, self.gemini = NOON, True

    def visit(self, kind, picks, lines=(), how="I wait and see.", state=None, check=None):
        """One whole meeting, as it really runs. Returns (the state after, his prompts, the saved row, the voice's prompts)."""
        state = state or {"appearances": []}
        a = kin.make(state, kind, dt.date(2026, 1, 5), Clock.at, random.Random(5))
        a["start"], a["end"] = k.iso(Clock.at), k.iso(Clock.at + dt.timedelta(minutes=40))
        state["appearances"] = [x for x in state["appearances"] if x["id"] != a["id"]] + [a]
        k.save("creatures.json", state)
        old, seen, heard, picks, lines = Script.chat, [], [], iter(picks), iter(lines)

        def reply(brain, messages, **kw):
            said = messages[-1]["content"]
            self.tasks.append(said.split("\n")[0])
            if said.startswith("TASK: encounter\n"):
                seen.append(said)
                return json.dumps(dict(thought="Hm.", choice=next(picks), how=how))
            if said.startswith("TASK: caller_speaks"):
                heard.append(said)
                return json.dumps({"says": next(lines, "")})
            return old(brain, messages, **kw)

        self.tasks = []
        extra = [patch.object(k.Knight, "check", check)] if check else []
        for p in extra:
            p.start()
        try:
            with patch.object(Script, "chat", reply), patch.object(Script, "gemini_ok", lambda s: self.gemini), \
                    patch.object(Script, "chat_gemini", lambda s, m, **kw: reply(s, m, **kw)), patch.object(k.minds, "can_think", lambda *x: True), \
                    patch.object(kin, "may_speak", lambda a, c, o, rng=None: a["kind"] not in kin.SILENT and c != "leave"
                                 and len(a["kin"]["did"].get("said", [])) < kin.LINES_MOST):
                n = k.Knight(Script(), "short")
                n.encounter(dict(a))
                self.keep = n.keep                               # (saved with the rest at the end of a wake)
        finally:
            for p in extra:
                p.stop()
        state = k.creatures.load(self.world)
        best = k.creatures.load_bestiary(self.world)
        k.creatures.witness(state, best, Clock.at + dt.timedelta(hours=2))
        k.save("creatures.json", state)
        k.save("bestiary.json", best)
        return state, seen, k.read_lines("encounters.jsonl")[-1], heard

    @staticmethod
    def last(state, kind):
        return [x for x in state["appearances"] if x["kind"] == kind][-1]

    def test_whole_meeting_and_memory(self):
        for kind in kin.KINDS:
            with self.subTest(kind=kind):
                state, seen, row, heard = self.visit(kind, ["look", "speak", "watch"], ["The walk was long. ", "Metal is a good idea."])
                self.assertIn("- [look] ", seen[0])
                self.assertNotIn("- [look] ", seen[1])             # looked at once: not offered again
                self.assertIn("child's drawing", row["steps"][0]["happened"])
                a = self.last(state, kind)
                # nothing else ever speaks or acts for them: the other beings' minds stay out of it
                self.assertLessEqual({t for t in self.tasks if t.startswith("TASK")}, {"TASK: encounter", "TASK: check", "TASK: caller_speaks", "TASK: encounter_after"})
                self.assertNotIn("mind", a)
                self.assertNotIn("worked", k.creatures.load_bestiary(self.world)["kinds"][kind])   # (no choice is marked as the one that works)
                self.assertTrue(a["witnessed"])
                mem = state["kin"][kind]
                self.assertEqual((mem["visits"], mem["met"], mem["trust"]), (1, 1, 1))
                self.assertTrue(mem["before"]["looked"] and mem["before"]["spoke"])
                self.assertEqual(bool(heard), kind not in kin.SILENT)
                self.assertEqual(bool(mem["said"]), kind not in kin.SILENT)
                for prompt in heard:                               # what was said is never handed back to its voice as fact
                    self.assertNotIn("nights", prompt.split("not mention")[0].lower())
                # it goes a while after, and not at once
                self.assertLessEqual(k.encounters._parse(a["end"]), Clock.at + dt.timedelta(minutes=13))
                self.assertGreater(k.encounters._parse(a["end"]), Clock.at)
                self.assertLessEqual(len(a.get("caption") or ""), 240)
                # the page is given the drawing and what happened, never its thoughts or its words' record
                public = k.creatures.export(self.world)
                shown = json.dumps(public)
                for private in ('"topic"', '"notices"', '"facts"', '"said"', '"trust"', '"hush"'):
                    self.assertNotIn(private, shown)
                Clock.at += dt.timedelta(days=4)

    def test_it_comes_as_it_was_left(self):
        state, *_ = self.visit("kinhair", ["drive_off"])
        self.assertEqual(state["kin"]["kinhair"]["trust"], -2)
        end = k.encounters._parse(self.last(state, "kinhair")["end"])
        self.assertLessEqual(end, Clock.at + dt.timedelta(minutes=7))
        self.assertFalse(state["kin"]["kinhair"]["before"].get("gift"))        # nothing left behind when sent off
        self.assertFalse(kin._free(state, "kinhair", Clock.at + dt.timedelta(days=30)))
        self.assertTrue(kin._free(state, "kinhair", Clock.at + dt.timedelta(days=33)))
        Clock.at += dt.timedelta(days=40)
        state, seen, row, heard = self.visit("kinhair", ["leave"], state=state)
        a = self.last(state, "kinhair")
        self.assertEqual(a["kin"]["manner"], "careful")
        self.assertIn("sent you off", " ".join(a["kin"]["facts"]))
        self.assertEqual(state["kin"]["kinhair"]["trust"], -1)                  # left in peace: it takes heart again
        for _ in range(4):
            Clock.at += dt.timedelta(days=40)
            state, seen, row, heard = self.visit("kinhair", ["look", "watch"], state=state)
        self.assertEqual(self.last(state, "kinhair")["kin"]["manner"], "known")
        self.assertIn("Last time it showed you a", seen[0].replace("a child's drawing", "a"))

    def test_gifts_and_what_he_gives(self):
        with patch.object(kin, "GIFT_CHANCE", 1):
            state, seen, row, _ = self.visit("kincoil", ["offer", "watch"], how="I hold out half a loaf of bread")
        mem = state["kin"]["kincoil"]
        self.assertTrue(mem["before"]["gave"])
        gift = mem["before"]["gift"]
        self.assertIn(gift, kin.GIFTS["kincoil"])
        keep = self.keep
        self.assertTrue(kin.still_has(keep, gift))
        self.assertIn("you still have it", kin.known_line(state, "kincoil", keep))
        keep["finds"] = []
        self.assertNotIn("still have", kin.known_line(state, "kincoil", keep))   # only while it is true
        given = [mem["gifts"][0]["what"]]
        for i in range(12):                                                      # never one of the last few again
            a = kin.make(state, "kincoil", dt.date(2026, 3, 1), Clock.at, random.Random(i))
            self.assertNotIn(a["kin"]["gift"], given[-4:])
            given.append(a["kin"]["gift"])
            mem["gifts"].append({"what": a["kin"]["gift"], "at": k.iso()})

    def test_words_kept_back(self):
        # screening that says no: the plain account stands in, and its words are not shown
        state, *_ = self.visit("kinwax", ["look", "watch"], ["Your fire is fed.", "Wax remembers a warm hand."],
                               check=lambda self, *x, **kw: (False, "no"))
        self.assertNotIn("It says", self.last(state, "kinwax").get("caption") or "")
        # what it must not say, and what it has said before, are never said
        a = {"kind": "kinpit", "kin": {"did": {}, "drawing": state["kin"]["kinwax"]["drawings"][-1] | {"wrong": "hole"}}}
        out = {"text": "It stands there."}
        for bad in ("I watch you from the hill.", "My child has a lesson.", "I come at night."):
            with patch.object(minds, "_ask", lambda *x, **kw: {"says": bad}):
                a["kin"]["did"] = {}
                self.assertEqual(minds.kin_line(None, a, "speak", "hello", out, []), "")
        with patch.object(minds, "_ask", lambda *x, **kw: {"says": "The moss likes the north side."}):
            self.assertEqual(minds.kin_line(None, a, "speak", "hello", out, ["Moss likes the north side best."]), "")
            self.assertTrue(minds.kin_line(None, a, "speak", "hello", out, ["A bird flew through me."]))
        self.gemini = False
        Clock.at += dt.timedelta(days=30)
        state, _, _, heard = self.visit("kinhair", ["look", "speak"], ["I am late."])    # no Gemini: no other model speaks for it
        self.assertEqual((heard, state["kin"]["kinhair"]["said"]), ([], []))
        self.assertEqual(kin.tidy("kinwax", "The sheep are standing close together."), "")    # (nothing that is not there)
        self.assertEqual(kin.tidy("kinwax", "The paper makes him look taller."), "The paper makes him look taller.")
        # the weather only now and then, and not three lines in a row that begin alike
        self.assertTrue(kin.too_close("The clouds are thick.", ["My knees are short.", "It is a warm sun.", "He made it."]))
        self.assertFalse(kin.too_close("The clouds are thick.", ["It is a warm sun."] + ["He made it.", "My knees."] * 3))
        self.assertTrue(kin.too_close("The wall is good.", ["The moss is soft.", "The paper is thin."]))
        self.assertFalse(kin.too_close("The wall is good.", ["The moss is soft.", "My hands are big."]))
        with patch.object(minds, "_ask", side_effect=minds.llm.LLMError("down")):    # no voice: a silent visit, never a broken one
            self.assertEqual(minds.kin_line(None, a, "speak", "hello", out, []), "")

    def test_through_a_real_check_in(self):
        """As it goes live: planned in an old saved world, met on a check-in of its own, saved, and then an ordinary wake."""
        self.wake("rest")
        Clock.at += dt.timedelta(days=1)
        state = k.creatures.load(self.world)
        state["appearances"] = []
        state["planned"] = [(Clock.at + dt.timedelta(days=d)).date().isoformat() for d in range(-2, 5)]   # (nobody else these days)
        a = kin.make(state, "kintrio", Clock.at.date(), Clock.at, random.Random(5))
        a["start"], a["end"] = k.iso(Clock.at), k.iso(Clock.at + dt.timedelta(minutes=40))
        state["appearances"] = [a]
        k.save("creatures.json", state)
        brain = Script()
        with patch.object(k, "FakeBrain", return_value=brain), patch.object(k.sys, "argv", ["knight", "--fake", "--mode", "encounter"]), \
                patch.object(Script, "gemini_ok", lambda s: True), patch.object(Script, "chat_gemini", lambda s, m, **kw: '{"says": "He is short. / No, tall."}'):
            k.main()
        met = self.last(k.creatures.load(self.world), "kintrio")
        self.assertTrue(met["met"] and met["seen"] and met["kin"]["did"]["chose"])
        self.assertEqual(k.read_lines("encounters.jsonl")[-1]["kind"], "kintrio")
        Clock.at += dt.timedelta(hours=3)
        brain = self.wake("rest")
        state = k.creatures.load(self.world)
        self.assertEqual(state["kin"]["kintrio"]["visits"], 1)
        self.assertNotIn("kintrio", " ".join(m["content"] for ms in brain.prompts.values() for m in ms))   # (never its inside name)
        self.assertIn("drawing", " ".join(m["content"] for ms in brain.prompts.values() for m in ms))       # his diary can have it

    def test_old_world_and_shut_gate(self):
        # a world saved before any of this has no place for them: planning makes one, and nothing else changes
        state = {"appearances": [], "planned": []}
        sched = k.weather.update(self.world, Clock.at)
        made = [kin.plan_day(state, dt.date(2026, 1, 5) + dt.timedelta(days=d), sched) for d in range(60)]
        self.assertTrue(any(made))
        with patch.dict(k.os.environ, {"KNIGHT_ALL_BEINGS": ""}), patch.object(
                k.creatures, "RELEASED", k.creatures.RELEASED - set(kin.KINDS)):
            self.assertFalse(any(kin.plan_day({"appearances": []}, dt.date(2026, 1, 5) + dt.timedelta(days=d), sched) for d in range(60)))
        # an unfinished visit from before a change of plans still reads
        self.assertEqual(kin.known_line({}, "kinhair", {}), "")
        self.assertEqual(kin.public({"kind": "kinhair"}), {"did": {}})

    def test_they_wait_until_the_keeper_says(self):
        """Switched off on the real keep (keeper, 2026-12-29). When they are released, their names go in creatures.RELEASED
        and this test goes."""
        sched = k.weather.update(self.world, Clock.at)
        with patch.dict(k.os.environ, {"KNIGHT_ALL_BEINGS": ""}):
            state = {"appearances": []}
            self.assertFalse(set(kin.KINDS) & k.creatures.RELEASED)
            self.assertFalse(any(kin.plan_day(state, dt.date(2026, 1, 5) + dt.timedelta(days=d), sched) for d in range(1200)))
            self.assertEqual(state, {"appearances": []})                   # (and nothing about them is written down)

    def test_ten_years_stay_small(self):
        state, rng = {"appearances": []}, random.Random(4)
        best = {"kinds": {}}
        for i in range(160):
            t = Clock.at + dt.timedelta(days=24 * i)
            a = kin.make(state, "kintrio", t.date(), t, rng)
            kin.prepare(a, state, {}, None, t)
            a["kin"]["did"] = {"chose": ["look"], "looked": True, "gift": a["kin"]["gift"], "gave": "bread", "said": [f"line {i} one", f"line {i} two"]}
            kin.witnessed(state, best, a)
        self.assertLess(len(json.dumps(state["kin"]["kintrio"])), 12000)
        self.assertEqual(state["kin"]["kintrio"]["met"], 160)


if __name__ == "__main__":
    unittest.main()
