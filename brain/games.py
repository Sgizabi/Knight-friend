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
import random
import re
import threading
import time
import uuid

# The switch: the Games tab stays hidden until every game is in (keeper, 2026-12-04). Until then it shows
# only with ?games in the home page's address (for trying it on the live app). Release: set True here,
# and GAMES_OPEN in docs/keep.html (the stone's label).
OPEN = True

GAMES = {
    # skill: how well he plays it fresh and rested; every: a line about this often (moves) when nothing stands out;
    # sides: what each side is called (side 0 moves first), for telling him which he plays
    "tictactoe": {"name": "tic-tac-toe", "skill": .8, "every": 4, "max_moves": 9,
                  "marks": ("X", "O"), "cells": 9},
    "morris": {"name": "nine men's morris", "skill": .75, "every": 7, "max_moves": 200,
               "sides": ("dark stones", "pale stones")},
    "draughts": {"name": "draughts", "skill": .72, "every": 8, "max_moves": 300, "sides": ("dark", "pale")},
    "chess": {"name": "chess", "skill": .66, "every": 10, "max_moves": 400, "sides": ("white pieces", "black pieces")},
    "hnefatafl": {"name": "hnefatafl", "skill": .66, "every": 9, "max_moves": 300, "sides": ("attackers", "defenders, with the king")},
    "foxgeese": {"name": "fox and geese", "skill": .7, "every": 7, "max_moves": 300, "sides": ("geese", "fox")},
    "tali": {"name": "tali (knucklebones)", "skill": .8, "every": 6, "max_moves": 400},
    "hundreds": {"name": "hundreds", "skill": .78, "every": 6, "max_moves": 400},
}
RULES = {   # the rules card on the Games tab (the board over the keep has the same, from docs/games.js)
    "tictactoe": "**Goal:** three of your marks in a row: across, down or corner to corner.\n\n"
                 "- Whoever goes first draws X; the other draws O. A coin decides who starts.\n"
                 "- Take turns chalking one empty square.\n"
                 "- Three in a row wins. A full board with no row is a draw.\n\n"
                 "*With careful play on both sides it is always a draw, so it comes down to who slips first. "
                 "He slips more when he's tired or low.*",
    "morris": "**Goal:** make mills (three of your stones in a row along a line) to take his stones. Bring him down "
              "to two, or leave him no move.\n\n"
              "- Each side has nine stones. A coin decides who plays dark; dark goes first.\n"
              "- First, take turns placing a stone on any empty point.\n"
              "- Make a mill and you take one of his stones: any not in a mill of his own, unless all of them are.\n"
              "- Once all are placed, take turns sliding a stone along a line to the next empty point.\n"
              "- Down to three stones, you fly: a stone may jump to any empty point.\n"
              "- Two stones left, or no move to make, and you lose. Fifty moves without a mill once all are placed is a draw.\n\n"
              "*To move: click a stone, then where it goes; after a mill, click the stone you take.*",
    "draughts": "**Goal:** take all his pieces, or leave him without a move.\n\n"
                "- A coin decides who plays dark; dark moves first.\n"
                "- A piece moves one square diagonally forward, on the dark squares.\n"
                "- Jump an enemy piece next to you, onto the empty square beyond, to take it; keep jumping while you "
                "can. Plain pieces only jump forward. When you can take, you must.\n"
                "- Reach the far row and your piece is crowned a king: it moves and jumps backward too.\n"
                "- Fifty moves in a row with only kings moving and nothing taken is a draw.\n\n"
                "*To move: click a piece, then the square it goes to (for a run of jumps, each landing in turn).*",
    "chess": "**Goal:** checkmate his king: attack it so that no move can save it.\n\n"
             "- A coin decides who plays white; white moves first.\n"
             "- King: one square any way. Queen: as far as it likes in a straight line or diagonally. Rook: straight. "
             "Bishop: diagonally. Knight: an L, two squares then one to the side, jumping over anything in the way. "
             "Pawn: one square forward (two from its starting square), and it takes one square diagonally forward.\n"
             "- Move onto an enemy piece to take it. Only the knight jumps; the others stop at the first piece in their way.\n"
             "- An attacked king is in check: get it out at once, and never move into check. In check with no way out "
             "is checkmate.\n"
             "- Castling: the king steps two squares toward a rook, and the rook hops over to its other side. Only if "
             "neither has moved, nothing stands between them, and the king is not in check, crossing an attacked square "
             "or landing on one.\n"
             "- En passant: a pawn that steps two squares and lands beside an enemy pawn can be taken by it as if it had "
             "stepped one, on the very next move only.\n"
             "- A pawn reaching the far row becomes a queen, rook, bishop or knight: your choice.\n"
             "- Draws: no legal move while not in check (stalemate), the same position three times, fifty moves each "
             "without a capture or a pawn move, or too few pieces left to mate.\n\n"
             "*To move: click a piece, then its square (to castle, move the king two squares). Before every move, ask "
             "what his last move attacks.*",
    "hnefatafl": "**Goal:** the defenders win by getting their king to a corner square. The attackers win by "
                 "capturing the king.\n\n"
                 "- A coin decides who plays the attackers (24 pieces round the edges); the attackers move first. The "
                 "other side has the king, on the throne in the middle, and 12 defenders.\n"
                 "- Every piece, the king too, moves in a straight line along a row or column, as far as it likes, but "
                 "never jumps.\n"
                 "- Only the king may stop on the throne or a corner square. Any piece may pass over the empty throne.\n"
                 "- Take an enemy piece by closing it in between two of yours along a row or column. A corner, or the "
                 "empty throne, counts as one of yours. The king helps his side take. Moving in between two enemies "
                 "is safe.\n"
                 "- The king is captured when attackers close him in on all four sides, or on three and the empty "
                 "throne. On the board's edge he can't be captured.\n"
                 "- A side with no move left loses. The same position three times, or a very long game (300 moves), "
                 "is a draw.\n\n"
                 "*To move: click a piece, then its square. Attackers: guard the squares round the corners before "
                 "chasing the king. Defenders: open two roads at once; they can only block one.*",
    "foxgeese": "**Goal:** the geese win by hemming the fox in so it can't move. The fox wins by taking five of the "
                "thirteen geese: then there are too few to hem him in.\n\n"
                "- A coin decides who plays the geese; the geese move first.\n"
                "- A goose moves one point along a line, forward or sideways, never back.\n"
                "- The fox moves one point along a line, any way. Or it jumps a goose next to it, onto the empty "
                "point beyond, and takes it; once jumping, it keeps jumping while it can.\n"
                "- Nobody can take the fox. If the geese are left with no move at all, they lose.\n"
                "- Fifty moves with nothing taken and no goose stepping forward is a draw.\n\n"
                "*To move: click a piece, then where it goes.*",
    "tali": "**Goal:** be the first to bank 100 points.\n\n"
            "- A coin decides who throws first.\n"
            "- On your turn, throw the four bones. Each lands on 1, 3, 4 or 6 (3 and 4 most often), and the throw "
            "adds to your turn's points.\n"
            "- Then throw again, or stop and bank the turn's points.\n"
            "- Any 1 in a throw is the dog: the turn's points are lost and the turn passes.\n"
            "- Venus, all four sides different (1, 3, 4 and 6), beats the dog and doubles the turn's points.\n\n"
            "*The bones and the named throws, Venus and the dog, are Roman; the scoring is a simple house game "
            "on top. The longer you throw, the likelier the dog comes.*",
    "hundreds": "**Goal:** bank 3000 points first, then hold on to the lead.\n\n"
                "- A coin decides who throws first.\n"
                "- On your turn, throw all six dice. From each throw, set aside at least one die that scores. Then "
                "throw the rest again, or stop and bank the turn's points.\n"
                "- What scores (only dice from the same throw count together): a 1 is 100, a 5 is 50. Three of a "
                "kind is 100 times the number (three 1s: 1000). Each die past three doubles it (four 4s: 800). "
                "1-2-3-4-5-6 in one throw: 1500. Three pairs: 750.\n"
                "- A throw with nothing in it that scores is a bust: the turn's points are lost and the turn passes.\n"
                "- Set aside all six, every one scoring, and you throw all six again, the points still riding.\n"
                "- Bank 3000 or more and the other player gets one last turn to beat your score. Then the higher "
                "score wins.\n\n"
                "*An old tavern game with many names and many house rules; these are the stone's. The fewer dice you "
                "throw, the likelier a bust: with one die, two times in three. To play: click the dice you set aside, "
                "then Throw or Bank.*",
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
GAME_MOMENTS = {   # moments that read differently in a game (the same keys as that game's moment() in docs/games.js)
    "morris": {
        "mill": ("You made a mill and took one of their stones.", "{who} made a mill and took one of your stones."),
        "three": ("You took a stone: they're down to three and can fly now.",
                  "{who} took a stone: you're down to three and can fly now."),
        "missed_mill": ("You could have closed a mill and didn't.", "{who} could have closed a mill and didn't."),
        "missed_block": ("You left their mill open: they can close it next move.",
                         "{who} left your mill open: you can close it next move."),
        "block": ("You blocked their mill just in time.", "{who} blocked your mill just in time."),
        "fork": ("You've set up two mills at once: they can only stop one.",
                 "{who} set up two mills at once: you can only stop one."),
        "threat": ("You can close a mill with your next move.", "{who} can close a mill with their next move."),
    },
    "draughts": {
        "capture": ("You jumped one of their pieces.", "{who} jumped one of your pieces."),
        "multi": ("You took several of their pieces in one run of jumps.", "{who} took several of your pieces in one run of jumps."),
        "crown": ("Your piece reached the far row: it's a king now.", "{who}'s piece reached the far row: it's a king now."),
        "open": ("You left a piece where they can jump it.", "{who} left a piece where you can jump it."),
    },
    "chess": {
        "check": ("You put their king in check.", "{who} put your king in check."),
        "capture": ("You took one of their pieces.", "{who} took one of your pieces."),
        "queen": ("You took their queen.", "{who} took your queen."),
        "fork": ("Your piece attacks two of theirs at once: they can only save one.",
                 "{who}'s piece attacks two of yours at once: you can only save one."),
        "hang": ("You left one of your pieces where they can take it.", "{who} left one of their pieces where you can take it."),
        "castle": ("You castled, tucking your king away.", "{who} castled, tucking their king away."),
        "promote": ("Your pawn reached the far row and became a new piece.",
                    "{who}'s pawn reached the far row and became a new piece."),
        "missed_mate": ("You had checkmate in one move and missed it.", "{who} had checkmate in one move and missed it."),
    },
    "hnefatafl": {
        "capture": ("You closed in one of their pieces and took it.", "{who} closed in one of your pieces and took it."),
        "multi": ("You took several of their pieces with one move.", "{who} took several of your pieces with one move."),
        "road": ("You moved your own king: it now has a clear road to a corner, so {who} has to block it.",
                 "{who} moved their king: it now has a clear road to a corner, so you have to block it."),
        "two_roads": ("You moved your own king: it now has clear roads to two corners at once, and {who} can only block one.",
                      "{who} moved their king: it now has clear roads to two corners at once, and you can only block one."),
        "missed_block": ("You (the attackers) left {who}'s king a clear road to a corner: it can escape next move.",
                         "{who} (the attackers) left your own king a clear road to a corner: it can escape next move."),
        "block": ("You (the attackers) blocked {who}'s king's road to a corner just in time.",
                  "{who} (the attackers) blocked your own king's road to a corner just in time."),
        "hemmed": ("Your attackers have {who}'s king shut in on three sides: one more and it's captured.",
                   "{who}'s attackers have your own king shut in on three sides: one more and it's captured."),
        "missed_win": ("You had a winning move and missed it.", "{who} had a winning move and missed it."),
    },
    "foxgeese": {
        "capture": ("Your fox jumped one of their geese.", "{who}'s fox jumped one of your geese."),
        "multi": ("Your fox took several geese in one run of jumps.", "{who}'s fox took several of your geese in one run of jumps."),
        "cornered": ("Your geese have the fox nearly hemmed in: it has one move left.",
                     "{who}'s geese have your fox nearly hemmed in: it has one move left."),
        "open": ("You left a goose where the fox can jump it.", "{who} left a goose where your fox can jump it."),
    },
    "tali": {
        "venus": ("You threw Venus: your turn's points doubled.", "{who} threw Venus: their turn's points doubled."),
        "dog": ("Your own throw came up with a 1 (the dog), so you lost your turn's points.",
                "{who}'s throw came up with a 1 (the dog), so they lost their turn's points."),
        "dog_big": ("Your own throw came up with a 1 (the dog), so you lost the big pile of points you'd built this turn.",
                    "{who}'s throw came up with a 1 (the dog), so they lost the big pile of points they'd built this turn."),
        "bank": ("You stopped and banked your points.", "{who} stopped and banked their points."),
        "big": ("You've piled up a lot of points this turn and threw again.",
                "{who} has piled up a lot of points this turn and keeps throwing."),
    },
    "hundreds": {
        "bust": ("Nothing in your own throw scored (a bust), so you lost your turn's points.",
                 "Nothing in {who}'s throw scored (a bust), so they lost their turn's points."),
        "bust_big": ("Nothing in your own throw scored (a bust), so you lost the big pile of points you'd built this turn.",
                     "Nothing in {who}'s throw scored (a bust), so they lost the big pile of points they'd built this turn."),
        "sweep": ("Every die you set aside scored, so you threw all six again with your points still riding.",
                  "Every die {who} set aside scored, so they threw all six again with their points still riding."),
        "great": ("Your own throw came up big: a thousand points or more in it.",
                  "{who}'s throw came up big: a thousand points or more in it."),
        "bank": ("You stopped and banked a good pile of points.", "{who} stopped and banked a good pile of points."),
        "reach": ("You banked past 3000: {who} gets one last turn to beat your score.",
                  "{who} banked past 3000: you get one last turn to beat their score."),
        "big": ("You've piled up over a thousand points this turn and threw again.",
                "{who} has piled up over a thousand points this turn and keeps throwing."),
    },
}


def moment_text(game, key):
    return (GAME_MOMENTS.get(game) or {}).get(key) or MOMENTS.get(key)


LOUD = {"win", "draw", "fork", "missed_block", "missed_win", "mill", "three", "missed_mill", "multi", "crown",
        "cornered", "venus", "dog_big", "bust_big", "sweep", "great", "reach", "queen", "hang", "promote", "missed_mate", "road", "two_roads", "hemmed"}   # always worth a line (if he wants one)
GAMES_BUDGET = {"main": 40000, "check": 45000}   # tokens a day for his talk with visitors (the game stone and the fire
                                                 # share it, see fireside.py), per model: his own model fits in the room his
                                                 # self-cap leaves under Groq's limit; the checker's model has plenty more room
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


# ---------------------------------------------------------------- tali: the throws are rolled here
TALI_FACES, TALI_WEIGHTS, TALI_GOAL = (1, 3, 4, 6), (1, 4, 4, 1), 100
_dice = random.SystemRandom()


def tali_roll():
    return _dice.choices(TALI_FACES, weights=TALI_WEIGHTS, k=4)


def tali_kind(r):
    return "venus" if sorted(r) == [1, 3, 4, 6] else "dog" if 1 in r else "plain"


def tali_state(moves):
    """The same reckoning as tali.play in docs/games.js: scores, the turn's points, whose turn (0: who threw first)."""
    score, pts, turn, last = [0, 0], 0, 0, None
    for m in moves:
        if m.get("a") == "stop":
            score[turn] += pts
            last = {"stop": True, "banked": pts}
            pts, turn = 0, 1 - turn
            continue
        r = m["r"]
        kind, total = tali_kind(r), sum(r)
        last = {"r": r, "kind": kind, "sum": total, "lost": pts if kind == "dog" else 0}
        if kind == "dog":
            pts, turn = 0, 1 - turn
        else:
            pts = (pts + total) * 2 if kind == "venus" else pts + total
    winner = next((i for i in (0, 1) if score[i] >= TALI_GOAL), None)
    return {"score": score, "pts": pts, "turn": turn, "last": last, "winner": winner, "over": winner is not None}


def tali_moment(before, move, after):
    if after["winner"] is not None:
        return "win"
    last = after["last"]
    if move.get("a") == "stop":
        return "bank" if last["banked"] >= 30 else ""
    if last["kind"] == "venus":
        return "venus"
    if last["kind"] == "dog":
        return "dog_big" if last["lost"] >= 25 else "dog"
    return "big" if after["pts"] >= 40 and before["pts"] < 40 else ""


def tali_board(state, his):
    faces = ", ".join(str(f) for f in state["last"]["r"]) if (state["last"] or {}).get("r") else ""
    return (f"Scores (first to {TALI_GOAL}): you {state['score'][his]}, the visitor {state['score'][1 - his]}. "
            + (f"Last throw: {faces}. " if faces else "")
            + f"{'Your' if state['turn'] == his else 'Their'} turn, {state['pts']} points riding on it.")


# ---------------------------------------------------------------- hundreds: rolled here too
HD_GOAL = 3000


def hd_score(faces):
    """What these dice score together (the same as hdScore in docs/games.js): 0 unless every one counts."""
    c = [0] * 7
    for f in faces:
        c[f] += 1
    s, every = 0, True
    for f in range(1, 7):
        if c[f] >= 3:
            s += (1000 if f == 1 else f * 100) * 2 ** (c[f] - 3)
        elif f == 1:
            s += c[f] * 100
        elif f == 5:
            s += c[f] * 50
        elif c[f]:
            every = False
    if len(faces) == 6:
        if all(n == 1 for n in c[1:]):
            return 1500
        if all(n % 2 == 0 for n in c):
            return max(s if every else 0, 750)
    return s if every else 0


def hd_best(faces):
    return max((hd_score([f for i, f in enumerate(faces) if m >> i & 1]) for m in range(1, 1 << len(faces))), default=0)


def hundreds_roll(n):
    return [_dice.randint(1, 6) for _ in range(n)]


def hundreds_state(moves):
    """The same reckoning as hundreds.play in docs/games.js: scores, the turn's points, whose turn, the dice
    of the last throw still in play (None at the start of a turn), who got to the goal first (chase: the
    other side has one last turn), and whether it's over."""
    score, pts, turn, dice, last, chase, done = [0, 0], 0, 0, None, None, None, False
    for m in moves:
        kept = [dice[i] for i in m["keep"]] if dice else []
        pts += hd_score(kept)
        if m["a"] == "stop":
            score[turn] += pts
            done = chase is not None
            reached = not done and score[turn] >= HD_GOAL
            chase = turn if reached else chase
            last = {"stop": True, "banked": pts, "reached": reached}
            pts, turn, dice = 0, 1 - turn, None
            continue
        best = hd_best(m["r"])
        last = {"r": m["r"], "best": best, "sweep": bool(dice) and len(kept) == len(dice), "lost": 0 if best else pts}
        if best:
            dice = m["r"]
        else:
            done = chase is not None
            pts, turn, dice = 0, 1 - turn, None
    winner = (0 if score[0] > score[1] else 1 if score[1] > score[0] else None) if done else None
    return {"score": score, "pts": pts, "turn": turn, "dice": dice, "last": last, "chase": chase,
            "over": done, "winner": winner}


def hundreds_keep_ok(state, move):
    """Set aside nothing at the start of a turn; after a throw, at least one die of it, all of them scoring."""
    keep, dice = move["keep"], state["dice"]
    if dice is None:
        return move["a"] == "throw" and not keep
    return bool(keep) and keep[-1] < len(dice) and hd_score([dice[i] for i in keep]) > 0


def hundreds_moment(before, move, after):
    if after["over"]:
        return "win"
    last = after["last"]
    if move["a"] == "stop":
        return "reach" if last["reached"] else "bank" if last["banked"] >= 500 else ""
    if not last["best"]:
        return "bust_big" if last["lost"] >= 400 else "bust"
    if last["best"] >= 1000:
        return "great"
    if last["sweep"]:
        return "sweep"
    return "big" if after["pts"] >= 1000 > before["pts"] else ""


def hundreds_board(state, his):
    last, bits = state["last"] or {}, []
    mover = state["turn"] if last.get("r") and last["best"] else 1 - state["turn"]   # (a bust or a bank passes the turn)
    whose = "Your own" if mover == his else "Their"
    if last.get("r"):
        bits.append(f"{whose} last throw: {', '.join(map(str, last['r']))}"
                    + (f" (worth up to {last['best']} if the best dice are set aside). " if last["best"] else
                       ": nothing in it scored, a bust. "))
    elif last.get("stop"):
        bits.append(f"{'You' if mover == his else 'They'} just banked {last['banked']} points. ")
    chase = state["chase"]
    if chase is not None and not state["over"]:
        bits.append(f"{'You' if chase == his else 'They'} got to {HD_GOAL} first, so {'they get' if chase == his else 'you get'} "
                    f"one last turn to beat {state['score'][chase]}. ")
    return (f"Scores (to {HD_GOAL}): you {state['score'][his]}, the visitor {state['score'][1 - his]}. "
            + "".join(bits)
            + f"{'Your' if state['turn'] == his else 'Their'} turn, {state['pts']} points riding on it"
            + (f", {len(state['dice'])} dice in play." if state["dice"] else "."))


NO_LINES = {   # (shown by the page, not said by him: he never hears the ask)
    "asleep": "He's asleep. The stone will wait until he wakes.",
    "being": "Something is about the keep. He has no mind for games just now.",
    "spent": "He's worn right out. Maybe after some rest.",
    "busy": "Someone is already playing at the stone. You can watch.",
}


def invitation_choice(value):
    """Only an explicit yes or no is a choice. A missing or garbled answer stays quiet."""
    return {"true": True, "false": False}.get(str(value).lower())


def practice(row):
    """What his games of one kind have taught him: a loss teaches twice what a win or a draw does; at most +.08
    (about 20 games' worth: past that, practice alone doesn't make him better)."""
    row = row or {}
    lost = row.get("lost", 0)
    return min(.08, max(0, row.get("played", 0) - lost) * .004 + lost * .008)


def person(row, name):
    """His record at one game with a visitor of this name (from his side: won = he won), or None. Names
    aren't checked (anyone can type 'Ada'), so it's only ever as true as the names people give."""
    return ((row or {}).get("people") or {}).get((name or "").lower()) if name else None


def care(row, name):
    """A visitor by this name has beaten him at this game twice or more: he takes a little more care (at
    most +.03, under what rest and mood can do)."""
    lost = (person(row, name) or {}).get("lost", 0)
    return 0 if lost < 2 else min(.03, .0075 * lost)


def record_text(row, game, name):
    """His record with this visitor at this game, for his choice and his lines ('' for no name)."""
    if not name:
        return ""
    rec = person(row, name)
    if not rec or not sum(rec.get(k, 0) for k in ("won", "lost", "drew", "left")):
        return f"As far as you know, nobody called {name} has played {GAMES[game]['name']} with you before."
    bits = [f"you won {rec.get('won', 0)}", f"they won {rec.get('lost', 0)}"]
    if rec.get("drew"):
        bits.append(f"{rec['drew']} drawn")
    if rec.get("left"):
        bits.append(f"{rec['left']} they left unfinished")
    return f"Someone called {name} has played {GAMES[game]['name']} with you before: " + ", ".join(bits) + "."


def strength(state, game, games_memory=None, name=""):
    """How well he plays right now, 0-1: his skill, what practice has taught him, care against someone who
    keeps beating him, then rest and mood."""
    row = (games_memory or {}).get(game) or {}
    base = GAMES[game]["skill"] + practice(row) + care(row, name)
    rest = (state.get("needs") or {}).get("rest", 70)
    mood = (state.get("plan") or {}).get("mood", "content")
    lift = {"absorbed": .05, "proud": .02, "curious": .02, "delighted": .02, "content": 0, "amused": 0,
            "wistful": -.03, "melancholy": -.04, "lonely": -.02, "restless": -.06, "frustrated": -.07,
            "sleepy": -.1}.get(mood, 0)
    return round(max(.25, min(.97, base * (.55 + .45 * rest / 100) + lift)), 3)


def persona(identity):
    """Who he is, short (as in knight.who_am_i, without the long keep description)."""
    lines = [f"You are {identity.get('name', 'the knight')} {identity.get('epithet', '')}".rstrip() + ", a knight "
             "who lives in a stone keep, with no memory of who you were before.",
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
    return (f"Visitors stay outside your walls (unless you let one in to sit by your fire); they look in from outside. {who} is standing on the road "
            f"side of your courtyard's low south wall. Between you, on the wall, is the flat game stone "
            f"where you play visitors. You sit on an upturned bucket on your side. The game is "
            f"{GAMES[game]['name']}.")


def first_words(game, rooken_first):
    """'you go first' / 'you play the geese (the geese go first)': what the coin said, from his side."""
    sides = GAMES[game].get("sides")
    if not sides:
        return "you go" if rooken_first else "they go"
    mine = sides[0 if rooken_first else 1]
    return f"you play the {mine} ({sides[0]} go{'es' if sides[0] == 'dark' else ''} first)"


def choice_prompt(state, game, name, today, first, record=""):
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
            + (f"{record}\n" if record else "")
            + f"(If you play, a coin says {first_words(game, first == 'rooken')}{'' if GAMES[game].get('sides') else ' first'}.)\n"
            "Whether you play is up to you; either is fine. Answer as JSON: "
            '{"play": true or false, "line": "what you say to them over the wall, one short sentence"}')


# The board in words comes from the player's own browser (docs/games.js, describe()), so it could say anything.
# Only that game's own fixed wording gets to him: these patterns must match the whole of it, or it is dropped.
# Change describe() and these together (reliability_test checks real boards from docs/games.js against them).
_CH = r"(?:pawn|knight|bishop|rook|queen|king)"
_CHS, _TFS = r"[a-h][1-8]", r"[a-k](?:1[01]|[1-9])"
_CH_LIST = rf"(?:nothing|(?:a|\d) {_CH}s?(?:, (?:a|\d) {_CH}s?){{0,4}})"
_MM_HOW = r"(?:\d on the board and \d still to place|down to 3, flying|\d on the board)"
_DR_HOW = r"\d{1,2}(?: \(\d{1,2} kings?\))?"
BOARD_WORDS = {
    "tictactoe": r"(?: [XO.] \| [XO.] \| [XO.]\n){3}\(You draw [XO], the visitor draws [XO]\. The top row is the one nearest you\.\)",
    "morris": rf"Your stones \((?:dark|pale) stones\): {_MM_HOW}\. The visitor's \((?:dark|pale) stones\): {_MM_HOW}\."
              r"(?: You have a mill ready to close\.)?(?: The visitor has a mill ready to close\.)?",
    "draughts": rf"Your pieces \((?:dark|pale)\): {_DR_HOW}\. The visitor's \((?:dark|pale)\): {_DR_HOW}\."
                r"(?: (?:You|The visitor) must jump next\.)?",
    "foxgeese": r"You play the (?:geese|fox); the visitor plays the (?:geese|fox)\. \d{1,2} geese left "
                r"\(the fox wins if it brings them down to \d\)\. The fox has \d{1,2} moves?(?:, and could jump a goose)?\.",
    "chess": rf"You play (?:white|black)\. Besides the kings, you have {_CH_LIST}; the visitor has {_CH_LIST}\. "
             r"(?:You are \d{1,3} points? (?:ahead|behind) in material \(pawn 1, knight or bishop 3, rook 5, queen 9\)\.|Material is even\.)"
             rf"(?: Last move: (?:your|their) (?:king castled on the (?:king|queen)'s side|{_CH} from {_CHS} to {_CHS})"
             rf"(?:, taking (?:your|their) {_CH})?(?:, and it became a {_CH})?\."
             rf"(?: That {_CH} now attacks (?:your|their) {_CH} on {_CHS}(?: and (?:your|their) {_CH} on {_CHS}){{0,15}}\.)?)?"
             r"(?: (?:Your|Their) king is in check\.)?",
    "hnefatafl": r"You play the (?:attackers|defenders and their king); the visitor plays the (?:attackers|defenders and their king)\. "
                 r"Attackers left: \d{1,2} of 24\. Defenders left: \d{1,2} of 12, besides the king\. "
                 rf"The king is on {_TFS}(?: \(the throne\))?, \d{{1,2}} squares from the nearest corner"
                 r"(?:, on the board's edge, where he can't be captured\.|, shut in on \d of his four sides \(all four captures him\)\.)"
                 r"(?: The king has a clear road to (?:two corners|a corner)\.)?"
                 rf"(?: Last move: (?:your|their) (?:attacker|defender|king) from {_TFS} to {_TFS}"
                 r"(?:, taking (?:one|\d) of (?:theirs|yours))?\.)?",
}
_WHY = (r"(?: The game is over: (?:checkmate|stalemate|fifty moves without a capture or a pawn move|the same position three times"
        r"|too few pieces left to mate|a very long game|the king escaped to a corner|the king was captured"
        r"|the (?:defenders|attackers) had no move left)\.)?")
BOARD_WORDS = {g: re.compile(p + _WHY) for g, p in BOARD_WORDS.items()}


def board_words(game, text):
    """The board as the player's screen described it, if it is only that game's own wording; else ''."""
    text = str(text or "")
    return text if game in BOARD_WORDS and len(text) <= 900 and BOARD_WORDS[game].fullmatch(text) else ""


def line_prompt(table, moment, board, mover, state):
    g = GAMES[table["game"]]
    who = table["name"] or "the visitor"
    mood = (state.get("plan") or {}).get("mood", "content")
    said = [l["text"] for l in table["lines"]][-4:]
    if moment == "start":
        sides = g.get("sides")
        what = (f"You've just sat down at the stone; nobody has moved yet. "
                + (f"You play the {sides[0 if table['first'] == 'rooken' else 1]}; {'you' if table['first'] == 'rooken' else 'they'} go first."
                   if sides else f"{'You go' if table['first'] == 'rooken' else 'They go'} first."))
    elif moment in ("win", "draw"):
        what = {"drew": "The game is over: a draw.",
                "won": "The game is over: you won with that last move.",
                "lost": f"The game is over: {who} won with their last move."}.get(table.get("result"), "The game is over.")
    elif moment_text(table["game"], moment):
        what = moment_text(table["game"], moment)[mover != "rooken"].format(who=who)
    else:
        what = "You just made your move." if mover == "rooken" else f"{who} just made their move."
    sides = g.get("sides")
    yours = (f"You play the {sides[0 if table['first'] == 'rooken' else 1]}; {who} plays the "
             f"{sides[1 if table['first'] == 'rooken' else 0]}.\n") if sides and table.get("first") else ""
    return (f"TASK: say something at the game stone\n\n"
            f"Playing {g['name']} with {who}. {yours}Board now:\n{board}\n"
            f"What just happened: {what}\n"
            f"Your mood: {mood}.\n"
            + (f"{table['record']}\n" if table.get("record") else "")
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


def _tali_throw(before, move):
    if move["a"] == "stop":
        return {"a": "stop"} if before["pts"] > 0 else None
    return {"a": "throw", "r": tali_roll()}


def _hundreds_throw(before, move):
    if not hundreds_keep_ok(before, move):
        return None
    if move["a"] == "stop":
        return {"a": "stop", "keep": move["keep"]}
    left = len(before["dice"]) - len(move["keep"]) if before["dice"] else 6
    return {"a": "throw", "keep": move["keep"], "r": hundreds_roll(left or 6)}


# the dice games: reckoned on the server, which rolls every throw: (state, the move as rolled or None, moment, board)
DICE_GAMES = {"tali": (tali_state, _tali_throw, tali_moment, tali_board),
              "hundreds": (hundreds_state, _hundreds_throw, hundreds_moment, hundreds_board)}


class Table:
    """The one game stone. Every method is safe to call from any viewer's thread."""

    def __init__(self, speak=None, record=None, clock=time.time, check=None):
        self.check = check         # check(text) -> True if his line may be shown; no clear yes, no line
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
        name = name if name and NAME.fullmatch(name) else ""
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
                      "strength": strength(state, game, games_memory, name), "since": now, "seen": now,
                      "record": record_text((games_memory or {}).get(game), game, name),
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
            prompt = choice_prompt(state, t["game"], t["name"], self.today, t["coin"], t.get("record", ""))
            system = persona(identity) + "\n\n" + setting(t["name"], t["game"])
        reply = self.speak(system, prompt, CHOICE_TOKENS, True) if self.speak else None
        play, line = None, ""
        if reply:
            try:
                data = json.loads(re.search(r"\{[\s\S]*\}", reply).group(0))
                play = invitation_choice(data.get("play"))
                line = clean_line(str(data.get("line") or ""))
            except (AttributeError, ValueError):
                play = None
        line = line if line and play is not None and self._may_say(line) else ""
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
            dice = DICE_GAMES.get(t["game"])
            before = dice[0](t["moves"]) if dice else None
            turn = ("visitor", "rooken")[((before["turn"] if dice else n) + (t["first"] == "rooken")) % 2]
            if side != turn or not self._valid(t, move) or len(t["moves"]) >= 400:
                return False
            if dice:   # the throw is rolled here (no screen can choose it); what it meant is reckoned here too
                move = dice[1](before, move)
                if move is None:
                    return False
                after = dice[0](t["moves"] + [move])
                his = 0 if t["first"] == "rooken" else 1
                moment, board = dice[2](before, move, after), dice[3](after, his)
                end = (None if not after["over"] else "draw" if after["winner"] is None
                       else "rooken" if after["winner"] == his else "visitor")
            else:      # (from the player's screen: only what this game can mean, in its own words)
                moment = moment if isinstance(moment, str) and moment_text(t["game"], moment) else ""
                board = board_words(t["game"], board)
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
            text = text if text and self._may_say(text) else ""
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

    def _may_say(self, text):
        """Everyone on the page sees his lines, so each is checked first, like anything else of his that's public."""
        try:
            return bool(self.check) and self.check(text) is True
        except Exception:
            return False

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
        """The shape of a move (the rules themselves are kept by the game code on the player's screen)."""
        g, game = GAMES[t["game"]], t["game"]
        sq = lambda v, top: isinstance(v, int) and not isinstance(v, bool) and 0 <= v < top
        if game == "tictactoe":
            return isinstance(move, int) and 0 <= move < g["cells"] and move not in t["moves"]
        if not isinstance(move, dict) or len(json.dumps(move)) > 240:
            return False
        if game == "morris":
            return (set(move) <= {"to", "from", "take"} and sq(move.get("to"), 24)
                    and all(sq(move[k], 24) for k in ("from", "take") if k in move))
        if game in ("draughts", "foxgeese"):
            top = 64 if game == "draughts" else 49
            path, caps = move.get("path"), move.get("caps")
            return (set(move) == {"from", "path", "caps"} and sq(move["from"], top) and isinstance(path, list)
                    and isinstance(caps, list) and 1 <= len(path) <= 12 and len(caps) <= 12
                    and all(sq(v, top) for v in path + caps))
        if game == "chess":
            return (set(move) in ({"from", "to"}, {"from", "to", "promo"}) and sq(move["from"], 64) and sq(move["to"], 64)
                    and move["from"] != move["to"] and move.get("promo", "q") in ("q", "r", "b", "n"))
        if game == "hnefatafl":
            return (set(move) == {"from", "to"} and sq(move["from"], 121) and sq(move["to"], 121)
                    and move["from"] != move["to"])
        if game == "tali":
            return move in ({"a": "throw"}, {"a": "stop"})
        if game == "hundreds":
            keep = move.get("keep")
            return (set(move) == {"a", "keep"} and move["a"] in ("throw", "stop") and isinstance(keep, list)
                    and len(keep) <= 6 and all(sq(i, 6) for i in keep) and keep == sorted(set(keep)))
        return False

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
    name = snapshot["name"] if NAME.fullmatch(snapshot.get("name") or "") else "-"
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

    def has(self, job):
        """Room left today on this one model job."""
        with self.lock:
            if self.date != keeper_date():
                self.date, self.used = keeper_date(), {"main": 0, "check": 0}
            return self.used.get(job, 0) < GAMES_BUDGET.get(job, 0)

    def spend(self, job, tokens):
        with self.lock:
            self.used[job] = self.used.get(job, 0) + tokens
