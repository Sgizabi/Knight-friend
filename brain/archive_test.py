"""Isolated public archive regression and one-year sizing check."""
import copy
import datetime as dt
import json
import tempfile
import time
import unittest
from pathlib import Path

import chronicle as c
import home

START = dt.datetime(2025, 1, 1, 8, tzinfo=c.UTC)
NOW = START + dt.timedelta(days=365)
IDENTITY = {"born": START.isoformat()}


def stamp(day, hour=0):
    return (START + dt.timedelta(days=day, hours=hour)).isoformat()


def snapshot(day, buildings):
    return dict(identity=IDENTITY, exported=stamp(day, 12), keep=dict(
        buildings=buildings, objects=[dict(name="Carved pine", made=stamp(day), about="Cut from a fallen bough.",
                                           impression="PRIVATE"), dict(name="PRIVATE", made=stamp(day), held=True)]),
                gate=[{"text": "PRIVATE"}], visits={"name": "PRIVATE"})


def year():
    """Twelve exports a day, an eight-day hole, two works a day, plans that change."""
    exports = []
    for day in range(365):
        if 90 <= day < 98:
            continue
        plan = [] if day < 2 else [dict(plot=2, name="The wood store", finished=stamp(5) if day >= 5 else None)]
        state = snapshot(day, plan)
        state["keep"]["objects"].append(dict(name="Hinged box", made=stamp(day, 1), about="A small brass clasp."))
        exports.extend([state] * 12)
    return exports[::-1]


