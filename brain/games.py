"""The game stone: Rooken plays visitors over the low south wall of his courtyard (the Games tab).

One table, shared by everyone on the home page (it lives in the app's memory, so every viewer sees
the same game; the full-screen keep on GitHub Pages has no server and doesn't show games). The
moves themselves come from game code in the player's browser (docs/games.js): this only keeps the
list of moves, whose turn it is, and what he says.

- Whether he plays is his own choice: one short call in his voice, given how he is right now.
  World limits come first and need no call: asleep, a being about the keep, or worn right out.
- His voice: short lines at the moments that matter (a threat, a slip, the end) and now and then
  between, on his own model, from a daily allowance of its own (GAMES_BUDGET) that fits inside the
  room his self-cap leaves under Groq's daily limit. Past that, the checker's model; past both he
  plays on in silence (the page still shows him thinking).
- How well he plays (0-1) comes from his skill at the game, a little experience, his rest and mood.
- The end of a game goes to his memory as a visit of kind "game" (see visitors.py): he hears about
  it at his next wake-up, like a knock or a gift.
"""
import datetime as dt
import json
import re
import threading
import time
import uuid

# The switch: the Games tab stays hidden until every game is in (keeper, 2026-12-04). Until then it shows
# only with ?games in the home page's address (for trying it on the live app). Release: set True here,
# and GAMES_OPEN in docs/keep.html (the stone's label).
OPEN = False

GAMES = {
    # skill: how well he plays it fresh and rested; every: a line about this often (moves) when nothing stands out
    "tictactoe": {"name": "tic-tac-toe", "skill": .8, "every": 4, "max_moves": 9,
                  "marks": ("X", "O"), "cells": 9},
}
RULES = {   # the rules card on the Games tab (the board over the keep has the same, from docs/games.js)
    "tictactoe": "**Goal:** three of your marks in a row: across, down or corner to corner.\n\n"
                 "- Whoever goes first draws X; the other draws O. A coin decides who starts.\n"
                 "- Take turns chalking one empty square.\n"
                 "- Three in a row wins. A full board with no row is a draw.\n\n"
                 "*With careful play on both sides it is always a draw, so it comes down to who slips first. "
                 "He slips more when he's tired or low.*",
}
MOMENTS = {   # what a move meant (the same keys as docs/games.js), told from his side: (his move, theirs)
    "fork": ("You made two threats at once: they can only block one.",
             "{who} made two threats at once: you can only block one."),
    "block": ("You blocked their line just in time.", "{who} blocked your line just in time."),
    "missed_block": ("You didn't block their line: they can win with their next move.",
                     "{who} didn't block your line: you can win with your next move."),
    "missed_win": ("You had a winning move and missed it.", "{who} had a winning move and missed it."),
    "threat": ("You threaten to win with your next move.", "{who} threatens to win with their next move."),
}
LOUD = {"win", "draw", "fork", "missed_block", "missed_win"}   # always worth a line (if he wants one)
GAMES_BUDGET = {"main": 25000, "check": 25000}   # tokens a day for game talk, per model
LINE_TOKENS = 700          # room for a short line (his model thinks a little first; that counts too)
CHOICE_TOKENS = 900
MIN_GAP = 6                # seconds between his lines
STALE = 25                 # a line that took longer than this to come is dropped (the moment has gone)
PLAYER_GONE = 75           # seconds without a sign of the player: they've wandered off
ASK_GONE = 60              # an answer that never came
LINGER = {"declined": 14, "over": 30}   # how long the stone shows the end before it's free again
NAME = re.compile(r"^[^\W\d_]{2,16}$")


def keeper_date(now=None):
    return ((now or dt.datetime.now(dt.timezone.utc)) - dt.timedelta(hours=5)).strftime("%Y%m%d")


