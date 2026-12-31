"""python -X utf8 studies/resident-site/send_test.py   (a pretend GitHub in a temporary folder; no network)"""
import datetime as dt
import contextlib
import io
import json
import re
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import send

T0 = dt.datetime(2026, 12, 30, 20, 0, tzinfo=dt.timezone.utc)
STEP = {"place": "fire", "action": "sit", "minutes": 90, "note": "", "thoughts": [], "fishing": False}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", check=True).stdout.strip()


class Sending(unittest.TestCase):
    def setUp(self):
        top = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True)))
        self.hub, self.home, self.place = top / "hub.git", top / "home", top / "site"
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.hub)], check=True)
        (self.home / "life" / "world").mkdir(parents=True)
        self.live(T0)

    def live(self, t, text="Rain.", heard=None):
        now = {"name": "Orren", "epithet": "the Quiet Walker", "written": send.iso(t), "stopped": False, "live": None, "sky": [],
               "plan": {"start": send.iso(t), "steps": [STEP]}, "entry": {"time": send.iso(t), "mood": "calm", "text": text}}
        (self.home / "now.js").write_text("window.NOW=" + json.dumps(now) + ";\n", encoding="utf-8")
        with (self.home / "life" / "world" / "diary.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(now["entry"]) + "\n")
        self.well(heard or t)

    def well(self, t):
        (self.home / "health.json").write_text(json.dumps({"failed_in_a_row": 0, "last_good": send.iso(t)}))

    def go(self, do="", **more):
        return send.send(self.home, self.place, self.hub, do, **more)

    @staticmethod
    def cut_after_push(branch, *args, real=send.Branch.git, **more):
        done = real(branch, *args, **more)
        if args[0] == "push":                                          # (it arrived; the computer stopped before it knew)
            raise KeyboardInterrupt
        return done

    def shown(self):
        return json.loads(git(self.hub, "show", "orren:resident.json"))

    def commits(self):
        return int(git(self.hub, "rev-list", "--count", "orren"))

    def test_nothing_until_shown_by_hand(self):
        self.assertEqual(self.go(), "not shown")
        self.assertEqual(git(self.hub, "for-each-ref"), "")
        self.assertEqual(self.go("show"), "sent")
        self.assertEqual(self.shown()["entry"]["text"], "Rain.")
        self.assertEqual(git(self.hub, "ls-tree", "-r", "-z", "--name-only", "orren"), "resident.json\0")
        self.assertNotIn("\r", git(self.hub, "show", "orren:resident.json"))
        self.assertEqual(git(self.hub, "for-each-ref", "--format=%(refname)"), "refs/heads/orren")

    def test_only_what_is_new(self):
        self.go("show")
        self.assertEqual(self.go(), "nothing new")
        self.well(T0 + dt.timedelta(minutes=40))                       # (he looked in, and had nothing to say)
        self.assertEqual(self.go(), "nothing new")
        self.well(T0 + dt.timedelta(minutes=60))
        self.assertEqual(self.go(), "sent")
        self.assertEqual(self.shown()["heard"], send.iso(T0 + dt.timedelta(minutes=60)))
        self.live(T0 + dt.timedelta(minutes=61), "Snow.")
        self.assertEqual(self.go(), "sent")
        self.assertEqual([x["text"] for x in self.shown()["diary"]], ["Snow.", "Rain."])
        self.assertEqual(self.commits(), 3)

    def test_hidden_and_back(self):
        self.go("show")
        self.assertEqual(self.go("hide"), "hidden")
        self.assertEqual((self.shown()["plan"], self.shown()["name"], self.shown()["hidden"]), (None, "Orren", True))
        self.assertNotIn("diary", self.shown())
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        self.assertEqual(self.go(), "not shown")
        self.assertEqual(self.go("hide"), "hidden already")
        self.assertEqual(sorted(p.name for p in self.place.iterdir()), ["lock", "sent.git", "wish", "wish.lock"])
        self.assertEqual(self.go("show"), "sent")
        self.assertEqual((self.shown()["entry"]["text"], "hidden" in self.shown()), ("Snow.", False))

    def test_hide_that_did_not_arrive_can_be_asked_again(self):
        self.go("show")
        away = self.hub.rename(self.hub.with_name("away.git"))
        with self.assertRaises(send.NotSent):
            self.go("hide")
        with self.assertRaises(send.NotSent):                          # (the timer goes on trying to hide him, and sends nothing)
            self.go()
        away.rename(self.hub)
        self.assertEqual(self.go(), "hidden")
        self.assertIs(self.shown()["hidden"], True)
        self.assertEqual(self.go(), "not shown")

    def test_a_timer_on_its_way_cannot_undo_a_hide(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        real, once = send.alone, []

        def held(place, **more):
            if not once:                                               # (it saw "shown", and is held just before the lock)
                once.append(1)
                self.assertEqual(self.go("hide"), "hidden")
            return real(place, **more)
        with patch.object(send, "alone", held):
            self.assertEqual(self.go(), "not shown")
        self.assertIs(self.shown()["hidden"], True)

    def test_a_hide_waits_for_the_timer(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        real, said, writing = send.Branch.write, [], threading.Event()

        def slow(branch, text, message):
            if "Not shown" not in message:
                writing.set()
                time.sleep(1.5)
            return real(branch, text, message)
        with patch.object(send.Branch, "write", slow):
            timer = threading.Thread(target=lambda: said.append(self.go()))
            timer.start()
            writing.wait()
            self.assertEqual(self.go("hide"), "hidden")
            timer.join()
        self.assertEqual(said, ["sent"])
        self.assertIs(self.shown()["hidden"], True)
        self.assertEqual(self.go(), "not shown")

    def test_a_hide_after_a_lost_answer_with_no_network(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        with patch.object(send.Branch, "git", self.cut_after_push), self.assertRaises(KeyboardInterrupt):
            self.go()
        away = self.hub.rename(self.hub.with_name("away.git"))
        with self.assertRaises(send.NotSent):
            self.go("hide")
        away.rename(self.hub)
        self.live(T0 + dt.timedelta(hours=2), "Sun.")
        self.assertEqual(self.go(), "hidden")
        self.assertNotIn("Sun.", git(self.hub, "log", "-p", "orren"))

    # --- what Codex's recheck found (2026-12-30) ---

    def on_its_way(self, do=""):
        """An update that GitHub gets, but only later. Returns what delivers it."""
        real, held = send.Branch.git, []

        def slow(branch, *args, **more):
            if args[0] == "push":
                held.append(lambda: real(branch, *args, **more).returncode)
                raise send.NotSent("git push: TimeoutExpired")
            return real(branch, *args, **more)
        with patch.object(send.Branch, "git", slow), self.assertRaises(send.NotSent):
            self.go(do)
        return held[0]

    def stays_hidden(self):
        self.live(T0 + dt.timedelta(hours=9), "Later.")
        for _ in range(2):
            self.assertEqual(self.go(), "not shown")
        self.assertIs(self.shown()["hidden"], True)
        self.assertEqual(self.go("hide"), "hidden already")

    def test_a_hide_that_was_cut_short_is_finished(self):
        self.go("show")
        for word in ("hide x", "", "\0\0\0\0", "sho", "show", "show "):                   # (after a power cut there may be anything in it)
            with self.subTest(word=word):
                (self.place / "wish").write_text(word)
                self.assertEqual(self.go(), "hidden")
                self.stays_hidden()
                self.assertEqual(self.go("show"), "sent")

    def test_a_hide_that_arrives_while_the_timer_is_at_it(self):
        """At every point where the timer can be interrupted, whatever becomes of the one who asked."""
        real, wrote = send.Branch.git, 0
        for point in range(40):
            self.go("show")
            self.live(T0 + dt.timedelta(hours=1, minutes=point), f"Day {point}.")
            calls = []

            def asked(branch, *args, calls=calls, point=point, **more):
                calls.append(args[0])
                if len(calls) == point + 1:                            # (asked for, and its window closed at once)
                    with patch.object(send, "alone", self.only_the_note()), self.assertRaises(KeyboardInterrupt):
                        self.go("hide")
                return real(branch, *args, **more)
            with patch.object(send.Branch, "git", asked):
                self.go()
            if len(calls) <= point:
                break
            self.assertIn(self.go(), ("hidden", "hidden already"))
            self.stays_hidden()
            wrote += 1
        self.assertGreater(wrote, 5)
        self.assertLess(point, 39)

    def test_a_hide_whose_note_will_not_go(self):
        """Then it says so at once, instead of seeming to have hidden him."""
        self.go("show")
        with patch("os.replace", side_effect=PermissionError("in use")), patch("time.sleep"), self.assertRaises(send.NotSent):
            self.go("hide")
        real, once = send.os.replace, []

        def busy(*args):                                               # (in use for a moment)
            once.append(1)
            if len(once) < 4:
                raise PermissionError("in use")
            real(*args)
        with patch("os.replace", busy), patch("time.sleep"):
            self.assertEqual(self.go("hide"), "hidden")
        self.stays_hidden()

    def test_hidden_but_the_note_of_it_fails(self):
        self.go("show")
        real = send.change

        def fails(place, word, *args, **more):
            if word == "hidden":
                raise send.NotSent("x")
            return real(place, word, *args, **more)
        with patch.object(send, "change", fails):
            for do in ("hide", ""):
                with self.assertRaises(send.NotSent):
                    self.go(do)
        self.assertEqual(self.go(), "hidden already")
        self.stays_hidden()

    # --- two commands by hand at once (its third recheck) ---

    def main(self, do, meanwhile):
        """The command itself, with its tries. meanwhile: what happens while it waits for the next one."""
        waits = []

        def sleep(seconds):
            if seconds == 5:
                waits.append(1)
                if len(waits) == 1:
                    meanwhile()
        with patch.object(send, "PLACE", self.place), patch("sys.argv", ["send.py", do]), patch("time.sleep", sleep), \
                patch("sys.stdout", io.StringIO()) as out, contextlib.suppress(SystemExit):
            send.main()
        return out.getvalue()

    def test_a_show_tried_again_does_not_undo_a_later_hide(self):
        for was_shown in (False, True):
            with self.subTest(was_shown=was_shown):
                if was_shown:
                    self.go("show")
                self.live(T0 + dt.timedelta(hours=1 + was_shown), f"Snow {was_shown}.")
                real, tries, said, late = send.send, [], [], []

                def here(do="", asked=None, real=real, tries=tries, late=late):
                    tries.append(do)
                    if len(tries) > 1:
                        return real(self.home, self.place, self.hub, do, asked=asked)
                    git_, held = send.Branch.git, late

                    def slow(branch, *args, **more):
                        if args[0] == "push":
                            held.append(lambda: git_(branch, *args, **more).returncode)
                            raise send.NotSent("git push: TimeoutExpired")
                        return git_(branch, *args, **more)
                    with patch.object(send.Branch, "git", slow):
                        return real(self.home, self.place, self.hub, do, asked=asked)

                def hides(real=real, said=said):
                    said.append(real(self.home, self.place, self.hub, "hide"))
                with patch.object(send, "send", here):
                    printed = self.main("show", hides)
                self.assertEqual((said, len(tries)), (["hidden"], 2))
                self.assertIn("overtaken: he was hidden", printed)
                self.assertNotEqual(late[0](), 0)
                self.stays_hidden()

    def test_a_command_that_could_not_be_noted_is_not_tried_again(self):
        """It has no place in the order yet, so a second try would put it after whatever was asked for meanwhile."""
        for do, other, then in (("show", "hide", "hidden"), ("hide", "show", "sent")):
            with self.subTest(do=do):
                self.go("show")
                self.live(T0 + dt.timedelta(hours=1 + (do == "hide")), f"Snow {do}.")
                real, read, said = send.send, Path.read_text, []
                denied = [1] if do == "show" else [1] * 10

                def reading(path, *args, denied=denied, read=read, **more):
                    if path.name == "wish" and denied:
                        denied.pop()
                        raise PermissionError("in use")
                    return read(path, *args, **more)

                def replacing(*args, denied=denied, real=send.os.replace):
                    if denied:
                        denied.pop()
                        raise PermissionError("in use")
                    return real(*args)

                def here(do="", asked=None, real=real):
                    return real(self.home, self.place, self.hub, do, asked=asked)

                def meanwhile(real=real, said=said, other=other):
                    said.append(real(self.home, self.place, self.hub, other))
                fault = patch.object(Path, "read_text", reading) if do == "show" else patch("os.replace", replacing)
                with fault, patch.object(send, "send", here):
                    printed = self.main(do, meanwhile)
                self.assertEqual((denied, said), ([], []))             # (it stopped at once)
                self.assertIn("NOT DONE", printed)
                self.assertEqual(self.go(), "sent")                    # (nothing has changed: he is still shown)
                meanwhile()
                self.assertIn(said[0], (then, "sent"))
                for _ in range(2):
                    self.go()
                self.assertIs(bool(self.shown().get("hidden")), other == "hide")

    def test_a_note_that_only_seems_to_be_missing(self):
        self.go("show")
        self.go("hide")
        real, once = Path.exists, []

        def seems(path, **more):
            if path.name == "wish" and not once:
                once.append(1)
                return False
            return real(path, **more)
        with patch.object(Path, "exists", seems):
            self.assertEqual(self.go("show"), "sent")

    def test_a_hide_during_a_show_counts_even_if_it_is_cut_off(self):
        real = send.tell

        def reading(*args):
            with patch.object(send, "alone", self.only_the_note()), self.assertRaises(KeyboardInterrupt):
                self.go("hide")
            return real(*args)
        for was_shown in (False, True):
            with self.subTest(was_shown=was_shown):
                if was_shown:
                    self.go("show")
                with patch.object(send, "tell", reading):
                    self.assertIn("overtaken", self.go("show"))
                self.go()
                if was_shown:
                    self.stays_hidden()
                else:
                    self.assertEqual((self.go(), git(self.hub, "for-each-ref")), ("not shown", ""))

    @staticmethod
    def only_the_note(real=send.alone):
        """(asked for, and its window closed before it could do anything else)"""
        def alone(place, wait=0, name="lock"):
            if name == "lock":
                raise KeyboardInterrupt
            return real(place, wait, name)
        return alone

    def test_a_hide_that_was_overtaken_leaves_him_shown(self):
        self.go("show")
        asked = send.ask(self.place, "hide")                           # (then it waits; meanwhile he is shown again)
        self.assertEqual(self.go("show"), "sent")
        self.assertIn("overtaken: he was shown", self.go("hide", asked=asked))
        self.assertEqual(self.go(), "nothing new")
        self.assertIsNotNone(self.shown()["plan"])

    def test_two_shows_at_once(self):
        first, second = send.ask(self.place, "show"), send.ask(self.place, "show")
        self.assertEqual(self.go("show", asked=second), "sent")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        self.assertEqual(self.go("show", asked=first), "sent")
        self.assertEqual(self.go(), "nothing new")

    def test_an_answer_lost_long_ago(self):
        for first in (True, False):
            with self.subTest(first=first):
                if not first:
                    self.go("show")
                self.live(T0 + dt.timedelta(hours=1 + first), f"Snow {first}.")
                with patch.object(send.Branch, "git", self.cut_after_push), self.assertRaises(KeyboardInterrupt):
                    self.go("show" if first else "")
                away = self.hub.rename(self.hub.with_name("away.git"))
                with patch("time.time", lambda t=time.time(): t + 25 * 3600):
                    for _ in range(2):
                        with self.assertRaises(send.NotSent):
                            self.go("hide")
                    away.rename(self.hub)
                    self.assertEqual(self.go(), "hidden")
                self.stays_hidden()

    def test_an_update_arrives_between_two_looks(self):
        """Its own, before any of the times a hide talks to GitHub: never taken for somebody else's."""
        for point in range(20):
            self.go("show")
            self.live(T0 + dt.timedelta(hours=1, minutes=point), f"Day {point}.")
            late, real, calls = self.on_its_way(), send.Branch.git, []

            def lands(branch, *args, late=late, real=real, calls=calls, point=point, **more):
                if args[0] in ("ls-remote", "push"):
                    calls.append(args[0])
                if len(calls) == point + 1 and args[0] in ("ls-remote", "push"):
                    late()
                return real(branch, *args, **more)
            with patch.object(send.Branch, "git", lands):
                try:
                    self.go("hide")
                except send.NotSent:
                    self.go()
            self.stays_hidden()
            if len(calls) <= point:
                break
        self.assertIn(point, range(3, 9))

    def test_the_first_showing_arrives_after_a_hide(self):
        late = self.on_its_way("show")
        self.assertEqual(self.go("hide"), "hidden")
        self.assertNotEqual(late(), 0)
        self.stays_hidden()
        self.assertEqual(self.go("show"), "sent")

    def test_showing_him_again_arrives_after_a_hide(self):
        self.go("show")
        self.go("hide")
        late = self.on_its_way("show")
        self.assertEqual(self.go("hide"), "hidden")                    # (a new marker, though the old one is still there)
        self.assertNotEqual(late(), 0)
        self.stays_hidden()

    def test_an_update_arrives_just_before_the_hide_does(self):
        for first in (True, False):
            with self.subTest(first=first):
                if not first:
                    self.go("show")
                self.live(T0 + dt.timedelta(hours=1 + first), f"Snow {first}.")
                late, real = self.on_its_way("show" if first else ""), send.Branch.git

                def between(branch, *args, late=late, real=real, **more):
                    if args[0] == "push":
                        self.assertEqual(late(), 0)
                    return real(branch, *args, **more)
                with patch.object(send.Branch, "git", between), self.assertRaises(send.NotSent):
                    self.go("hide")
                self.assertEqual(self.go(), "hidden")
                self.stays_hidden()

    def test_an_update_that_arrives_late_is_known_as_its_own(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        late = self.on_its_way()
        with self.assertRaises(send.NotSent), patch.object(send.Branch, "write", side_effect=send.NotSent("x")):
            self.go()                                                  # (looked for once, and not there yet)
        self.assertEqual(late(), 0)
        self.live(T0 + dt.timedelta(hours=2), "Sun.")
        self.assertEqual(self.go(), "sent")
        self.assertEqual(self.commits(), 3)

    def test_unanswered_updates_do_not_pile_up(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        self.on_its_way()
        branch = send.Branch(self.place, self.hub)
        self.assertEqual(len(branch.tries()), 1)
        branch.there()
        self.assertEqual(len(branch.tries()), 1)
        with patch.object(send, "LATE", -1):
            branch.there()
        self.assertEqual(branch.tries(), {})
        self.assertEqual(self.go(), "sent")
        self.assertEqual(branch.git("for-each-ref", "--format=%(refname)"), send.TIP)

    def test_a_showing_that_fails_leaves_the_hide_waiting(self):
        self.go("show")
        away = self.hub.rename(self.hub.with_name("away.git"))
        for do in ("hide", "show"):
            with self.assertRaises(send.NotSent):
                self.go(do)
        away.rename(self.hub)
        (self.home / "health.json").write_text("{")
        with self.assertRaises(send.NotSent):
            self.go("show")
        self.assertEqual(self.go(), "hidden")

    def test_hidden_means_marked_hidden(self):
        self.go("show")
        branch = send.Branch(self.place, self.hub)
        branch.write(send.fit({**self.shown(), "plan": None}), "x")    # (no plan, but his diary is there)
        self.assertEqual(self.go("hide"), "hidden")
        self.assertNotIn("diary", self.shown())

    def test_what_was_taken_away_stays_away(self):
        self.go("show")
        first = git(self.hub, "rev-parse", "orren")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        self.go()
        git(self.hub, "update-ref", "refs/heads/orren", first)         # set back
        self.live(T0 + dt.timedelta(hours=2), "Sun.")
        for do in ("", "hide", "show"):
            with self.assertRaises(send.Stop, msg=do):
                self.go(do)
        self.assertEqual(git(self.hub, "rev-parse", "orren"), first)
        git(self.hub, "update-ref", "-d", "refs/heads/orren")          # deleted
        self.assertRegex(self.go("hide"), "no such branch")
        (self.place / "wish").write_text("show x")
        with self.assertRaises(send.Stop):
            self.go()
        self.assertEqual(git(self.hub, "for-each-ref"), "")
        self.assertEqual(self.go("show"), "sent")                      # (by hand: a new one, with nothing of the old)
        self.assertEqual(self.commits(), 1)

    def test_changed_between_the_look_and_the_push(self):
        self.go("show")
        first = git(self.hub, "rev-parse", "orren")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        self.go()
        self.live(T0 + dt.timedelta(hours=2), "Sun.")
        real = send.Branch.git

        def meddle(branch, *args, **more):
            if args[0] == "push":
                git(self.hub, "update-ref", "refs/heads/orren", first)
            return real(branch, *args, **more)
        with patch.object(send.Branch, "git", meddle), self.assertRaises(send.Stop):
            self.go()
        self.assertEqual(git(self.hub, "rev-parse", "orren"), first)

    def test_nothing_that_is_not_meant_for_the_page(self):
        text = (self.home / "now.js").read_text(encoding="utf-8")
        now = json.loads(text[len("window.NOW="):].rstrip().rstrip(";"))
        odd = {"extra": "SENTINEL"}
        now |= {**odd, "sky": [odd], "live": {"text": "Hm.", "time": send.iso(T0), **odd}, "entry": {**now["entry"], **odd, "mood": odd},
                "plan": {**now["plan"], **odd, "steps": [{**STEP, **odd, "thoughts": ["One.", odd]}]}}
        (self.home / "now.js").write_text("window.NOW=" + json.dumps(now) + ";\n", encoding="utf-8")
        with (self.home / "life" / "world" / "diary.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps({**now["entry"], **odd}) + "\n")
        self.go("show")
        told = self.shown()
        self.assertNotIn("SENTINEL", json.dumps(told))
        self.assertEqual((told["plan"]["steps"], told["live"]["text"], told["entry"]["text"]), ([{**STEP, "thoughts": ["One."]}], "Hm.", "Rain."))

    def test_no_network_then_all_of_it(self):
        self.go("show")
        away = self.hub.rename(self.hub.with_name("away.git"))
        for n in range(3):
            self.live(T0 + dt.timedelta(hours=n + 1), f"Day {n}.")
            with self.assertRaises(send.NotSent):
                self.go()
        away.rename(self.hub)
        self.assertEqual(self.go(), "sent")
        self.assertEqual(self.shown()["entry"]["text"], "Day 2.")
        self.assertEqual(self.commits(), 2)                            # (what never arrived isn't piled up)

    def test_an_answer_that_was_lost(self):
        self.go("show")
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        with patch.object(send.Branch, "git", self.cut_after_push), self.assertRaises(KeyboardInterrupt):
            self.go()
        self.assertEqual(self.go(), "nothing new")
        self.live(T0 + dt.timedelta(hours=2), "Sun.")
        self.assertEqual(self.go(), "sent")
        self.assertEqual(self.commits(), 3)

    def test_nobody_is_written_over(self):
        self.go("show")
        tree = git(self.hub, "rev-parse", "orren^{tree}")
        theirs = git(self.hub, "-c", "user.name=x", "-c", "user.email=x@x", "commit-tree", tree, "-p", "orren", "-m", "theirs")
        git(self.hub, "update-ref", "refs/heads/orren", theirs)
        self.live(T0 + dt.timedelta(hours=1), "Snow.")
        for _ in range(2):
            with self.assertRaises(send.Stop):
                self.go()
        self.assertEqual(git(self.hub, "rev-parse", "orren"), theirs)

    def test_a_branch_that_is_already_there_is_not_taken(self):
        self.go("show")
        there = git(self.hub, "rev-parse", "orren")
        with self.assertRaises(send.Stop):
            send.send(self.home, self.place.with_name("second"), self.hub, "show")
        self.assertEqual(git(self.hub, "rev-parse", "orren"), there)

    def test_unreadable_records_send_nothing(self):
        self.go("show")
        for name in ("now.js", "health.json"):
            whole = (self.home / name).read_bytes()
            for broken in (b"", whole[:40], b"[]", b"\xff\xfe"):
                (self.home / name).write_bytes(broken)
                with self.assertRaises(send.NotSent, msg=(name, broken)):
                    self.go()
            (self.home / name).write_bytes(whole)
        self.assertEqual(self.commits(), 1)

    def test_no_keys_or_folders(self):
        for text in ("AIzaSyA-something", "C:\\Users\\somebody\\x", str(Path.home() / "x"), "ghp_123"):
            self.live(T0, text)
            with self.assertRaises(send.Stop, msg=text):
                self.go("show")
        self.assertEqual(git(self.hub, "for-each-ref"), "")

    def test_paused(self):
        (self.home / "off").touch()
        self.go("show")
        self.assertIs(self.shown()["stopped"], True)

    def test_when_to_hear_of_him(self):
        def due(*at):
            return send.due(dt.datetime(2026, 12, *at, tzinfo=dt.timezone.utc)).strftime("%d %H:%M")
        self.assertEqual(due(30, 20, 0), "30 22:00")
        self.assertEqual(due(31, 2, 59), "31 04:59")
        self.assertEqual(due(31, 3, 0), "31 12:45")                    # (the night has begun by then)
        self.assertEqual(due(31, 6, 40), "31 12:45")
        self.assertEqual(due(31, 10, 30), "31 12:45")
        self.assertEqual(due(31, 10, 46), "31 12:46")
        living = (Path(__file__).resolve().parents[2] / "brain" / "living.py").read_text(encoding="utf-8")
        self.assertEqual(send.NIGHT_UTC, tuple(map(float, re.search(r"^NIGHT_UTC = \(([\d.]+), ([\d.]+)\)", living, re.M).groups())))

    def test_it_can_only_write_to_his_branch(self):
        self.assertEqual(send.REF, "refs/heads/orren")
        pushes, real = [], send.Branch.git

        def watch(branch, *args, **more):
            if args[0] == "push":
                pushes.append(args)
            return real(branch, *args, **more)
        with patch.object(send.Branch, "git", watch):
            self.go("show")
            self.go("hide")
        self.assertEqual(len(pushes), 2)
        for args in pushes:
            self.assertRegex(args[-1], r"^[0-9a-f]{40}:refs/heads/orren$")
            self.assertFalse([a for a in args if a.startswith(("-f", "+")) or a.startswith("--force") and not re.match(r"--force-with-lease=refs/heads/orren:([0-9a-f]{40})?$", a)])

    def test_two_at_once(self):
        self.go("show")
        with send.alone(self.place), self.assertRaises(send.NotSent):
            self.go()


if __name__ == "__main__":
    unittest.main()
