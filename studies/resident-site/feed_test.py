"""python -X utf8 studies/resident-site/feed_test.py : what the page is told, from made-up records."""
import json
import tempfile
import unittest
from pathlib import Path

import feed

A, B, C = [["fire", "sit", 20]], [["lake", "sit", 30], ["hills", "gaze", 30]], [["road", "pace", 20]]


def lived(since, time, plan):
    return {"time": time, "kind": "lived", "since": since, "plan": plan}


class Feed(unittest.TestCase):
    def test_the_plans_before_oldest_first_each_from_its_own_beginning(self):
        got = feed.earlier([lived("01", "02", A), {"time": "02", "kind": "did", "activity": "fish"}, lived("03", "04", B), lived("04", "05", B),
                            {"time": "05", "kind": "did", "activity": "read"}, lived("06", "07", C), lived("08", "09", A)], "07")
        self.assertEqual([p["start"] for p in got], ["01", "03", "06"])
        self.assertEqual([s["fishing"] for s in got[1]["steps"]], [True, False])
        self.assertEqual(got[2]["steps"], [{"place": "road", "action": "pace", "minutes": 20, "fishing": False}])

    def test_two_wakings_with_the_same_plan_are_two_plans(self):
        got = feed.earlier([lived("01", "02", A), {"time": "02", "kind": "did"}, lived("03", "04", A)], "05")
        self.assertEqual([p["start"] for p in got], ["01", "03"])

    def test_a_record_that_makes_no_sense_cuts_the_story_there(self):
        self.assertEqual([p["start"] for p in feed.earlier([lived("01", "02", A), lived("02", "03", "x"), lived("03", "04", C)], "05")], ["03"])
        self.assertEqual(feed.earlier([{"time": 5}, {"kind": "lived"}], "05"), [])

    def test_a_spoiled_diary_line_costs_only_itself_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as t:
            world = Path(t) / "life" / "world"
            world.mkdir(parents=True)
            (Path(t) / "now.js").write_text('window.NOW={"name":"T","plan":{"start":"05","steps":[]}};\n', encoding="utf-8")
            (world / "diary.jsonl").write_text('{"time":"1","text":"a"}\n{"time":\n7\n{"time":"2","text":"b"}\n', encoding="utf-8")
            (world / "evidence.jsonl").write_text(json.dumps(lived("01", "02", A)) + "\n", encoding="utf-8")
            before = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in Path(t).rglob("*") if p.is_file()}
            told = feed.told(t)
            self.assertEqual([e["text"] for e in told["diary"]], ["b", "a"])
            self.assertEqual(told["earlier"][0]["start"], "01")
            self.assertEqual(before, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in Path(t).rglob("*") if p.is_file()})
            (world / "diary.jsonl").write_bytes(b"\xff\xfe\x00")
            self.assertIsNone(feed.told(t)["diary"])

    def test_evidence_that_cannot_be_read_leaves_the_plans_it_told_before(self):
        with tempfile.TemporaryDirectory() as t:
            world = Path(t) / "life" / "world"
            world.mkdir(parents=True)
            now, evidence = Path(t) / "now.js", world / "evidence.jsonl"
            plan = {"start": "03", "steps": [{"place": "lake", "action": "sit", "minutes": 30, "note": "n", "thoughts": ["x"], "fishing": True}]}
            now.write_text("window.NOW=" + json.dumps({"name": "T", "plan": plan}) + ";\n", encoding="utf-8")
            evidence.write_text(json.dumps(lived("01", "03", A)) + "\n", encoding="utf-8")
            told = feed.told(t)
            evidence.unlink()
            self.assertEqual(feed.told(t, told)["earlier"], told["earlier"])
            now.write_text("window.NOW=" + json.dumps({"name": "T", "plan": {"start": "05", "steps": []}}) + ";\n", encoding="utf-8")
            for told in (feed.told(t, told), feed.told(t, feed.told(t, told))):           # (and once more, from what that gave)
                self.assertEqual([p["start"] for p in told["earlier"]], ["01", "03"])
            self.assertEqual(told["earlier"][1]["steps"], [{"place": "lake", "action": "sit", "minutes": 30, "fishing": True}])
            self.assertEqual(feed.told(t)["earlier"], [])

    def test_a_spoiled_plan_told_before_never_stops_the_next(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "life" / "world").mkdir(parents=True)                               # (no evidence to read, all along)
            now = Path(t) / "now.js"

            def tell(start, steps, before):
                now.write_text("window.NOW=" + json.dumps({"name": "T", "plan": {"start": start, "steps": steps}}) + ";\n", encoding="utf-8")
                return feed.told(t, before)
            good = {"place": "lake", "action": "sit", "minutes": 30}
            for bad in ([None], "x", [5], [{}], [{**good, "minutes": "5"}], [{**good, "minutes": -5}], [{**good, "minutes": True}], [{**good, "place": None}], [good, None]):
                first = tell("03", [good], None)
                told = tell("07", [good], tell("05", bad, first))
                self.assertEqual([p["start"] for p in told["earlier"]], ["03"], bad)
                self.assertEqual([p["start"] for p in tell("09", [good], told)["earlier"]], ["03", "07"], bad)
            for before in ([], "x", {"plan": 5}, {"plan": {"start": "03", "steps": [good]}, "earlier": "x"}, {"earlier": [None, 5, {"start": 5}]}):
                tell("07", [good], before)

    def test_evidence_with_no_line_that_can_be_read_is_no_evidence(self):
        with tempfile.TemporaryDirectory() as t:
            world = Path(t) / "life" / "world"
            world.mkdir(parents=True)
            (Path(t) / "now.js").write_text('window.NOW={"name":"T","plan":{"start":"09","steps":[]}};\n', encoding="utf-8")
            (world / "evidence.jsonl").write_text("".join(json.dumps(lived(a, b, p)) + "\n" for a, b, p in (("01", "02", A), ("03", "04", B), ("05", "06", C))), encoding="utf-8")
            told = feed.told(t)
            self.assertEqual(len(told["earlier"]), 3)
            for text in ('{"time":\n7\nnull\n', ""):
                (world / "evidence.jsonl").write_text(text, encoding="utf-8")
                self.assertEqual(feed.told(t, told)["earlier"], told["earlier"])

    def test_an_earlier_plan_the_page_would_refuse_cuts_the_story_there(self):
        self.assertEqual([p["start"] for p in feed.earlier([lived("01", "02", A), lived("02", "03", [["lake", "sit", 0]]), lived("03", "04", C)], "05")], ["03"])


if __name__ == "__main__":
    unittest.main()
