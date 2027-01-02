"""Session 7B. Run python brain/ecology_test.py. Synthetic schedules and offline wakes only."""
import datetime as dt
import json
import os
import random
import unittest
from unittest.mock import patch

import creatures as c
import encounters as e
import knight as k
import minds
from reliability_test import Clock, OfflineWorld, Script

DAY = dt.timedelta(days=1)
T = dt.datetime(2026, 6, 1, 15, tzinfo=dt.timezone.utc)


def visit(kind, when=T, size=.9, age=""):
    a = c._appearance(kind, when.date(), when, random.Random(42), {"appearances": []})
    a.update(start=c._iso(when), end=c._iso(when + dt.timedelta(hours=1)))
    a["variant"].update(size=size, age=age)
    c.identify(a)
    return a


class Ecology(unittest.TestCase):
    def test_seasons_trail_and_recovery(self):
        empty = {"appearances": []}
        for kind, month in [("axolotl", 4), ("bellcrab", 7), ("basilisk", 7), ("glassbeak", 10)]:
            self.assertEqual(c.ecology(kind, empty, T.replace(month=month)), 1.25)
            self.assertEqual(c.ecology(kind, empty, T.replace(month=1)), .75)
            self.assertTrue(all(c.ecology(kind, empty, T.replace(month=m)) > 0 for m in range(1, 13)))
        for kind, previous in c.LOCAL_TRAIL.items():
            a = visit(previous, T - DAY)
            state = {"appearances": [a]}
            base = c.ecology(kind, empty, T)
            self.assertEqual(c.ecology(kind, state, T), 1.25 * base)
            self.assertEqual(c.ecology(kind, state, T + 4 * DAY), base)
            self.assertEqual(c.ecology(kind, state, T - DAY), c.ecology(kind, empty, T - DAY))
            a["cancelled"] = True
            self.assertEqual(c.ecology(kind, state, T), base)
        # The same bird can still be put off by a recent territorial being.
        self.assertEqual(c.ecology("glassbeak", {"appearances": [visit("basilisk", T-DAY)]}, T), .3)

    def test_actual_planning_and_gates(self):
        # Force one eligible kind at a time, not an assertion about random frequency.
        rainy = {"periods": [{"kind": "rain", "start": c._iso(T - DAY), "end": c._iso(T + DAY)}]}
        for kind in c.LOCAL_SEASON:
            def plan(sched, state):
                with patch.object(c, "released", lambda x: x == kind), patch.dict(c.DAY_CHANCE, dict.fromkeys(c.DAY_CHANCE, 1)):
                    return c.plan_day(state, T.date(), sched, 0, random.Random(3))
            state = {"appearances": [], "cooldowns": {}}
            a = plan(rainy, state)
            self.assertIn("individual", a)
            self.assertEqual(a, plan(rainy, state))
            if kind == "axolotl":
                self.assertIsNone(plan({}, state))
            if kind == "basilisk":
                self.assertIsNone(plan(rainy, {**state, "appearances": [visit("fog", T - DAY)]}))
            state["cooldowns"][kind] = c._iso(T + DAY)
            self.assertIsNone(plan(rainy, state))
        self.assertNotIn("individual", visit("warden"))

    def test_identity_and_growth(self):
        for kind in c.LOCAL_SEASON:
            group, state = {}, {}
            for i in range(365):
                a = visit(kind, T + i * DAY, 1.1 if i % 2 else .9, ["", "", "young", "old"][i % 4])
                entry = e.meeting_entry(a, group, state)
                e.remember_meeting(a, state, entry)
            self.assertEqual(len(state["individuals"]), 2)
            self.assertEqual(sum(v["count"] for v in state["individuals"].values()), 183)
            a, b = visit(kind), visit(kind, T + 400 * DAY)
            self.assertNotEqual(a["id"], b["id"])
            self.assertEqual(a["individual"], b["individual"])
            self.assertEqual(a["variant"], b["variant"])
            self.assertEqual(e.likes_of(a), e.likes_of(b))
            self.assertEqual(e.active(a, group), e.active(b, group))
            self.assertIs(e.meeting_entry({"kind": kind}, group, state), group)
            passing = visit(kind, size=1)
            self.assertEqual(passing["individual"], passing["id"])
            self.assertEqual(e.meeting_entry(passing, group, state), {})

    def test_what_he_knows_of_the_kind(self):
        own = {"count": 1, "note": "Mine", "tells": ["bobs"], "worked": ["a bead."], "failed": ["a shout"]}
        group = {"name": "Bird", "count": 3, "note": "Theirs.", "tells": ["bobs", "clicks"], "worked": ["a shard.", "a bead."],
                 "failed": ["a shout"]}
        theirs = ("You have seen its kind before ({}). Your latest note on another of them: Theirs. You've noticed of "
                  "the kind: {}. What has worked with others: {}.")
        self.assertEqual(e.knowledge({}, group=group), "You call this kind Bird. You don't recognise this particular one. "
                         + theirs.format("3 times", "bobs; clicks", "a shard; a bead") + " What hasn't worked with others: a shout.")
        self.assertEqual(e.knowledge(own, group=group), "You call this kind Bird. You recognise this particular one. "
                         + e.knowledge(own) + " " + theirs.format("3 times", "clicks", "a shard"))      # its own part once, as its own
        self.assertEqual(e.knowledge(None, group=group), "You call this kind Bird. You have seen this kind before (3 times). Your latest "
                         "note on one of them: Theirs. You've noticed of the kind: bobs; clicks. What has worked with them: a shard; "
                         "a bead. What hasn't worked with them: a shout.")
        alone = {**own, "name": "Bird"}                        # only ever this one: nothing is said of others
        self.assertNotIn("others", e.knowledge(own, group=alone))
        for entry in ({}, None):                               # never seen: as for any other being
            self.assertEqual(e.knowledge(entry, group={}), "You have never seen anything like it.")
        self.assertEqual(e.knowledge(group), e.knowledge(group, group=group))                       # older visits as before
        a = visit("glassbeak", size=1)
        a["variant"]["mark"] = "scarred"
        for best, shown in (({"kinds": {}}, False), ({"kinds": {"glassbeak": group}}, True)):
            self.assertEqual("old scar" in e.scene(a, {}, 0, "here", [], best), shown)

    def test_ordinary_distribution_and_first_visit(self):
        state = {"appearances": []}
        rng = random.Random(21)
        for kind in c.LOCAL_SEASON:
            locals_seen, passing = {}, set()
            for i in range(365):
                now = T + i * DAY
                a = c._appearance(kind, now.date(), now, rng, state)
                self.assertNotEqual(a["drive"], "something it saw last time")
                if c.resident(a):
                    self.assertEqual(locals_seen.setdefault(a["individual"], a["variant"]), a["variant"])
                else:
                    passing.add(a["variant"]["age"])
                    self.assertEqual(a["id"], a["individual"])
            self.assertEqual(len(locals_seen), 2)
            self.assertEqual(passing, {"young", "", "old"})

    def test_individual_learning_and_loss(self):
        a, b = visit("glassbeak"), visit("glassbeak", T + DAY, 1.1)
        group = {"count": 5, "wise": {"main": {"level": .85, "at": c._iso(T)}}}
        state = {}
        keep = {"objects": [{"name": "Bead", "made": i} for i in range(10)]}
        needs, body = {"rest": 60, "warmth": 60, "spirit": 60}, {"injuries": []}

        def act(who, choice="drive_off", how="clap", seed=1):
            entry = e.meeting_entry(who, group, state)
            ctx = dict(entry=entry, group=group, keep=keep, needs=needs, body=body, now=T, step=1)
            out = e.resolve(who, choice, how, ctx, random.Random(seed))
            e.apply(out, who, needs, body, keep, entry, how, T)
            e.remember_meeting(who, state, entry)
            return out

        self.assertEqual(act(a)["strength"], 1)
        entry = e.meeting_entry(a, group, state)
        self.assertAlmostEqual(e.wariness(entry, "main", T + 90 * DAY), .15)
        self.assertEqual(e.meeting_entry(b, group, state), {})
        self.assertEqual(act(b, how="whistle")["used"], "deep0")
        for days, prepared in [(30, True), (365, False)]:
            back = visit("glassbeak", T + days * DAY)
            minds.settle_in(back, {"approach": "cunning"}, entry)
            self.assertEqual("avoid" in back, prepared)
        out = act(a, how="step aside", seed=5)
        self.assertEqual(out["result"], "bad")
        self.assertIn(out["taken_object"]["made"], range(1, 9))
        self.assertEqual(keep["lost"][0]["made"], out["taken_object"]["made"])
        self.assertEqual(keep["lost"][0]["taken_by"], a["individual"])
        self.assertFalse(act(b, seed=3)["returned"])
        keep["lost"].insert(0, {"by": "brood", "name": "Bead"})
        self.assertTrue(act(a, seed=3)["returned"])
        self.assertEqual(keep["objects"][-1], out["taken_object"])
        self.assertEqual(keep["lost"], [{"by": "brood", "name": "Bead"}])
        keep["lost"].append({"name": "Shard", "by": "glassbeak"})
        self.assertEqual(act(b, seed=3)["returned"]["name"], "Shard")