def doing_now(state, now=None):
    """What the keep page shows him doing right now (the same reading as current() in keep.html)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    status, plan = state.get("status") or {}, state.get("plan") or {}

    def at(stamp):
        try:
            return dt.datetime.fromisoformat(stamp)
        except (TypeError, ValueError):
            return None
    since = at(status.get("since"))
    if status.get("awake") and since and now - since < dt.timedelta(minutes=50):
        return {"place": status.get("place") or "fire", "action": status.get("action") or "sit",
                "note": status.get("note") or "", "awake": True}
    start = at(plan.get("start"))
    if start:
        elapsed = (now - start).total_seconds() / 60
        for step in plan.get("steps") or []:
            if elapsed < step.get("minutes", 0):
                return step
            elapsed -= step.get("minutes", 0)
        if elapsed < 90:
            return {"place": "fire", "action": "sit", "note": "dozing, waiting to stir again"}
    return {"place": "bedroll", "action": "sleep", "note": "fast asleep"}


def being_about(state, now=None, before=30):
    """A being at the keep, or due within `before` minutes (its signs are already about)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    for c in (state.get("creatures") or {}).get("current") or []:
        try:
            start, end = dt.datetime.fromisoformat(c["start"]), dt.datetime.fromisoformat(c["end"])
        except (KeyError, TypeError, ValueError):
            continue
        if start - dt.timedelta(minutes=before) <= now < end:
            return True
    return False


def world_says_no(state, now=None):
    """The limits of his world (not his choice): a reason he can't come to the stone, or None."""
    step = doing_now(state, now)
    if step.get("action") == "sleep":
        return "asleep"
    if being_about(state, now):
        return "being"
    if (state.get("needs") or {}).get("rest", 100) < 12:
        return "spent"
    return None


NO_LINES = {   # (shown by the page, not said by him: he never hears the ask)
    "asleep": "He's asleep. The stone will wait until he wakes.",
    "being": "Something is about the keep. He has no mind for games just now.",
    "spent": "He's worn right out. Maybe after some rest.",
    "busy": "Someone is already playing at the stone. You can watch.",
}


def strength(state, game, games_memory=None):
    """How well he plays right now, 0-1: his skill, a little experience, rest and mood."""
    base = GAMES[game]["skill"]
    played = ((games_memory or {}).get(game) or {}).get("played", 0)
    base += min(.08, played * .004)
    rest = (state.get("needs") or {}).get("rest", 70)
    mood = (state.get("plan") or {}).get("mood", "content")
    lift = {"absorbed": .05, "proud": .02, "curious": .02, "delighted": .02, "content": 0, "amused": 0,
            "wistful": -.03, "melancholy": -.04, "lonely": -.02, "restless": -.06, "frustrated": -.07,
            "sleepy": -.1}.get(mood, 0)
    return round(max(.25, min(.97, base * (.55 + .45 * rest / 100) + lift)), 3)


def persona(identity):
    """Who he is, short (as in knight.who_am_i, without the long keep description)."""
    lines = [f"You are {identity.get('name', 'the knight')} {identity.get('epithet', '')}".rstrip() + ", a knight "
             "who lives in a half-ruined stone keep, with no memory of who you were before.",
             f"How you describe yourself: {identity.get('self_description', '')}"]
    sheet, added = identity.get("sheet") or {}, identity.get("added") or {}
    if isinstance(sheet, str):
        try:
            sheet = json.loads(sheet.replace("'", '"'))
        except ValueError:
            sheet = {}
    if sheet.get("voice"):
        lines.append(f"Your voice (keep to it): {sheet['voice']}")
    for section in ("traits", "values", "fears", "quirks"):
        items = list(sheet.get(section) or []) + [a.get("text", "") for a in (added.get(section) or [])
                                                    if isinstance(a, dict)]
        if items:
            lines.append(f"{section.capitalize()}: " + "; ".join(items))
    lines.append("(Your traits are who you are, not things to mention. Let one show only when it really comes up.)")
    lines.append("Speak the way a person talks to a friend: plain everyday modern words, short sentences, "
                 "no old-fashioned or knightly phrasing, no dashes, no stock fantasy phrasing.")
    return "\n".join(lines)


def setting(name, game):
    who = name or "a visitor"
    return (f"Visitors never come into the keep; they look in from outside. {who} is standing on the road "
            f"side of your courtyard's low south wall. Between you, on the wall, is the flat game stone "
            f"where you play visitors. You sit on an upturned bucket on your side. The game is "
            f"{GAMES[game]['name']}.")


