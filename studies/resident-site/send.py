"""Tells the keep's page what the second resident is doing, while he lives on the keeper's own computer:

    python -X utf8 studies/resident-site/send.py show      put him on the page, or back on it (by hand)
    python -X utf8 studies/resident-site/send.py hide      take him off it (by hand)
    python -X utf8 studies/resident-site/send.py status    what the page has been told
    python -X utf8 studies/resident-site/send.py           what the schedule runs: tells it anything new, if he is shown

What is sent is what feed.py tells, one small file, resident.json. It goes to a branch of its own in Rooken's project
(BRANCH) which holds nothing else. Rooken's records, his saving and the website's own files are never touched, and
nothing here can write anywhere else. If anyone else has written there, set it back or deleted it, this stops and says so.

It only reads his life. If it fails, or this computer is off, he lives on just the same; the page goes on with the last
thing it was told, and says so once the time in "due" has passed. Once somebody has seen it, a file stays in the
branch's history, as Rooken's records do in his."""
import argparse
import contextlib
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

import feed

HOME = Path.home() / "knight-second-resident"
PLACE = Path.home() / "knight-second-site"              # its own records of what was sent, apart from his life and the project
REMOTE = "https://github.com/Sgizabi/Knight-friend.git"
BRANCH = "orren"
ODD = f"The branch '{BRANCH}' isn't as this left it: somebody else has changed it. Nothing was sent."
REF, TIP, TRIES = f"refs/heads/{BRANCH}", "refs/told/sent", "refs/told/tries"
LATE = 24 * 3600                                        # seconds an update without an answer may still arrive (far longer than any does)
WHO = ("the-quiet-walker", "41898282+github-actions[bot]@users.noreply.github.com")      # (as Rooken's saves: nobody's own address)
FIELDS = ("name", "epithet", "written", "stopped", "plan", "live", "entry", "diary", "earlier")
MOST = 200_000                                          # bytes; it is about seven thousand
NIGHT_UTC = (5, 12)                                     # as living.py has it: midnight to 7 AM Eastern, and an hour later by the clock in summer
QUIET = dt.timedelta(hours=2)                           # awake, he is heard of well within this
AGAIN = dt.timedelta(minutes=50)                        # with nothing new to tell, still say this often that he is there
MORNING = dt.timedelta(minutes=45)                      # how long after waking time the page waits for the day's first news
SECRETS = ("AIza", "gsk_", "ghp_", "github_pat_", "\\\\Users\\\\", "/Users/")


class NotSent(Exception):
    """Not this time; the next try may well do."""


class Stop(Exception):
    """Something the keeper has to look at."""


def now():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.astimezone(dt.timezone.utc).isoformat(timespec="seconds")


def moment(text):
    try:
        t = dt.datetime.fromisoformat(text)
        return t if t.tzinfo else None
    except (TypeError, ValueError):
        return None


def due(heard):
    """By when the page should have heard of him again. Asleep, he has nothing to tell until morning."""
    t = heard.astimezone(dt.timezone.utc) + QUIET
    if NIGHT_UTC[0] <= t.hour < NIGHT_UTC[1] or t.hour == NIGHT_UTC[1] and t.minute < MORNING.seconds // 60:
        t = t.replace(hour=NIGHT_UTC[1], minute=0, second=0, microsecond=0) + MORNING
    return t


def only(x, *keys):
    """Just these words and numbers of a record; nothing else that may have got into it."""
    return {k: x[k] for k in keys if x.get(k) is None and k in x or isinstance(x.get(k), (str, int, float))} if isinstance(x, dict) else None


def plan_of(x):
    """A plan, as the page is told one."""
    if not isinstance(x, dict) or not isinstance(x.get("steps"), list):
        return None
    return {**only(x, "start"), "steps": [{**only(s, "place", "action", "minutes", "note", "fishing"), **(
        {"thoughts": [q for q in s["thoughts"] if isinstance(q, str)]} if isinstance(s.get("thoughts"), list) else {})}
        for s in x["steps"] if isinstance(s, dict)]}


