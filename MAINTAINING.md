# Keeping Rooken well

A short guide for the keeper: how to tell Rooken is healthy, and what to change if something
breaks. Most problems fix themselves; the ones that don't come down to a few settings.

## Is it healthy?

Look at these, roughly in this order:

1. **The home page.** Under the keep it says *Last woke …*. In the daytime (7 AM to midnight
   US Eastern) that should be under about three hours ago. At night it sleeps, and the
   keep shows it on its bedroll.
2. **The badge in the keep** (top right). *awake, thinking* or *feeling …* is normal.
   **seems unwell** means one of two things: four check-ins in a row have failed, or nothing
   has got through for 12 hours. The home page shows the same note under the keep.
3. **GitHub → Actions.** *Alarm check-in* runs every 30 minutes and should be green. A red
   run has a log that says what went wrong.
4. **The files in `world/`** (on GitHub you can open them in the browser):
   - `usage.json`: the tokens it has used today, by model. `limit_reached: true` means Groq
     said "no more today" and it turned in early.
   - `health.json`: `failed_in_row` and the time of the last good check-in.
   - `meta.json`: `models` (only there if it moved to a backup model), `model_log` (when and
     why it moved) and `daily_limits` (limits Groq has told it about).
   - `test_usage.json`: tokens your own tests spent today (see below).
   - `weather.json`: the sky over the keep, about a day either side. The world chooses it by
     simple rules (no AI, no tokens); it nudges his warmth and rest, and very heavy weather
     keeps courtyard work from being possible until it passes.
   - `creatures.json` and `bestiary.json` (once creatures are switched on): who is coming to
     the keep and when (planned a day ahead by fair rules, no AI), and what he has seen so far.
     His bestiary also keeps his own name and note for each being, what he has noticed about
     it, and what has and hasn't worked.
   - `encounters.jsonl` (once creatures are on): each meeting, step by step: what he chose,
     in his words, and what came of it. `body.json`: injuries, each with when it heals.
     `usage.json` gains `encounter_tokens` (meetings have their own cap, 25,000 a day) and
     `mind_tokens` (the beings' own minds, on their own model, `qwen/qwen3.8-27b` unless the
     optional repo variable `KNIGHT_BEINGS_MODEL` names another; capped at 60,000 a day and
     never counted against Rooken's allowance). The minds live in `brain/minds.py`.
     In `keep.json`, `damage` is harm a being did (mended with ordinary repair work), `lost`
     is what was taken (it can come back), `finds` is what beings left him.

**Encounters** (switched off until wave 1, with the creatures): when a being comes, a check-in
becomes an *encounter*: a short awake stretch of 2 or 3 decisions about a minute apart, his own
choices, with fair rules (`brain/encounters.py`) settling what happens. Who each being is (its
traits, signs, tells, weaknesses, what it likes) lives in `brain/beings.py`. The safeguards
(he is never killed, needs never pushed below 25 by a being, at most two injuries, one
damaging visit and one loss a week, woken at most two nights a week) are the constants at the
top of `encounters.py`. How beings vary and adapt (more weaknesses, weather, how fast each learns) is in `beings.py`
(`MORE_WEAKNESSES`, `FAILS_IN`, `LEARNS`) and the dials at the top of `encounters.py`. After
changing any of them, `python brain/simulate.py --years 10` plays ten years with stand-in
Rookens in about a minute (no AI) and prints, year by year, how often his known answers still
work, what went stale, what he found, and the injuries, damage and losses. To try one on a copy: put an appearance that has started into a copied
`creatures.json` and run `KNIGHT_CREATURES=on KNIGHT_ENCOUNTER_PAUSE=0 python brain/knight.py --fake --mode encounter`.

If something checks on Rooken for you (such as Claude Duet), point it at
[WATCHLIST.md](WATCHLIST.md): what to check, what's normal, when to tell you, and what it must
never touch.

## What looks after itself

- **A retired model.** If Groq retires the model Rooken thinks with, it moves to the next on
  its list (`LADDER` in `brain/llm.py`), writes that down in `world/meta.json`, and carries on.
  The checker (the second model that reviews everything public) works the same way.
- **A smaller free allowance.** If Groq refuses for the day, Rooken reads the limit Groq
  states and sets its own daily cap just under it (87.5%) for that model from then on. That
  wake-up ends with an early night instead of an error.
- **The per-minute limit.** It reads each model's limit from Groq's replies and paces itself.
- **A broken code change.** Before every real wake-up a practice run happens on a throwaway
  copy. If the practice fails, the real wake-up is skipped, so its memories stay safe.
- **The home page after an update.** It reloads the knight's code when that changes, and a
  letter or answer is never blocked by its own quick check failing (the workflow that posts it
  checks again). *Home page check* in GitHub Actions sends a test letter and answer through
  the page whenever its code changes; a red run there means the page needs a look.

## What to change if something breaks

All of these are set in the repository: **Settings → Secrets and variables → Actions**.
*Secrets* are hidden. *Variables* are plain settings, and none are needed day to day.

| Problem | What to do |
|---|---|
| Every model on its list is gone (the log says "no backup is left") | Pick a current model at [console.groq.com/docs/models](https://console.groq.com/docs/models) and add a **variable** `KNIGHT_MODEL` with its name (e.g. `openai/gpt-oss-120b`). `KNIGHT_CHECK_MODEL` does the same for the checker. Delete the variable to go back to the built-in list. |
| You want it to use less (or more) of the allowance | **Variable** `KNIGHT_DAILY_BUDGET`, e.g. `150000`. It never goes above a limit Groq has told it about. If Groq raises its limits later, delete that model's entry under `daily_limits` in `world/meta.json`. |
| Red runs that say `HTTP 401` (the Groq key stopped working) | Make a new key at [console.groq.com/keys](https://console.groq.com/keys). Put it in three places: the **secret** `GROQ_API_KEY`, the Streamlit secret `groq_api_key`, and your local `.env`. |
| Visits or letters on the home page fail ("could not send") | The GitHub token in the Streamlit secrets has probably expired. Make a new fine-grained token at GitHub → Settings → Developer settings → Personal access tokens. Limit it to the Knight-friend repository with **Actions: Read and write**, and put it in the Streamlit secret `github_token`. |
| No check-ins at all (Actions shows no *Alarm check-in* runs) | The alarm lives at [cron-job.org](https://cron-job.org). It stops a job after too many failures in a row, so check it there. The job POSTs to `https://api.github.com/repos/Sgizabi/Knight-friend/actions/workflows/wake.yml/dispatches` with the body `{"ref":"main","inputs":{"check_in":"true"}}`. If its token has expired, make a new one like the one above (Actions read/write on this repository only) and paste it into the job's `Authorization: Bearer …` header. |
| Switching the creatures on or off | **Variable** `KNIGHT_CREATURES`: `on` lets beings come to the keep (from wave 1); delete it, or set anything else, and none come. Nothing is lost either way. |
| No games at the stone / he never answers a game (the Play with Rooken tab) | His game lines use the Streamlit secret `groq_api_key`, from a daily allowance of their own (`GAMES_BUDGET` in `brain/games.py`, shared with the fire: 40,000 tokens on his model, then 45,000 on the checker's, then he plays in silence). The app's logs show `[games] main: … tokens (today …)` per line. A finished game reaches him as a *Visit* run titled `Visit · game · …`, so it needs the same `github_token` as visits. |
| Names left out, or "can't be checked just now" on answers and letters | Visitors' words go nowhere without a clear yes from the checker. It couldn't be reached, or the day's allowance for it is used up (`DOOR_BUDGET` in `brain/visitors.py`: names, answers and letters each have their own; new at midnight Eastern). A red **Mailbox** run can be re-run from the Actions page to try the same letter again |
| "Too many wrong passcodes" for a friend who typed it right | Wrong tries are counted for everyone together (`PasscodeLock` in `brain/letterbox.py`): 10 in ten minutes and the mailbox waits. If it keeps happening, someone is guessing: change `mailbox_passcode` to a long one |
| He plays but never speaks at the stone, after a change to `describe()` in `docs/games.js` | The words for the board must match `BOARD_WORDS` in `brain/games.py` exactly, or he isn't told them. Change the two together, and the samples in `brain/visitor_safety_test.py` |
| Felling and fishing (outside the walls) | Switched by `OPEN` in `brain/outdoors.py` together with `OUTDOORS_OPEN` in `docs/keep.html` (the selftest checks they match). Both ON since 2026-12-06. Off: no trips, and the woodshed keeps its old flat bonus to the fire. On: the woodshed's log pile decides how warm the fire is, and he can fell trees by day and fish in the evening. `py -X utf8 brain/simulate.py --outdoors --years 5` plays five years of trips (fire, catches, injuries, beings met out there) without the AI. The page: a gate in the west wall; the tree falls toward open ground, is lopped and cut into logs over the 80 minutes, and the logs come home to the woodshed pile, which burns down live; stumps and saplings come from `wood.felled` (slot n is the nth nearest clear tree to the gate, 72 of them); the evening's catch is played out from the catch book; beings that meet him out there are moved near him (the barrow knight and the lantern folk stay put). About once a month something finds him out there (`outdoors.come_out`: one due later that day drawn to his trip, `DRAW_CHANCE`, or one turning up, `FIND_CHANCE`), and it goes worse out there (`encounters.OUT_*`: more bad turns, harder to drive off, lesser beings can hurt him, he may leave the logs or the keep-net behind). Preview: `keep.html?demo&outdoors=fell` or `=fish`, `&at=0.3` (how far into the trip), `&hour=19`, `&appear=bellcrab&where=lake`. |
| A red **Live site check** run | The real home page no longer works as it should on a phone or a computer, or could not be reached. The run's log says what went wrong, at which size. If it was only unreachable, run it again from the Actions page. |
| The home page says the app is asleep | Streamlit apps sleep after a few days without visitors. Opening the page and pressing the button wakes it. Rooken itself keeps living either way. |

**Streamlit secrets** are under share.streamlit.io → the app → **Settings → Secrets**. There
are three: `mailbox_passcode` (for friends' letters), `github_token`, and `groq_api_key`.

To pause Rooken completely, pause the job at cron-job.org. Nothing is lost, and it picks up
again when you switch the job back on.

## Updating Streamlit

The home page runs on one exact version, named in `requirements.txt`, and the PC should have the same one.
Left free, the site once moved to a newer version by itself and the phone menu stopped closing, while
every test on the PC still passed on the old one. The cost: fixes, security ones included, don't arrive by themselves.
Look every couple of months, and at once if Streamlit announces a security fix:

1. On the PC: `py -m pip install streamlit==<new version> playwright`
2. `py brain/phone_check.py` (the menu and every tab, in a real browser at phone and desktop size) and
   `py brain/apptest.py`. Look at the site on a real phone if anything about it moved.
3. All well: put the new number in `requirements.txt` and release it. If not, go back with the old number.

## Testing with the real key

Your tests and Rooken share one free Groq allowance. **Check today's room first**, before the
test makes any real call (a Groq call made off GitHub and off the live app is refused until you do):

```python
import llm
llm.test_room(20000, "what this test is")    # or {"main": n, "check": n, "beings": n}: the most it will spend
```

It fetches today's use from GitHub (Rooken's `usage.json` and the recorded tests), adds the room
kept for his talk with visitors (40k on his model, `games.GAMES_BUDGET`) and the planned size, and
goes ahead only if that fits Groq's 200k a day for each model. If not, it says by how much and stops
the test: it waits, or a smaller plan. It also keeps **his evening**: a test must leave him what he
usually uses in the hours left of his day (at least 112k a day's pace, ~4.7k an hour, or his own pace
today if higher) under his own cap, so it never sends him to bed early. That cap counts tests on his
main and check models **together**, so this does too, and all of one day's tests on them may use 35k at
most (`llm.HIS_DAY_KEPT`: the 125k he needs on his heaviest days). His day is UTC: it starts again at 7 PM US Eastern, so a test refused late in the day
usually only waits until then. Once it passes, the test's calls stop when they reach the plan. A program the
test starts (the local app in `docs/dev/games_local.py`) inherits the plan. `--fake` needs no check.
Ready-made tests that already do this: `brain/voicetest.py` (beings' voices) and `brain/firetest.py`
(six sittings by the fire, round 2: `py -X utf8 brain/firetest.py`, ~18k on his model + ~6k check; writes
docs/dev/fireside-round2-test.md).

**One test at a time.** A passed check leaves a "test running" note in the project's shared `.git` folder
(`test-running.json`), which every worktree on this computer sees. Until that test is recorded and
pushed, `test_room` refuses any other test on his allowance and names the one in the way. A check that
makes no real call takes its note away when the program ends. If your own test was cut off before it spent
anything, run `llm.end_test()`. Never clear someone else's.

Then record what it spent, so Rooken's daily cap counts it too. Add one line at the end of the
test script:

```python
import llm
llm.record_test_usage(brain, "what this test was")   # brain: the llm.Brain your test used
```

It adds the tokens to `world/test_usage.json` in the real project, then commits and pushes
that one file straight away. Rooken only ever reads this file, so it never clashes with its
own commits. Only tokens spent on the models Rooken uses count against its cap, because each
model has its own allowance.

To try the Play with Rooken tab locally against your own copy of the keep page, run the app with
`KNIGHT_APP_GROQ_API_KEY` set (a local stand-in for the Streamlit secret) and `KEEP_ASSET_BASE`
pointing at a local server for `docs/` that allows cross-origin requests (the keep loads
`games.js` from there). The live app uses neither.
To try a game on the keep page alone, with no app and no tokens, open `keep.html` from a local
server and run `await import('./dev/games-mock.js'); mock('draughts', 'rooken')` in the browser
console: a stand-in for the stone that plays the visitor's side for you (it rolls tali's throws too).

For trying things out without spending anything, use `--fake` (see the README) or
`KNIGHT_ROOT` pointing at a scratch copy of `world/` and `docs/`.

## Never change

Rooken's identity (`world/identity.json`, the sheet it wrote at birth) is its own. Fixes
change the code around it, never who it is.