def choice_prompt(state, game, name, today, first):
    step = doing_now(state)
    needs = state.get("needs") or {}
    mood = (state.get("plan") or {}).get("mood", "content")
    played = ", ".join(f"{g['game']} with {g['name'] or 'a visitor'} ({g['result']})" for g in today[-4:]) or "none yet"
    return (f"TASK: a visitor asks you to play\n\n"
            f"{name or 'A visitor'} has come to the low south wall and asks if you'll play "
            f"{GAMES[game]['name']} with them over the game stone.\n"
            f"Right now you are: {step.get('note') or step.get('action') or 'about the keep'}.\n"
            f"Your mood: {mood}. How you feel (0-100): rest {round(needs.get('rest', 0))}, warmth "
            f"{round(needs.get('warmth', 0))}, inspiration {round(needs.get('inspiration', 0))}, "
            f"spirit {round(needs.get('spirit', 0))}.\n"
            f"Games at the stone today: {played}.\n"
            f"(If you play, a coin says {'you go' if first == 'rooken' else 'they go'} first.)\n"
            "Whether you play is up to you; either is fine. Answer as JSON: "
            '{"play": true or false, "line": "what you say to them over the wall, one short sentence"}')


def line_prompt(table, moment, board, mover, state):
    g = GAMES[table["game"]]
    who = table["name"] or "the visitor"
    mood = (state.get("plan") or {}).get("mood", "content")
    said = [l["text"] for l in table["lines"]][-4:]
    if moment == "start":
        what = f"You've just sat down at the stone. {'You go' if table['first'] == 'rooken' else 'They go'} first."
    elif moment in ("win", "draw"):
        what = {"drew": "The game is over: a draw, nobody got a line.",
                "won": "The game is over: you won. Your last move made your line.",
                "lost": f"The game is over: {who} won. Their last move made their line."}.get(table.get("result"), "The game is over.")
    elif moment in MOMENTS:
        what = MOMENTS[moment][mover != "rooken"].format(who=who)
    else:
        what = "You just made your move." if mover == "rooken" else f"{who} just made their move."
    return (f"TASK: say something at the game stone\n\n"
            f"Playing {g['name']} with {who}. Board now:\n{board}\n"
            f"What just happened: {what}\n"
            f"Your mood: {mood}.\n"
            + (f"You've already said: " + " / ".join(f'"{s}"' for s in said) + "\n" if said else "")
            + "Say one short thing out loud to them across the wall (at most 16 words), in your own voice, "
              "true to what just happened; don't repeat yourself. Only the words you say, no quotes. If "
              "you'd rather stay quiet, reply with just: (quiet)")


def clean_line(text):
    text = re.sub(r"\s+", " ", (text or "").strip().strip('"').strip("“”").strip())
    text = text.replace(" — ", ", ").replace("—", ", ").replace(" - ", ", ")
    if not text or "(quiet)" in text.lower() or len(text) > 160:
        return ""
    return text