def tell(home, before=None):
    """What the page is to be told now. before: what it was told last."""
    home = Path(home)
    try:
        told = feed.told(home, before)
        health = json.loads((home / "health.json").read_text(encoding="utf-8"))
        heard = moment(health.get("last_good"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:      # (between two of his writes, most likely)
        raise NotSent(f"his records can't be read just now ({type(err).__name__})") from None
    if not isinstance(told.get("name"), str) or not told["name"] or not heard:
        raise NotSent("his records don't say who he is, or when he was last well")
    page = lambda x: only(x, "time", "mood", "text")  # noqa: E731
    out = {"epithet": None, **only(told, "name", "epithet", "written"), "stopped": told.get("stopped") is True, "plan": plan_of(told.get("plan")),
           "live": only(told.get("live"), "text", "time"), "entry": page(told.get("entry")),
           "diary": told["diary"] and [e for e in map(page, told["diary"]) if e], "earlier": [p for p in map(plan_of, told["earlier"]) if p]}
    if (home / "off").exists():
        out["stopped"] = True
    out |= {"heard": iso(heard), "due": iso(due(heard))}
    return out


def fit(told):
    """The file itself. Stops at anything that has no business on a public page."""
    text = json.dumps(told, ensure_ascii=False, separators=(",", ":")) + "\n"
    if len(text.encode("utf-8")) > MOST:
        raise Stop("what he tells has grown too big to send")
    if found := [x for x in (*SECRETS, str(Path.home()).replace("\\", "\\\\")) if x.lower() in text.lower()]:
        raise Stop(f"something in it looks like a key or a folder on this computer ({len(found)} found); not sent")
    return text


def same(a, b):
    """Whether two tellings say the same of him (whenever it was)."""
    return all((a or {}).get(k) == (b or {}).get(k) for k in FIELDS)


class Branch:
    """His branch, written a commit at a time without a folder of files that could be mixed up with anything."""

    def __init__(self, place, remote=REMOTE):
        self.repo, self.remote = Path(place) / "sent.git", str(remote)
        self.exe = shutil.which("git") or r"C:\Program Files\Git\cmd\git.exe"
        if not (self.repo / "HEAD").exists():
            self.repo.mkdir(parents=True, exist_ok=True)
            self.git("init", "-q", "--bare")

    def git(self, *args, given=None, check=True):
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "TZ": "UTC",
               "GIT_AUTHOR_NAME": WHO[0], "GIT_AUTHOR_EMAIL": WHO[1], "GIT_COMMITTER_NAME": WHO[0], "GIT_COMMITTER_EMAIL": WHO[1]}
        for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
            env.pop(name, None)
        try:
            done = subprocess.run([self.exe, "-C", str(self.repo), *args], input=given.encode("utf-8") if given else None, capture_output=True, timeout=90, env=env,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))      # (no window flashing up)
        except (OSError, subprocess.TimeoutExpired) as err:
            raise NotSent(f"git {args[0]}: {type(err).__name__}") from None
        done.stdout, done.stderr = (x.decode("utf-8", "replace").strip() for x in (done.stdout, done.stderr))    # (bytes: a line's end stays as it is)
        if check and done.returncode:
            raise NotSent(f"git {args[0]} failed: {done.stderr[:200]}")
        return done.stdout if check else done

    def at(self, ref):
        done = self.git("rev-parse", "-q", "--verify", ref, check=False)
        return done.stdout if done.returncode == 0 else None

    def there(self):
        """What the branch is at on GitHub, or None if there is no such branch. Every look goes through here, so an update of
        its own whose answer was lost is always known again, however long ago it was, before anybody else is blamed."""
        lines = self.git("ls-remote", self.remote, REF).splitlines()
        there, tries = lines[0].split()[0] if lines else None, self.tries()
        if there in tries:
            self.arrived(there)
        else:
            for commit, when in tries.items():
                if time.time() - when > LATE:
                    self.git("update-ref", "-d", f"{TRIES}/{commit}")
        return there

    def tries(self):
        """Updates sent since TIP without word that they arrived, and when. Any of them may still do so."""
        lines = self.git("for-each-ref", "--format=%(objectname) %(committerdate:unix)", TRIES).splitlines()
        return {commit: int(when) for commit, when in map(str.split, lines)}

    def arrived(self, commit):
        """The branch is at this now, so what was sent to follow the one before it is refused from here on."""
        self.git("update-ref", TIP, commit)
        for line in self.git("for-each-ref", "--format=%(refname)", TRIES).splitlines():
            self.git("update-ref", "-d", line)

    def settle(self):
        """Did an earlier update without an answer arrive after all?"""
        if self.tries():
            self.there()

    def forget(self):
        self.git("update-ref", "-d", TIP)
        for line in self.git("for-each-ref", "--format=%(refname)", TRIES).splitlines():
            self.git("update-ref", "-d", line)

    def last(self):
        """What the page was last told, as far as is known here."""
        if not (tip := self.at(TIP)):
            return None
        try:
            return json.loads(self.git("show", f"{tip}:resident.json"))
        except ValueError:
            return None

    def write(self, text, message):
        tip = self.at(TIP)
        blob = self.git("hash-object", "-w", "--stdin", given=text)
        tree = self.git("mktree", given=f"100644 blob {blob}\tresident.json\n")
        new = self.git("commit-tree", tree, *(["-p", tip] if tip else []), "-m", message)
        self.git("update-ref", f"{TRIES}/{new}", new)
        # (a "lease" is not a force: GitHub itself takes this only if the branch is still exactly where this left it, or
        # isn't there yet the first time. So nobody's change is lost, and nothing that was taken away comes back.)
        done = self.git("push", "-q", f"--force-with-lease={REF}:{tip or ''}", self.remote, f"{new}:{REF}", check=False)
        if done.returncode:
            there = self.there()
            if there != self.at(TIP):
                raise Stop(ODD)
            if there != new:
                raise NotSent(f"GitHub didn't take it: {done.stderr[:200]}" if there == tip else "an earlier update arrived first")
        self.arrived(new)
        return new