class ArchiveTest(unittest.TestCase):
    def test_year(self):
        states = year()
        before = copy.deepcopy(states)
        start = time.perf_counter()
        saved = c.index_exports(states)
        data = c.encode(saved)
        after = time.perf_counter()
        entries = c.timeline(NOW, IDENTITY, [], [], [], [], json.loads(data))
        leaves = home.journal_pages(entries)
        html = home.journal_page(leaves[0][1], 1, len(leaves))
        end = time.perf_counter()
        print(f"Year import {after-start:.3f}s, read through first page {end-after:.3f}s, "
              f"index {len(data.encode())} bytes, first page {len(html.encode())} bytes")
        self.assertEqual(states, before)
        self.assertNotIn("PRIVATE", data + html)
        self.assertEqual(len(entries), 357 * 2 + 3 + 1 + 1)
        self.assertEqual(entries[0].label, "Awakening")
        self.assertEqual(entries, sorted(set(entries)))
        self.assertFalse(any(90 <= (e.stamp - START).days < 98 for e in entries))
        self.assertEqual([e.stamp for e in entries if e.label == "Building completed"], [c.moment(stamp(5))])
        self.assertEqual(sorted(e for _, page in leaves for moment in page for e in moment), entries)
        self.assertEqual(sum(len(page) for _, page in leaves), 357 + 5)   # (two crafts a day share one place)
        self.assertEqual(html.count("<article>"), 12)
        self.assertLess(len(html.encode()), 50000)
        self.assertEqual(saved, c.index_exports(states[::-1]))
        self.assertEqual(saved, c.index_exports([states[0]], saved))

    def test_public_only(self):
        piece = dict(title="<ink>", text="<script>bad()</script>", time=stamp(1))
        private = [dict(piece, title="PRIVATE", **flag) for flag in (
            {"private": True}, {"held": True}, {"public": False}, {"visibility": "private"},
            {"kind": "visitor"}, {"from": "someone"}, {"visitor": True}, {"sender": "someone"})]
        book = [("jester-friendly", dict(name="PRIVATE", first=stamp(2), count=0)),
                ("jester-friendly", dict(name="The Fool", first=stamp(2), count=1, note="PRIVATE"))]
        work = dict(title="Winding stair", slug="stairs", started=stamp(3), updated=stamp(4), next="PRIVATE")
        gallery = [dict(file="gallery/oak.svg", title="Oak", time=stamp(6), subject="PRIVATE")]
        entries = c.timeline(NOW, IDENTITY, book, [work, work], private + [piece, piece], gallery, {})
        html = home.journal_page(home.journal_moments(entries), 1, 1)
        self.assertNotIn("PRIVATE", html)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;ink&gt;", html)
        self.assertEqual([e.label for e in entries], ["Awakening", "Writing", "First recorded visit",
                                                      "Workshop · begun", "Workshop · latest version", "Drawing"])

    def test_dates(self):
        times = [stamp(-1), "nonsense", None, "2025-01-02", stamp(367), stamp(1), "2025-01-02T03:00:00-05:00"]
        items = [dict(time=t, title="Oak", text="Leaves") for t in times]
        entries = c.timeline(NOW, IDENTITY, [], [], items, [], {})
        self.assertEqual(len(entries), 2)
        self.assertEqual(c.timeline(NOW, {}, [], [], [], [], {}), [])
        late = c.timeline(NOW, {}, [], [], [dict(time=stamp(1, -5), title="Ink", text="Blue")], [], {})
        self.assertIn("January 1, 2025", home.journal_page([late], 1, 1))

    def test_days_crafts(self):
        def craft(day, hour, name, text=""):
            return c.Entry(c.moment(stamp(day, hour)), "Works", "Craft", name, text)

        one, other = craft(1, 0, "Oak spoon"), craft(3, 0, "Late night peg")
        visit = c.Entry(c.moment(stamp(2, 3)), "Bestiary", "First recorded visit", "The Fool")
        three = [craft(2, 2, "<b>Peg</b>", "Whittled & smoothed"), craft(2, 4, "Peg"), craft(2, 20, "Peg", "From pine")]
        entries = sorted([one, visit, *three, other])
        moments = home.journal_moments(entries)
        # 20 hours past START is 04:00 UTC the next day: still the same day by the keep's clock
        self.assertEqual(moments, [[one], three, [visit], [other]])
        html = home.journal_page(moments, 1, 1)
        self.assertIn("Made 3 things", html)
        self.assertNotIn("Made 1 thing", html)
        self.assertEqual(html.count("<li>"), 3)
        self.assertEqual(html.count("<article>"), 4)
        for shown in ("<time>05:00</time>", "<time>07:00</time>", "<time>23:00</time>", "to 23:00",
                      "&lt;b&gt;Peg&lt;/b&gt;", "Whittled &amp; smoothed", "From pine"):
            self.assertIn(shown, html)
        self.assertNotIn("<b>Peg", html)
        # another craft joins its own day, so nothing already on a leaf moves
        for extra in (craft(1, 5, "Oak bowl"), craft(2, 6, "Oak lid")):
            after = home.journal_moments(sorted([*entries, extra]))
            self.assertEqual([m[0] for m in after], [m[0] for m in moments])

    def test_building_names(self):
        html = home.survey(((0, "the forge", stamp(1)), (3, "<bath>", "")))
        self.assertIn("<li>The forge · built</li>", html)
        self.assertIn("<li>&lt;bath&gt; · under construction</li>", html)
        self.assertNotIn("Plot 0", html)

    def test_no_guessed_map(self):
        b = dict(plot=2, name="The workshop", finished=None)
        invalid = [None, [b, b], [dict(b, plot=True)], [dict(b, finished=stamp(99))], [dict(b, private=True)]]
        saved = c.index_exports([snapshot(i, plan) for i, plan in enumerate(invalid)])
        self.assertEqual(saved["maps"], [])
        saved = c.index_exports([snapshot(5, [b]), snapshot(7, []), snapshot(9, [b])], saved)
        self.assertEqual(len(saved["maps"]), 3)
        self.assertEqual(saved["maps"][1][1], [])
        self.assertEqual(c.timeline(NOW, {"born": stamp(2)}, [], [], [], [], saved)[0].label, "Awakening")
        self.assertEqual(len(c.timeline(NOW, {"born": stamp(2)}, [], [], [], [], saved)), 1)

    def test_future_survey(self):
        future = c.index_exports([snapshot(366, [dict(plot=1, name="The workshop", finished=stamp(2))])])
        self.assertEqual([e.label for e in c.timeline(NOW, IDENTITY, [], [], [], [], future)], ["Awakening"])

    def test_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old, docs = root / "docs/data/archive.json", root / "batch/docs"
            target = docs / "data/archive.json"
            old.parent.mkdir(parents=True)
            target.parent.mkdir(parents=True)
            (target.parent / "state.json").write_text(json.dumps(snapshot(1, [])))
            c.update_index(root, docs)
            self.assertTrue(c.valid_index(json.loads(target.read_text())))
            target.replace(old)
            c.update_index(root, docs)
            self.assertFalse(target.exists())
            old.write_text('{"objects": ["PRIVATE"]}')
            c.update_index(root, docs)
            self.assertFalse(target.exists())
            self.assertEqual(old.read_text(), '{"objects": ["PRIVATE"]}')
            old.write_text("[" * 30000 + "]" * 30000)
            self.assertEqual(c.read_index(old), {})
            c.update_index(root, docs)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