class Table:
    """The one game stone. Every method is safe to call from any viewer's thread."""

    def __init__(self, speak=None, record=None, clock=time.time):
        self.lock = threading.Lock()
        self.t = None              # the game on the stone (None: free)
        self.speak = speak         # speak(system, prompt, max_tokens, json_mode) -> text or None (no allowance left)
        self.record = record       # record(table): the end of a game, for his memory
        self.clock = clock
        self.today = []            # games ended today: {game, name, result}
        self.today_date = keeper_date()

    # ---------------------------------------------------------------- what every viewer sees
    def view(self, sid):
        with self.lock:
            self._expire()
            t = self.t
            if not t:
                return {"table": None, "me": "free"}
            public = {k: t[k] for k in ("id", "game", "name", "status", "first", "moves", "result",
                                        "strength", "reason")}
            public["lines"] = t["lines"][-6:]
            public["speaking"] = t["speaking"]
            return {"table": public, "me": "player" if sid == t["sid"] else "watcher"}

    def seen(self, sid):
        with self.lock:
            if self.t and self.t["sid"] == sid:
                self.t["seen"] = self.clock()

    # ---------------------------------------------------------------- asking him
    def invite(self, sid, name, game, state, identity, games_memory=None):
        """A visitor asks him to play. Returns (ok, message for the visitor)."""
        if game not in GAMES:
            return False, "That game isn't at the stone."
        name = name if name and NAME.match(name) else ""
        no = world_says_no(state)
        with self.lock:
            self._expire()
            if self.t:
                return False, NO_LINES["busy"]
            if no:
                return False, NO_LINES[no]
            now = self.clock()
            self.t = {"id": uuid.uuid4().hex[:10], "sid": sid, "name": name, "game": game, "status": "asking",
                      "first": None, "moves": [], "lines": [], "result": None, "reason": "",
                      "strength": strength(state, game, games_memory), "since": now, "seen": now,
                      "spoke_at": 0, "spoke_n": 0, "speaking": False, "recorded": False, "started": False}
            table_id = self.t["id"]
        self._roll_day()
        threading.Thread(target=self._decide, args=(table_id, state, identity), daemon=True).start()
        return True, "You call over the wall. He looks up."

    def _decide(self, table_id, state, identity):
        with self.lock:
            t = self.t
            if not t or t["id"] != table_id:
                return
            t["coin"] = "visitor" if uuid.uuid4().int % 2 else "rooken"   # (tossed before he's asked, so what he says can be right about it)
            prompt = choice_prompt(state, t["game"], t["name"], self.today, t["coin"])
            system = persona(identity) + "\n\n" + setting(t["name"], t["game"])
        reply = self.speak(system, prompt, CHOICE_TOKENS, True) if self.speak else None
        play, line = None, ""
        if reply:
            try:
                data = json.loads(re.search(r"\{[\s\S]*\}", reply).group(0))
                play = data.get("play") is True or str(data.get("play")).lower() == "true"
                line = clean_line(str(data.get("line") or ""))
            except (AttributeError, ValueError):
                play = None
        with self.lock:
            t = self.t
            if not t or t["id"] != table_id or t["status"] != "asking":
                return
            now = self.clock()
            if play is None:   # no answer could be had (his allowance, or the AI is down): no game, no guess
                t.update(status="declined", reason="quiet", since=now)
                return
            if line:
                t["lines"].append({"text": line, "n": 0, "at": now, "id": uuid.uuid4().hex[:6]})
            if play:
                t.update(status="playing", since=now, first=t["coin"], spoke_at=now)
            else:
                t.update(status="declined", reason="choice", since=now)

    # ---------------------------------------------------------------- moves
    def move(self, sid, n, move, side, moment="", board="", end=None):
        """A move (the visitor's, or his from the player's browser). end: 'visitor' / 'rooken' / 'draw'
        when the move ends the game. Returns True if taken."""
        with self.lock:
            t = self.t
            if not t or t["sid"] != sid or t["status"] != "playing" or n != len(t["moves"]):
                return False
            turn = ("visitor", "rooken")[(n + (t["first"] == "rooken")) % 2]
            if side != turn or not self._valid(t, move) or len(t["moves"]) >= 400:
                return False
            now = self.clock()
            t["moves"].append(move)
            t["seen"] = now
            if end in ("visitor", "rooken", "draw"):
                t.update(status="over", since=now,
                         result={"visitor": "lost", "rooken": "won", "draw": "drew"}[end])
                moment = "draw" if end == "draw" else "win"
                self._finish()
            due = (moment in LOUD or (moment == "threat" and side == "rooken")
                   or len(t["moves"]) - t["spoke_n"] >= GAMES[t["game"]]["every"])
            ending = t["status"] == "over"
            if due and (ending or (not t["speaking"] and now - t["spoke_at"] >= MIN_GAP)):
                t["speaking"] = True
                args = (t["id"], len(t["moves"]), moment, board, side)
            else:
                args = None
        if args:
            threading.Thread(target=self._say, args=(*args, self._state_now, self._identity_now), daemon=True).start()
        return True

    _state_now, _identity_now = {}, {}

    def context(self, state, identity):
        """The app hands in his latest state and character sheet each run (for his lines)."""
        self._state_now, self._identity_now = state, identity

    def start_line(self, sid):
        """His first words once he's sat down at the stone (the player's page says when)."""
        with self.lock:
            t = self.t
            if not t or t["sid"] != sid or t["status"] != "playing" or t["moves"] or t["started"]:
                return
            t["started"] = True
            if t["lines"] or t["speaking"]:   # he already said something when he agreed
                return
            t["speaking"] = True
            args = (t["id"], 0, "start", "", "")
        threading.Thread(target=self._say, args=(*args, self._state_now, self._identity_now), daemon=True).start()

    def _say(self, table_id, n, moment, board, mover, state, identity):
        with self.lock:
            t = self.t
            if not t or t["id"] != table_id:
                return
            system = persona(identity) + "\n\n" + setting(t["name"], t["game"])
            prompt = line_prompt(t, moment, board or "(empty)", mover, state)
            asked = self.clock()
        text = ""
        try:
            reply = self.speak(system, prompt, LINE_TOKENS, False) if self.speak else None
            text = clean_line(reply or "")
        finally:
            with self.lock:
                t = self.t
                if t and t["id"] == table_id:
                    t["speaking"] = False
                    t["spoke_n"] = max(t["spoke_n"], n)
                    late = self.clock() - asked > STALE or len(t["moves"]) > n + 1
                    if text and (not late or moment in ("win", "draw")):
                        t["lines"].append({"text": text, "n": n, "at": self.clock(), "id": uuid.uuid4().hex[:6]})
                        t["spoke_at"] = self.clock()

    def leave(self, sid):
        with self.lock:
            t = self.t
            if not t or t["sid"] != sid:
                return
            if t["status"] == "playing" and t["moves"]:
                t.update(status="over", result="left", since=self.clock())
                self._finish()
            else:
                self.t = None

    # ---------------------------------------------------------------- housekeeping
    def _valid(self, t, move):
        g = GAMES[t["game"]]
        if t["game"] == "tictactoe":
            return isinstance(move, int) and 0 <= move < g["cells"] and move not in t["moves"]
        return len(json.dumps(move)) < 60

    def _finish(self):
        t = self.t
        if t["recorded"]:
            return
        t["recorded"] = True
        self._roll_day()
        self.today.append({"game": GAMES[t["game"]]["name"], "name": t["name"], "result": t["result"]})
        if self.record:
            snapshot = {k: t[k] for k in ("game", "name", "result", "moves")}
            threading.Thread(target=self.record, args=(snapshot,), daemon=True).start()

    def _roll_day(self):
        if self.today_date != keeper_date():
            self.today_date, self.today = keeper_date(), []

    def _expire(self):
        t = self.t
        if not t:
            return
        now = self.clock()
        if t["status"] in LINGER and now - t["since"] > LINGER[t["status"]]:
            self.t = None
        elif t["status"] == "asking" and now - t["since"] > ASK_GONE:
            self.t = None
        elif t["status"] == "playing" and now - t["seen"] > PLAYER_GONE:
            if t["moves"]:
                t.update(status="over", result="left", since=now)
                self._finish()
            else:
                self.t = None


