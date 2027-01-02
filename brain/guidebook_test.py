"""Session 7E, offline. Run with python brain/guidebook_test.py."""
import copy
import datetime as dt
import json
import re
import unittest
from unittest.mock import patch

import creatures
import field_guide as art
import guidebook as g


def stamp(day):
    return (dt.datetime(2026, 1, 1, 2, tzinfo=dt.timezone.utc) + dt.timedelta(days=day)).isoformat()


def event(day, text, **more):
    return dict(time=stamp(day), id=str(day), kind="glassbeak", steps=[dict(choice="watch")],
                individual="glassbeak-large", journal=dict(observation=text, **more))


def pair():
    bird, crab = event(2, "Two taps."), event(3, "It answered.")
    bird.update(shore="answer", with_id="3", with_individual="bellcrab-small", **{"with": "bellcrab"})
    crab.update(kind="bellcrab", individual="bellcrab-small", shore="answer", with_id="2",
                with_individual="glassbeak-large", **{"with": "glassbeak"})
    return bird, crab


needs_pair = unittest.skipUnless(hasattr(creatures, "SHORE"), "waits for the Bell-Crab and Glassbeak pair (7D)")


class Guide(unittest.TestCase):
    def setUp(self):
        self.book = dict(kinds=dict(glassbeak=dict(count=4, name="Heron", first=stamp(1), last=stamp(4)),
                                    bellcrab=dict(count=2, name="Bell", last=stamp(3))))
        self.base = patch.object(art, "BASE", "https://example.test/")
        self.base.start()
        self.addCleanup(self.base.stop)

    def show(self, *rows):
        return g.render(self.book, rows, "Rooken")

    def test_discovery(self):
        self.book = {"kinds": {"reaper": {"name": "secret"}, "measurer": {"count": 1},
                               "glassbeak": {"trace": "secret", "count": 0}}}
        self.assertNotIn("field-", self.show(*pair()))
        self.book["kinds"].update(fog=dict(count=1), bloom=dict(first=stamp(3)), warden=dict(name="Lamp"))
        page = self.show(*pair())
        self.assertEqual(page.count('class="folio"'), 3)
        self.assertEqual(page.count("Only glimpsed so far. They have not met."), 1)   # the fog: a count and nothing more
        self.assertIn("no dated account", page)                                      # the others say more than that
        self.assertIn("fog.webp", page)
        for hidden in ("glassbeak", "bellcrab", "secret", "warden.webp", "bloom.webp", "Two taps."):
            self.assertNotIn(hidden, page)
        self.book["step"] = 2
        self.assertIn("warden.webp", self.show())

    def test_legacy_and_signs(self):
        old = dict(event(1, ""), individual=None, journal=None, note="An old note.", **{"with": "bellcrab"})
        row = event(2, "secret")
        page = self.show(old, dict(row, steps=[dict(signs=True, choice="watch")]), dict(row, slept=True),
                         dict(row, steps=[]), dict(row, seen=False), dict(row, time="bad"), None)
        self.assertIn("An old note.", page)
        self.assertIn("Earlier note", page)
        self.assertNotIn("unconfirmed", page)
        self.assertNotIn("Seen with", page)
        self.assertNotIn("secret", page)

    def test_older_meetings_keep_what_happened(self):
        old = dict(event(1, ""), individual=None, journal=None, note="It took the bead.",
                   steps=[dict(choice="offer", gift="a pebble"), dict(choice="watch", damage="a wall")])
        silent = dict(old, id="9", time=stamp(9), note="")
        plain = dict(old, id="20", time=stamp(20), note="", steps=[dict(choice="watch")])
        self.book["kinds"]["glassbeak"]["note"] = "It took the bead."
        self.book["kinds"]["bellcrab"]["note"] = "It keeps to the shadows."   # a companion's, from the rules
        bird, crab = self.show(old, silent, plain).split('class="folio"')[1:]
        self.assertIn("Rooken’s note", bird)
        self.assertNotIn("Bestiary note", bird)
        self.assertIn("Bestiary note", crab)
        self.assertEqual(bird.count("Gift received · a pebble"), 2)
        self.assertEqual(bird.count("The keep was damaged."), 2)
        self.assertEqual(bird.count('class="meeting"'), 2)

    def test_two_met_in_turn_are_one_visit_each(self):
        self.book = {"kinds": {k: dict(count=1, name=k.title(), first=stamp(1)) for k in ("larva", "watcher")}}
        def row(kind, other, minutes, **more):
            when = dt.datetime.fromisoformat(stamp(1)) + dt.timedelta(minutes=minutes)
            return dict(event(1, f"I saw the {kind}."), id=kind, kind=kind, individual=None,
                        time=when.isoformat(), **({"with": other} if other else {}), **more)
        for first in ("watcher", None):          # the second may not have come yet when he met the first
            for rows in ([row("larva", first, 0), row("watcher", "larva", 30)],
                         [row("watcher", "larva", 30), row("larva", first, 0)]):
                visits = g.histories(art.catalogue(self.book), rows)
                self.assertEqual([len(v) for v in visits.values()], [1, 1])
                page = self.show(*rows)
                self.assertEqual(page.count("Seen with"), 2)
                self.assertEqual(page.count("I saw the"), 2)
                for target in re.findall('value="(meeting-.*?)"', page):
                    self.assertEqual(page.count(f'id="{target}"'), 1)
        # Across midnight the other day is named. A visit days earlier is another visit.
        late = row("larva", None, 170), row("watcher", "larva", 190)
        self.assertIn("</button> · January 1, 2026", self.show(*late))
        apart = [row("larva", None, 0), row("watcher", "larva", 4 * 24 * 60)]
        self.assertEqual(sorted(len(v) for v in g.histories(art.catalogue(self.book), apart).values()), [1, 2])
        # One he never met on its own still gets its dated line.
        alone = g.histories(art.catalogue(self.book), [row("watcher", "larva", 30)])
        self.assertEqual([len(v) for v in alone.values()], [1, 1])

    def test_words_dates_and_corrections(self):
        first = event(1, "An <eye> & a wing.", theory="It listens.", report="A rumour.")
        first["steps"].append({"choice": "offer", "gift": "a feather"})
        second = event(2, "A bead.", corrects="1", theory="It whistles.", revises="1")
        second["steps"] = [dict(choice="drive_off", damage="a wall", injury={"x": 1}, loss={"by": "x"})]
        third = event(3, "It flew.", withdraw=True, revises="2")
        rows = [first, first, second, third]
        before = copy.deepcopy((self.book, rows))
        page = self.show(*rows)
        self.assertEqual(before, (self.book, rows))
        self.assertEqual(page, self.show(*json.loads(json.dumps(rows))))
        for phrase in ("An &lt;eye&gt; &amp; a wing.", "It listens.", "What he was told", "A rumour.", "Correction",
                       "Revised theory", "Theory withdrawn", "It whistles.", "a feather", "injured", "damaged",
                       "drive it away", "lost a possession"):
            self.assertEqual(page.count(phrase), 1, phrase)
        self.assertIn("see January 1, 2026", page)
        self.assertLess(page.index("It flew."), page.index("A bead."))
        self.assertNotIn("<eye>", page)

    def test_distinct_people_and_strangers(self):
        self.book = {"people": {f"traveller-{i}": {"name": "Same", "count": 1} for i in range(2)}}
        rows = [dict(event(i, f"traveller number {i}"), kind="traveller", person=f"traveller-{i}", individual=None)
                for i in range(3)]
        one, two = self.show(*rows).split('class="folio"')[1:]
        self.assertIn("number 0", one)
        self.assertNotIn("number 1", one)
        self.assertIn("number 1", two)
        self.assertNotIn("number 2", two)
        self.assertNotIn("minstrel", one)

    @needs_pair
    def test_pair_reciprocal_and_single_sighting(self):
        bird, crab = pair()
        for rows in ([bird], [crab], [bird, crab], [crab, bird, bird]):
            page = self.show(*rows)
            self.assertEqual(page.count("Two taps sound"), 2)
            self.assertEqual(page.count("Seen with"), 2)
            self.assertEqual(page.count('class="meeting"'), 2)
            self.assertEqual(page.count("It answered."), int(crab in rows))
            self.assertIn("Heron · large adult", page)
            self.assertIn("Bell · small adult", page)
            for target in re.findall('value="(meeting-.*?)"', page):
                self.assertEqual(page.count(f'id="{target}"'), 1)
        del self.book["kinds"]["bellcrab"]
        self.assertNotIn("Seen with", self.show(bird, crab))

    @needs_pair
    def test_one_solo_meeting_before_the_call(self):
        bird, crab = pair()
        first = dict(event(2, "Alone."), time="2026-03-02T04:59:00+00:00")
        crab.update(time="2026-03-02T05:02:00+00:00")
        visits = g.histories(art.catalogue(self.book), [first, crab])[("glassbeak", None)]
        self.assertEqual(len(visits), 2)
        self.assertFalse(visits[0].company)
        self.assertEqual(visits[1].moment.day, 2)
        self.assertIn("Seen with", visits[1].company)
        self.assertIn("Earlier sighting", visits[1].previous)
        self.assertNotIn("Seen with", self.show(bird, dict(crab, shore="warning")))

    def test_lookalike_and_missed_meeting(self):
        bird, crab = pair()
        for changes in (dict(individual="2"), dict(with_individual="bellcrab-large"), dict(with_id=None),
                        dict(shore="bad"), dict(steps=[]), dict(steps=[dict(signs=True, choice="prepare")])):
            self.assertNotIn("Seen with", self.show(dict(bird, **changes)))
        self.assertNotIn("Seen with", self.show(bird, dict(crab, individual="3")))
        stranger = dict(event(4, "New.", corrects="2"), individual="4")
        page = self.show(bird, stranger)
        self.assertNotIn("see January", page)
        self.assertNotIn("Correction", page)
        self.assertIn("Passing", page)

    def test_only_the_ages_he_has_met(self):
        def seen(day, age="", **more):
            row = dict(event(day, f"Day {day}."), individual=None, **more)
            return dict(row, age=age) if age else row

        # A young one alone: it is the study, named as such, and nothing hints at the others.
        with patch.object(art, "drawn", side_effect=lambda p: p.startswith("glassbeak")):
            page = self.show(seen(1, "young"))
            self.assertEqual(page.count("glassbeak-young.webp"), 3)
            self.assertIn("Study for the Bestiary · a young one", page)
            self.assertIn("<strong>A young one</strong>", page)
            for hidden in ("glassbeak.webp", "glassbeak-old", 'class="ages"', "bellcrab-"):
                self.assertNotIn(hidden, page)
            # Then a grown one: it takes the main place, and the young one keeps its first day beside it.
            page = self.show(seen(1, "young"), seen(3), seen(4, "young"))
            self.assertEqual(page.count("glassbeak.webp"), 3)
            self.assertEqual(page.count("glassbeak-young.webp"), 2)
            self.assertIn("First met · January 1, 2026", page)
            self.assertNotIn("glassbeak-old", page)
            # Signs, sleep, a stranger's age or a word that isn't one show nothing.
            signs = dict(seen(1, "old"), steps=[dict(choice="watch", signs=True)])
            page = self.show(signs, dict(seen(2, "old"), slept=True), dict(seen(3, "old"), person="glassbeak-x"),
                             dict(seen(4), age=["old"]), dict(seen(5), age="<b>"))
            self.assertNotIn("glassbeak-old", page)
            self.assertNotIn("glassbeak-young", page)
        # No picture of that age yet: the usual study stays and the day still says what it was.
        with patch.object(art, "drawn", side_effect=lambda p: p == "glassbeak"):
            page = self.show(seen(1, "old"))
            self.assertEqual(page.count("glassbeak.webp"), 3)
            self.assertIn("<strong>An old one</strong>", page)
            self.assertNotIn('class="ages"', page)
        with patch.object(art, "BASE", ""):   # the website unknown: his older drawing, never a gap
            self.assertEqual(art.image("glassbeak-old"), art.image("glassbeak"))

    def test_the_jester_opens_with_the_face_he_saw_first(self):
        def came(day, mood=None, **more):
            row = dict(event(day, f"Day {day}."), kind="jester", individual=None, **more)
            return dict(row, mood=mood) if mood else row
        self.book = dict(kinds=dict(jester=dict(count=3, name="Wanderer", note="Day 3.", first=stamp(1), last=stamp(3))))
        red, usual = "jester-hostile.webp", "jester-friendly.webp"
        with patch.object(art, "drawn", return_value=True):
            page = self.show(came(1, "hostile"))                       # only the red one: the other stays unseen
            self.assertIn("As he first saw it, January 1, 2026, in a rare dark mood", page)
            self.assertNotIn(usual, page)
            page = self.show(came(1, "hostile"), came(2, "cheeky"), came(3, "friendly"))
            self.assertEqual((page.count(red), page.count(usual)), (3, 2))
            self.assertIn("The face it usually wears<small>First seen · January 2, 2026", page)
            self.assertLess(page.index("Day 3."), page.index('class="ages"'))     # his latest note sits above that face
            page = self.show(came(1, "friendly"), came(2, "hostile"))  # the other way round
            self.assertEqual((page.count(usual), page.count(red)), (3, 2))
            self.assertIn("Study for the Bestiary</figcaption>", page)
            self.assertIn("In a rare dark mood<small>First seen · January 2, 2026", page)
            # Not known, not seen, or not a mood: the usual study, and no hint of another.
            unseen = dict(came(1, "hostile"), steps=[dict(choice="watch", signs=True)])
            for rows in ([came(1)], [unseen], [dict(came(1, "hostile"), slept=True)], [came(1, "<b>")],
                         [dict(came(1), mood=["hostile"])], [dict(came(1, "hostile"), kind="glassbeak")], []):
                page = self.show(*rows)
                self.assertNotIn(red, page)
                self.assertNotIn('class="ages"', page)
            # The front page puts the face of the latest visit beside his latest note.
            rows = [came(1, "hostile"), came(2, "cheeky")]
            self.assertEqual(art.last_face("jester-hostile", rows), "jester-friendly")
            self.assertEqual(art.last_face("jester-friendly", rows[:1]), "jester-hostile")
            self.assertEqual(art.last_face("glassbeak", rows), "glassbeak")
            self.assertEqual(art.last_face("jester-friendly", []), "jester-friendly")
        # The two visits from before the log kept a mood.
        old = [dict(came(1), id="jester-202612151812"), dict(came(2), id="jester-202612240327")]
        self.assertEqual(list(art.faces_met("jester", old)), ["jester-hostile", "jester-friendly"])

    def test_the_children_who_came_with_the_parent(self):
        kids = dict(cat=dict(count=1, last=stamp(1)), ghost=dict(count=2, last=stamp(3)), pumpkin={})
        self.book = dict(kinds=dict(parent=dict(count=1, first=stamp(1), last=stamp(1))), neighbours=dict(costumes=kids))
        with patch.object(art, "drawn", return_value=True):
            page = self.show()
            self.assertEqual(page.count("neighbours-cat.webp"), 2)
            self.assertIn("Seen together<small>Cat mask · January 1, 2026", page)
            for hidden in ("neighbours-ghost", "neighbours-pumpkin"):    # came another day; never met
                self.assertNotIn(hidden, page)
            self.book["kinds"]["parent"]["last"] = stamp(3)              # he comes again, with someone else
            page = self.show()
            self.assertLess(page.index("neighbours-cat"), page.index("neighbours-ghost"))
            kids["cat"]["last"] = stamp(4)                               # the cat has since come without him
            self.assertNotIn("neighbours-cat", self.show())
            self.book["kinds"]["parent"] = {}
            self.assertNotIn("Seen together", self.show())
        with patch.object(art, "drawn", side_effect=lambda p: p == "neighbours-parent2"):
            self.book["kinds"]["parent"] = dict(count=1, first=stamp(3))
            self.assertNotIn("Seen together", self.show())               # no picture of that child yet

    def test_a_being_he_only_glimpsed(self):
        seen = stamp(1)
        self.book = dict(kinds=dict(parent=dict(count=1, first=seen, last=seen), fog=dict(count=1, first=seen),
                                    glassbeak=dict(count=1, name="Heron", first=stamp(0), last=stamp(0))))
        def wrote(hours, text):
            when = dt.datetime.fromisoformat(seen) + dt.timedelta(hours=hours)
            return dict(time=when.isoformat(), text=text, mood="SECRET")
        about = "I swept. A horned <skull> passed on the road. The child stood still. I swept again."
        def show(*diary, rows=(event(0, "Two taps."),)):
            return g.render(self.book, rows, "Rooken", lambda: list(diary))
        page = show(wrote(1, about))
        self.assertIn("One of the Neighbours, only seen from a distance so far. They have not met.", page)
        self.assertIn("\u2026 A horned &lt;skull&gt; passed on the road. The child stood still. \u2026", page)
        self.assertEqual(page.count("He wrote"), 1)              # the fog was there too, and isn't what he described
        for hidden in ("I swept", "SECRET", "<skull>", "No field note", "no dated account"):
            self.assertNotIn(hidden, page)
        # Before he saw it, a day later, one shared word, or another being just as likely: nothing.
        for entry in (wrote(-1, about), wrote(13, about), wrote(1, "The skull."), wrote(1, "I ate a fish and slept."),
                      dict(time="bad", text=about), dict(time=seen), None, wrote(1, None)):
            self.assertNotIn("From his diary", show(entry))
        # Once he has met it, his own account is the page.
        self.assertNotIn("From his diary", show(wrote(1, about), rows=[dict(event(1, "It bowed."), kind="parent", individual=None)]))
        # Nobody merely glimpsed: the whole diary is never asked for.
        del self.book["kinds"]["parent"], self.book["kinds"]["fog"]
        g.render(self.book, [event(0, "Two taps.")], "Rooken", lambda: self.fail("read for nothing"))

    def test_beings_he_has_met_come_first(self):
        self.book["kinds"].update(parent=dict(count=2, first=stamp(1), last=stamp(9)), fog=dict(count=1, last=stamp(8)))
        rows = [event(4, "Day 4."), dict(event(3, "Day 3."), kind="bellcrab", individual=None),
                dict(event(8, ""), kind="fog", steps=[dict(signs=True, choice="watch")])]
        order = [key[0] for _, _, key in art.catalogue(self.book, rows)]
        self.assertEqual(order, ["glassbeak", "bellcrab", "parent", "fog"])
        self.assertEqual([e for _, e in art.records(self.book, rows)], [self.book["kinds"][k] for k in order])
        self.assertEqual(len(art.catalogue(self.book, [dict(rows[0], kind=["x"]), dict(rows[0], person=["x"]), None])), 4)

    def test_malformed_rows(self):
        bird, _ = pair()
        page = self.show(dict(bird, steps=1), dict(bird, steps=[None]), dict(bird, shore=[]))
        self.assertNotIn("Seen with", page)
        self.assertEqual(page.count("Two taps."), 1)

    def test_public_fields_only(self):
        bird, _ = pair()
        bird.update(why="SECRET", exchange="SECRET", stance="SECRET", helped_by={"name": "SECRET"})
        bird["steps"][0].update(how="SECRET", thought="SECRET", happened="SECRET", result="SECRET")
        self.book["kinds"]["glassbeak"].update(note="<script>bad()</script>", regard="SECRET", wise="SECRET")
        view = self.show(bird)
        self.assertNotIn("SECRET", view)
        self.assertNotIn("<script>", view)
        self.assertNotIn("glassbeak-large", view)
        self.assertNotIn("bellcrab-small", view)

    def test_long_history_and_missing_art(self):
        rows = [event(i, f"Entry {i}.") for i in range(370)]
        rows[-1]["journal"]["corrects"] = "0"
        page = self.show(*rows)
        self.assertEqual(page.count("glassbeak.webp"), 3)  # index, figure and link
        self.assertEqual(page.count('class="meeting"'), 370)
        self.assertIn("see December 31, 2025", page)
        self.assertIn("<details><summary>", page)
        with patch.object(art, "image", return_value=""):
            bare = self.show(*rows)
            self.assertNotIn("<img", bare)
            self.assertIn("Entry 369.", bare)
            self.assertIn("Entry 0.", bare)


if __name__ == "__main__":
    unittest.main()