@contextlib.contextmanager
def alone(place, wait=0, name="lock"):
    """Only one of these at a time, by a lock the system lets go of by itself. wait: seconds to wait for another."""
    Path(place).mkdir(parents=True, exist_ok=True)
    until = time.monotonic() + wait
    with (Path(place) / name).open("a+b") as handle:
        while True:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() >= until:
                    raise NotSent("another one is at it") from None
                time.sleep(.2)
        try:
            yield
        finally:
            if os.name == "nt":
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def wish(place):
    """What the keeper wants, in one word, and the mark of the command that said so:
    "show": he may be sent. "hide": he is to be taken off the page, and GitHub hasn't said yet that he is. "hidden": it has."""
    note = Path(place) / "wish"
    try:
        text = note.read_text(encoding="ascii", errors="replace")
    except FileNotFoundError:
        return "hidden", ""                             # (never shown)
    except OSError as err:
        raise NotSent(f"the note of whether he is shown can't be read ({type(err).__name__})") from None
    word, _, mark = text.partition(" ")
    return (word, mark) if mark and word in ("show", "hide", "hidden") else ("hide", text.encode().hex()[:40] or "0")      # (whatever else is in it: better off the page)


def change(place, word, mark, over=None):
    """Changes the note in one step, so that it can't be left halfway. over: only if one of these marks is still on it."""
    with alone(place, wait=20, name="wish.lock"):       # (held for a moment only, whatever else is going on)
        if over is not None and wish(place)[1] not in over:
            return False
        note = Path(place) / "wish"
        try:
            part = note.with_name("wish.part")
            part.write_text(f"{word} {mark}", encoding="ascii")
            for again in range(10):
                try:
                    os.replace(part, note)
                    return True
                except PermissionError:                 # (somebody is reading it just now)
                    if again == 9:
                        raise
                    time.sleep(.1)
        except OSError as err:
            raise NotSent(f"the note of whether he is shown can't be changed ({type(err).__name__})") from None


def ask(place, do):
    """A command by hand takes its place in the order of things, once, however often it is tried after that.
    If this fails it has no place, and mustn't be tried again by itself: it could come after something asked for since.
    Returns its own mark, and the one that was on the note when it was given."""
    mine = uuid.uuid4().hex
    if do == "hide":                                    # (noted before anything that can fail or be waited for)
        change(place, "hide", mine)
        return mine, None
    return mine, wish(place)[1]                         # (a "show" is noted once he can be shown, if nobody has hidden him since)