def visit_item(snapshot):
    """The Visit run's item for a finished game: game:result:name:moves (result from his side)."""
    name = snapshot["name"] if NAME.match(snapshot.get("name") or "") else "-"
    return f"{snapshot['game']}:{snapshot['result']}:{name}:{len(snapshot['moves'])}"


ITEM = re.compile(r"^([a-z]+):(won|lost|drew|left):([^\W\d_]{2,16}|-):(\d{1,3})$")


def parse_item(item):
    m = ITEM.match(item or "")
    if not m or m.group(1) not in GAMES:
        return None
    return {"game": m.group(1), "result": m.group(2), "name": "" if m.group(3) == "-" else m.group(3),
            "moves": int(m.group(4))}


class Allowance:
    """Game talk's own daily tokens, per model job (kept in the app's memory; a restart forgets them,
    which can only let a little more through on a restart day, well inside the room under Groq's limit)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.date, self.used = keeper_date(), {"main": 0, "check": 0}

    def pick(self):
        with self.lock:
            if self.date != keeper_date():
                self.date, self.used = keeper_date(), {"main": 0, "check": 0}
            for job in ("main", "check"):
                if self.used[job] < GAMES_BUDGET[job]:
                    return job
            return None

    def spend(self, job, tokens):
        with self.lock:
            self.used[job] = self.used.get(job, 0) + tokens
