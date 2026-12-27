"""Isolated settlement, weather, attribution and recovery checks. No network or model."""
import datetime as dt
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import animals
import creatures as c
import encounters
import wake_store
import weather


DAY = dt.timedelta(days=1)
NOW = dt.datetime(2026, 1, 1, 17, tzinfo=dt.timezone.utc)  # noon at the keep


def visit(kind, end=NOW, **extra):
    return dict(id=f"{kind}-{end.timestamp()}", kind=kind, start=c._iso(end - dt.timedelta(hours=1)),
                end=c._iso(end), **extra)


def settled():
    return {"arcs": {key: {"stage": 3, "place": {"since": c._iso(NOW - 100 * DAY)}}
                     for key in c.GARDENS}, "appearances": []}


def save(world, data):
    (world / "creatures.json").write_text(json.dumps(data), encoding="utf8")


def sleep(state, seeing, now):
    return encounters.settle_ended(state, lambda _: True, now, seeing)


class SettlementTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.world = Path(tmp.name) / "world"
        self.world.mkdir()
        flags = patch.dict(os.environ, KNIGHT_CREATURES="on", KNIGHT_ALL_BEINGS="off")
        flags.start()
        self.addCleanup(flags.stop)

    def traces(self, now):
        return {t["kind"]: t for t in c.export(self.world, now)["traces"]}

    def test_old_save_no_retroactive_harvest_or_tracks(self):
        state = settled()
        state["appearances"] = [visit("tidekin3", witnessed=False), visit("burrow2", witnessed=True)]
        c.tend_places(state, NOW)
        c.witness(state, {"points": 0}, NOW)
        save(self.world, state)
        self.assertEqual(set(self.traces(NOW)), {"village", "hollow"})
        self.assertNotIn("tracks", state)
        self.assertNotIn("work", state["arcs"]["burrow"]["place"])
        self.assertIn("shell-lights", c.places_line(self.world, NOW))
        self.assertEqual(c.load(self.world)["arcs"], state["arcs"])

    def test_construction_weather_and_rotation(self):
        state = {"arcs": {key: {"stage": 3} for key in c.GARDENS}}
        c.tend_places(state, NOW)
        c.tend_places(state, NOW + 21 * DAY)
        work = lambda: [arc["place"].get("work", 0) for arc in state["arcs"].values()]
        self.assertEqual(work(), [0, 7])
        for month, sky, expected in [(1, "clear", [1, 1]), (4, "rain", [3, 3]), (7, "clear", [3, 2]),
                                     (10, "rain", [3, 4]), (10, "storm", [0, 0]), (1, "snow", [0, 0])]:
            now = NOW.replace(month=month)
            state = settled()
            c.tend_places(state, now)
            sched = {"periods": [dict(start=c._iso(now + DAY), end=c._iso(now + 2 * DAY), kind=sky)]}
            for t in [now + DAY, now + DAY, now]:
                c.tend_places(state, t, sched)
            self.assertEqual(work(), expected)
        state = settled()
        c.tend_places(state, NOW)
        for day, beds in [(14, [1]), (28, [2, 1]), (42, [3, 2, 1]), (56, [1, 3, 2])]:
            t = NOW + day * DAY
            c.tend_places(state, t)
            save(self.world, state)
            self.assertEqual(self.traces(t)["logbeds"]["beds"], beds)
            self.assertIn("broad caps" if day >= 42 else "small mushrooms", c.places_line(self.world, t))

    def test_sleep_overlap_and_expiry(self):
        state = settled()
        state["appearances"] = [visit("burrow2", regard=-1, arrival="mounds"), visit("tidekin3"), visit("burrow3")]
        best = c.load_bestiary(self.world)
        news = sleep(state, 0, NOW)
        self.assertIn("heading toward the wall", news[0]["text"])
        self.assertTrue(all("slept through" in entry["text"] for entry in news))
        for _ in range(2):
            c.witness(state, best, NOW)
        self.assertEqual(best, {"kinds": {}, "step": 0, "points": 0})
        self.assertEqual(state["tracks"], {"tunnel": 1, "landing": 1})
        for arc in state["arcs"].values():
            self.assertEqual(arc["place"]["work"], 2)
            self.assertNotIn("met", arc)
        save(self.world, state)
        self.assertTrue(self.traces(NOW)["mounds"]["short"])
        self.assertEqual(set(self.traces(NOW + 5 * DAY)), {"village", "hollow", "tunnel", "landing"})
        self.assertNotIn("tracks", c.export(self.world, NOW))

    def test_future_cancelled_and_queue_grace(self):
        state = settled()
        state["appearances"] = [visit("burrow2", NOW + DAY), visit("burrow2", cancelled=True),
                                visit("tidekin3", queued=True), visit("burrow3", witnessed=False)]
        sleep(state, 0, NOW)
        c.witness(state, {"points": 0}, NOW)
        self.assertNotIn("tracks", state)
        then = NOW + dt.timedelta(hours=1)
        sleep(state, 0, then)
        c.witness(state, {"points": 0}, then)
        self.assertEqual(state["tracks"], {"landing": 1})
        self.assertNotIn("work", state["arcs"]["burrow"]["place"])

    def test_same_journeys_have_same_wear_seen_or_unseen(self):
        for slept in (True, False):
            state = settled()
            best = c.load_bestiary(self.world)
            for day in range(5):
                t = NOW + day * DAY
                state["appearances"].append(visit("tidekin3", t, slept=slept))
                c.witness(state, best, t)
                self.assertEqual(state["tracks"]["landing"], min(day + 1, 3))
            self.assertEqual(best["kinds"].get("tidekin3", {}).get("count", 0), 0 if slept else 5)
            self.assertEqual(state["arcs"]["tidekin"]["place"]["work"], 10)

    def test_hollow_refreshes_when_the_beds_or_tools_change(self):
        state = {"arcs": {"burrow": {"stage": 3}}}
        c.tend_places(state, NOW)
        save(self.world, state)
        ids = [self.traces(NOW + 14 * DAY * fraction)["hollow"]["id"]
               for fraction in (0, .2, .34, .4, .6, .8, 1)]
        self.assertEqual(len(set(ids)), 7)

    def test_departure_then_rebuild(self):
        state = settled()
        state["tracks"] = {"landing": 3}
        c.tend_places(state, NOW)
        then = NOW + 90 * DAY
        c.tend_places(state, then)
        c.note_arc(state, "tidekin3", -2, then)
        save(self.world, state)
        self.assertTrue(self.traces(then)["village"]["leaving"])
        self.assertNotIn("reedbeds", self.traces(then))
        c.tend_places(state, then + 2 * DAY)
        self.assertNotIn("place", state["arcs"]["tidekin"])
        c.tend_places(state, then + 61 * DAY)
        save(self.world, state)
        traces = self.traces(then + 61 * DAY)
        self.assertEqual(traces["village"]["grown"], 0)
        self.assertEqual(traces["landing"]["wear"], 3)
        self.assertNotIn("reedbeds", traces)
        self.assertIn("logbeds", traces)

    def test_interruption_and_retry(self):
        state = settled()
        state["planned"] = [c._keeper_day(NOW + i * DAY).isoformat() for i in [0, 1]]
        state["appearances"] = [visit("tidekin3")]
        c.tend_places(state, NOW - DAY)
        w = self.world
        save(w, state)
        for key, obj in [("identity", {"name": "Fixture"}), ("keep", {"objects": [], "repairs": {}}),
                         ("needs", dict(rest=1, spirit=1, warmth=1, inspiration=1))]:
            (w / (key + ".json")).write_text(json.dumps(obj))
        (w / "diary.jsonl").write_text('{"time":"fixture","text":"fixture"}')
        for attempt in (1, 2):
            work = w.parent / str(attempt)
            inbox = wake_store.stage(w.parent, work)
            after = c.update(work / "world", {}, NOW, before_witness=sleep)
            self.assertEqual(after["arcs"]["tidekin"]["place"]["work"], 3)
            self.assertEqual(c.load(w)["arcs"], state["arcs"])
        wake_store.prepare(w.parent, work, inbox)
        self.assertTrue(wake_store.recover(w.parent))
        self.assertFalse(wake_store.recover(w.parent))
        self.assertEqual(c.update(w, {}, NOW, before_witness=sleep), after)
        self.assertEqual(after["tracks"], {"landing": 1})

    def test_year_with_and_without_buildings(self):
        def run(n):
            state = settled()
            keep = {"buildings": [{"plot": i} for i in range(n)]}
            save(self.world, state)
            rows, wildlife = [], set()
            for day in range(366):
                t = NOW + day * DAY
                sched = weather.update(self.world, t)
                wildlife.update(animals.about(sched, t - dt.timedelta(hours=3)))
                state = c.load(self.world)
                state["planned"] = [c._keeper_day(t + i * DAY).isoformat() for i in [0, 1]]
                state["appearances"] += [visit("burrow2", t, arrival="mounds"), visit("tidekin3", t), visit("burrow3", t)]
                save(self.world, state)
                state = c.update(self.world, sched, t, keep=keep, before_witness=sleep)
                self.assertEqual(c.update(self.world, sched, t, keep=keep, before_witness=sleep), state)
                traces = c.export(self.world, t)["traces"]
                self.assertEqual(len(traces), len({tr["id"] for tr in traces}))
                self.assertLessEqual(len(traces), 11)  # four marks, two places, five days of temporary mounds
                self.assertLess(len(json.dumps([state["arcs"], state["tracks"]])), 500)
                rows.append([tr for tr in traces if tr["kind"] != "mounds"])
            self.assertEqual(c.load_bestiary(self.world)["kinds"], {})
            self.assertEqual(len(keep["buildings"]), n)
            self.assertEqual(len(rows[-1]), 6)
            self.assertTrue({"butterflies", "fish", "hares"} <= wildlife)
            return rows

        bare = run(0)
        (self.world / "weather.json").unlink()
        self.assertEqual(run(7), bare)


if __name__ == "__main__":
    unittest.main()