class Meetings(OfflineWorld):
    def setUp(self):
        super().setUp()
        os.environ["KNIGHT_CREATURES"] = "on"

    def schedule(self, *items):
        today = c._keeper_day(Clock.at)
        state = c.load(self.world)
        state.update(planned=[today.isoformat(), (today + DAY).isoformat()], appearances=items)
        k.save("creatures.json", state)

    def test_overlap_and_retry(self):
        a, b = visit("glassbeak", Clock.at), visit("bellcrab", Clock.at)
        b["second"] = True
        c.link_pair({}, a, b, random.Random(7))
        self.schedule(a, b)
        with patch.object(e, "remember_meeting", side_effect=k.LLMError("interrupted")):
            self.wake()
        self.assertFalse(k.read_lines("encounters.jsonl"))
        self.assertFalse(c.load_bestiary(self.world)["kinds"])
        self.wake()
        self.wake()
        self.assertIsNone(e.due(self.world))
        rows = k.read_lines("encounters.jsonl")
        self.assertEqual([r["individual"] for r in rows], [a["individual"], b["individual"]])
        self.assertTrue(all("with" in r for r in rows))
        for _ in range(2):
            c.update(self.world, {}, Clock.at + dt.timedelta(hours=2))
        for x in (a, b):
            group = c.load_bestiary(self.world)["kinds"][x["kind"]]
            self.assertEqual(group["count"], 1)
            self.assertNotIn("individuals", group)
            self.assertEqual(e.meeting_entry(x, group, c.load(self.world))["count"], 1)
        self.assertNotIn("individual", json.dumps(c.export(self.world, Clock.at)))

    def test_his_note_recalls_what_it_did_first(self):
        """Keeper, 12-27: without it he guessed where the bird had settled ("on the bench", when it was on the lintel)."""
        seen = "It perches on the high lintel."
        for kind, wait, says in (("glassbeak", 0, ""), ("glassbeak", 10, ""), ("golem", 0, "Stone remembers."), ("golem", 0, None)):
            with self.subTest(kind=kind, wait=wait, says=says):
                a = visit(kind, Clock.at + dt.timedelta(minutes=wait))
                k.save("creatures.json", {"appearances": [a]})
                mind = None if says is None else dict(why="shiny things", approach="careful", doing=seen, says=says)
                brain = Script()
                with patch.object(minds, "arrive", return_value=mind):
                    k.Knight(brain, "short").encounter(a)
                note = brain.prompts["encounter_after"][-1]["content"]
                told = f'{seen} It says: "{says}"' if says else seen
                self.assertEqual(note.count(told), int(mind is not None))     # once, in the words he saw
                self.assertEqual(note.count(seen), int(mind is not None))
                if mind:
                    self.assertLess(note.index(told), note.index("- You chose to"))
                Clock.at += dt.timedelta(hours=3)

    def test_the_log_keeps_the_age_he_was_told(self):
        for age, wait in (("young", 0), ("old", 0), ("", 0), ("old", 10)):     # (the last begins at its signs)
            with self.subTest(age=age, wait=wait):
                a = visit("glassbeak", Clock.at + dt.timedelta(minutes=wait), age=age)
                k.save("creatures.json", {"appearances": [a]})
                brain = Script()
                with patch.object(minds, "arrive", return_value=None):
                    k.Knight(brain, "short").encounter(a)
                row = k.read_lines("encounters.jsonl")[-1]
                self.assertEqual(row.get("age"), age or None)
                Clock.at += dt.timedelta(hours=3)

    def test_the_log_keeps_the_mood_it_came_in(self):
        for kind, form, kept in (("jester", "hostile", "hostile"), ("jester", "cheeky", "cheeky"), ("glassbeak", "", None)):
            with self.subTest(kind=kind, form=form):
                a = visit(kind, Clock.at)
                if form:
                    a["variant"]["kind"], a["nature"] = form, c.KINDS[kind]["form_natures"][form]
                k.save("creatures.json", {"appearances": [a]})
                with patch.object(minds, "arrive", return_value=None):
                    k.Knight(Script(), "short").encounter(a)
                self.assertEqual(k.read_lines("encounters.jsonl")[-1].get("mood"), kept)
                Clock.at += dt.timedelta(hours=3)

    def test_sleep_glimpse_and_weather_change(self):
        a = visit("axolotl", Clock.at - dt.timedelta(hours=2))
        b = visit("glassbeak", Clock.at - dt.timedelta(hours=3))
        self.schedule(a, b)
        def settle(state, step, now):
            e.settle_ended(state, lambda t: t == c._parse(a["start"]), now, step)
        for sky in ("rain", "clear"):
            c.update(self.world, {"periods": [{"kind": sky}]}, Clock.at, before_witness=settle)
        kinds = c.load_bestiary(self.world)["kinds"]
        self.assertNotIn("axolotl", kinds)
        self.assertEqual(kinds["glassbeak"]["count"], 1)
        self.assertNotIn("individuals", c.load(self.world))
        self.assertFalse(k.read_lines("encounters.jsonl"))

    def test_help_at_signs_is_not_a_meeting(self):
        a = visit("basilisk", Clock.at + dt.timedelta(minutes=10))
        self.schedule(a)
        help_ = {"count": k.visits.HELP_FULL, "names": [], "unnamed": k.visits.HELP_FULL}
        with patch.object(k, "visitor_help", return_value=help_):
            self.assertEqual(k.drive_offs(), 1)
            self.assertEqual(k.drive_offs(), 0)
        self.assertNotIn("individual", k.read_lines("encounters.jsonl")[0])
        self.assertNotIn("individuals", c.load(self.world))
        self.assertFalse(minds.history(self.world, a["kind"], Clock.at, individual=a["individual"]))

    def test_legacy_record_and_real_arrival_prompt(self):
        a = visit("glassbeak", Clock.at)
        old = {"kind": "glassbeak", "time": k.iso(Clock.at - 100 * DAY), "id": "anonymous",
               "steps": [{"choice": "offer", "how": "a copper bead"}]}
        k.append_line("encounters.jsonl", old)
        k.append_line("encounters.jsonl", dict(old, id="signs", individual=a["individual"],
                                              steps=[{"signs": True, "choice": "prepare"}]))
        brain = Script()
        minds.arrive(brain, a, self.world, "Morning.", Clock.at)
        prompt = brain.prompts["being_arrive"][-1]["content"]
        self.assertIn("never met", prompt)
        self.assertNotIn("copper bead", prompt)
        k.append_line("encounters.jsonl", dict(old, id="direct", individual=a["individual"]))
        minds.arrive(brain, a, self.world, "Morning.", Clock.at)
        prompt = brain.prompts["being_arrive"][-1]["content"]
        self.assertIn("you remember", prompt)
        self.assertEqual(prompt.count("copper bead"), 1)
        self.assertNotIn(a["individual"], prompt)

    def test_last_time_comes_from_its_own_record(self):
        a = visit("glassbeak", Clock.at)
        def row(*steps, who=a["individual"], **more):
            return {"individual": who, "steps": list(steps), **more}
        def step(choice, result="neutral", **more):
            return {"choice": choice, "result": result, **more}
        gift = {"gift": "a bright pebble, left as if in payment"}
        theft = step("watch", "bad", loss={"name": "Blue Lamp", "by": "glassbeak"})
        gave, left = "another gift like the one he gave it last time", "what he offered it last time"
        pebble, stole = "to see whether he still has the bright pebble it left him last time", "more like Blue Lamp, which it took last time"
        watched = "to see whether he does more than watch this time"
        for made, reasons in [
                (row(step("offer", "good", **gift)), [pebble, gave]), (row(step("offer")), [left]),
                (row(step("offer", "good"), step("offer")), [gave]),
                (row(theft), [stole, watched]), (row(step("watch"), step("offer")), [left]),
                (row(step("drive_off", "good")), ["to try again, more carefully, after he drove it off last time"]),
                (row(step("drive_off", "bad")), ["to see whether he tries to drive it off again"]),
                (row(step("hide")), ["a look inside, since he shut himself in last time"]), (row(step("hide"), where="lake"),
                    ["to see where he lives, after meeting him at the lake last time"]),
                (row(step("speak")), ["to hear him speak to it again"]), (row(step("approach")), ["to see whether he comes closer to it again"]),
                (row(step("leave")), ["to see whether he takes any notice of it this time"]),
                (row(dict(step("offer", "good"), fallback="invalid")), [watched]), (row(step("prepare", signs=True)), []), ({}, [])]:
            self.assertEqual(e.last_reasons(made), reasons)
        self.assertEqual(e.last_reasons(row(step("speak"), where="forest"), "forest"), ["to hear him speak to it again"])
        def why(*rows, **more):
            b = dict(a, drive=c.LAST_TIME, **more)
            e.recall_reason(b, rows)
            return b["drive"]
        speak = "to hear him speak to it again"
        self.assertEqual(why(row(step("offer")), row(step("speak"))), speak)            # the last meeting, not an older one
        self.assertEqual(why(row(step("speak")), row(step("watch", signs=True))), speak)       # signs are not a meeting
        self.assertEqual(why(row(step("speak")), row(theft, who="glassbeak-large")), speak)    # nor is another bird's
        self.assertEqual(why(), "shiny things")
        both = row(step("offer", "good", **gift))
        self.assertEqual({why(both, id=f"v{i}") for i in range(30)}, {pebble, gave})
        self.assertEqual(len({why(both) for _ in range(9)}), 1)                          # a retried visit keeps its reason
        for other in (dict(a, drive="shiny things"), {"kind": "glassbeak", "drive": c.LAST_TIME}):  # older visits as before
            kept = other["drive"]
            e.recall_reason(other, [row(theft)])
            self.assertEqual(other["drive"], kept)

    def test_history_tells_its_own_side(self):
        a = visit("glassbeak", Clock.at)
        steps = [{"signs": True, "choice": "watch", "how": "unseen"},
                 {"choice": "offer", "how": "a copper bead", "result": "good", "gift": "a bright pebble, left as if in payment",
                  "did": "It takes the bead and flies off."},
                 {"choice": "watch", "how": "still", "result": "bad", "loss": {"name": "Blue Lamp", "by": "glassbeak"}, "did": "x" * 400}]
        old = {"kind": "glassbeak", "time": k.iso(Clock.at - 40 * DAY), "id": "before", "steps": steps}
        k.append_line("encounters.jsonl", dict(old, individual=a["individual"]))
        mine, = minds.history(self.world, "glassbeak", Clock.at, individual=a["individual"])
        for told in ("his way and you accepted what he offered and you left him a bright pebble [what you did: It takes the bead and flies off.]",
                     "your way and you made off with Blue Lamp [what you did: x"):
            self.assertIn(told, mine)
        self.assertLess(len(mine), 700)
        self.assertNotIn("unseen", mine)
        k.append_line("encounters.jsonl", old)                   # a kind's shared past reads as it did
        shared, = minds.history(self.world, "glassbeak", Clock.at)
        self.assertNotIn("what you did", shared)
        self.assertNotIn("you left him", shared)

    def test_last_time_in_a_real_meeting(self):
        a = visit("glassbeak", Clock.at)
        k.append_line("encounters.jsonl", {"kind": "glassbeak", "time": k.iso(Clock.at - 40 * DAY), "id": "before",
                                           "individual": a["individual"],
                                           "steps": [{"choice": "offer", "how": "a copper bead", "result": "good"}]})
        a["drive"] = c.LAST_TIME
        # Its partner's reason is filled in too, before either of them reacts.
        b = visit("bellcrab", Clock.at)
        b["second"] = True
        c.link_pair({}, a, b, random.Random(7))
        self.schedule(a, b)
        said = []
        original = Script.chat
        def listen(brain, messages, **kw):
            said.append(messages[-1]["content"])
            return original(brain, messages, **kw)
        with patch.object(Script, "chat", listen):
            self.wake()
        row = next(r for r in k.read_lines("encounters.jsonl") if r["id"] == a["id"])
        self.assertTrue(any(s.get("did") and s["did"] in s["happened"] for s in row["steps"]))
        arrive = [t for t in said if t.startswith("TASK: being_arrive")][0]
        self.assertIn("This time you came for: another gift like the one he gave it last time.", arrive)
        self.assertIn(minds.ONLY_THIS.strip(), arrive)
        self.assertFalse([t for t in said if c.LAST_TIME in t])

    def test_long_absence_and_lookalike(self):
        original = Script.chat
        prompts = []
        def say(brain, messages, **kw):
            text = messages[-1]["content"]
            if text.startswith("TASK: encounter_after"):
                return json.dumps({"name": "Bird", "note": "Red thread", "theory": "A nest", "report": "A rumour"})
            if text.startswith("TASK: encounter"):
                prompts.append(text)
                return json.dumps({"choice": "watch", "how": "I sit by the blue bucket."})
            return original(brain, messages, **kw)
        a = visit("glassbeak", Clock.at)
        self.schedule(a)
        with patch.object(Script, "chat", say):
            self.wake()
        Clock.at += 365 * DAY
        b = visit("glassbeak", Clock.at, size=1.1)
        b["variant"] = a["variant"].copy()  # Looks alike, different individual.
        self.assertIn("small adult", e.scene(b, {}, 0, "here", []))
        self.schedule(b)
        self.assertFalse(minds.history(self.world, b["kind"], Clock.at, individual=b["individual"]))
        met = []
        def listen(brain, messages, **kw):
            if messages[-1]["content"].startswith("TASK: encounter\n"):
                met.append(messages[-1]["content"])
            return original(brain, messages, **kw)
        with patch.object(Script, "chat", listen):
            brain = self.wake()
        # What the first taught him of the kind comes back, always as another's. His record of this one starts clean.
        text = met[0]
        for told in ("You call this kind Bird. You don't recognise this particular one.",
                     "Your latest note on another of them: Red thread.", "Your guess about others of its kind (2026", "A nest",
                     "A report about others of its kind (2026", "A rumour"):
            self.assertIn(told, text)
        for wrong in ("You recognise", "Your own note on it", "Your earlier guess", "An earlier report"):
            self.assertNotIn(wrong, text)
        for private in ("Red thread", "A nest", "A rumour", "blue bucket"):
            self.assertNotIn(private, brain.prompts["encounter_after"][-1]["content"])
        Clock.at += 31 * DAY
        back = visit("glassbeak", Clock.at + dt.timedelta(minutes=10))
        self.schedule(back)
        prompts.clear()
        with patch.object(Script, "chat", say):
            self.wake()
        for one in ("recognise", "another", "others", "Your own note on it", "Your earlier guess", "Red thread"):   # its signs: only the kind
            self.assertNotIn(one, prompts[0])
        self.assertIn("You call this kind", prompts[0])
        for detail in ("recognise", "Red thread", "A nest", "A rumour"):
            self.assertIn(detail, prompts[1])
        self.assertNotIn(back["individual"], prompts[1])
        history = minds.history(self.world, a["kind"], Clock.at, individual=a["individual"])
        self.assertEqual(len(history), 2)
        self.assertTrue(all("blue bucket" in h for h in history))


if __name__ == "__main__":
    unittest.main()