def send(home=HOME, place=PLACE, remote=REMOTE, do="", at=None, asked=None):
    """Returns what happened, in a word or two. asked: what ask() gave for this command, if it is tried again."""
    if do:
        mine, before_it = asked or ask(place, do)
    elif wish(place)[0] == "hidden":
        return "not shown"
    with alone(place, wait=300 if do else 0):
        # Only the one in here sends. The note can change meanwhile, but only to "hide": a "show" by hand is noted in here,
        # and a timer writes nothing but "hidden", over the very "hide" it has seen to.
        word, mark = wish(place)
        if do == "hide" and word == "show":
            return "overtaken: he was shown again after this was asked"
        if not do and word == "hidden":
            return "not shown"
        branch = Branch(place, remote)
        branch.settle()
        if do != "show" and word != "show":
            what = hide(branch, at or now())
            change(place, "hidden", mark, over=(mark,))
            return what
        if do == "show" and branch.at(TIP) and branch.there() is None:
            branch.forget()                             # (somebody deleted the branch: begin a new one, without what was in it)
        before = branch.last()
        told = tell(home, before)
        if do == "show":
            if not change(place, "show", mine, over=(mine, before_it)) and wish(place)[0] != "show":
                return "overtaken: he was hidden after this was asked"
        elif same(told, before) and moment(told["heard"]) - (moment(before.get("heard")) or now()) < AGAIN:
            return "nothing new"
        branch.write(fit(told), f"{told['name']}, as the page shows him")
        return "sent"


def hide(branch, t):
    """Takes him off the page. Comes back only once GitHub has it so."""
    # (with an update still on its way he isn't hidden, whatever the branch says now: the marker has to go in before it)
    there, tip, coming = branch.there(), branch.at(TIP), branch.tries()
    if there is None and (tip or not coming):
        return "hidden already (there is no such branch)"
    before = branch.last() or {}
    if there == tip and before.get("hidden") is True and not coming:
        return "hidden already"
    if there != tip:
        raise Stop(f"{ODD} He may still be on the page: delete the branch on GitHub to take him off it.")
    branch.write(fit({"name": str(before.get("name") or "He"), "written": iso(t), "stopped": False, "plan": None, "hidden": True}), "Not shown for now")
    return "hidden"


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("do", nargs="?", default="", choices=["", "show", "hide", "status"])
    parser.add_argument("--log", action="store_true", help="write what happens to a file instead (the schedule has no window)")
    args = parser.parse_args()
    PLACE.mkdir(parents=True, exist_ok=True)
    if args.log:
        path = PLACE / "send.log"
        if path.exists() and path.stat().st_size > 1_000_000:
            os.replace(path, path.with_name("send.log.old"))
        sys.stdout = sys.stderr = path.open("a", encoding="utf-8", buffering=1)
    if args.do == "status":
        last = Branch(PLACE).last() or {}
        print({"hide": "being hidden", "show": "shown", "hidden": "not shown"}[wish(PLACE)[0]], "| last told:", last.get("written"), "| heard:", last.get("heard"), "| due:", last.get("due"))
        return
    try:
        asked = ask(PLACE, args.do) if args.do else None                   # (once: every try after this is the same command)
    except NotSent as err:
        print(iso(now()), f"NOT DONE: {err}. Nothing has changed; please give the command again.")
        sys.exit(1)
    for again in range(3 if args.do else 1):            # (by hand: a hiccup shouldn't leave him half shown)
        try:
            what = send(do=args.do, asked=asked)
            break
        except NotSent as err:
            what = f"not sent: {err}"
            if args.do:
                time.sleep(5)
        except Stop as err:
            what = f"STOPPED: {err}"
            break
    if what not in ("nothing new", "not shown") or not args.log:
        print(iso(now()), what)
    if what.startswith(("not sent", "STOPPED", "overtaken")):
        sys.exit(1)


if __name__ == "__main__":
    main()
