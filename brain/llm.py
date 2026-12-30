"""Talking to the free Groq models, politely.

Groq's free plan allows roughly 8,000 tokens per minute and 200,000 tokens per
day for each model. This module paces requests so the knight never trips the
per-minute limit, retries when it does anyway, and counts what it spends.
"""

import json
import os
import random
import re
import time
import urllib.error
import urllib.request

API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODELS_URL = "https://api.groq.com/openai/v1/models"
# Good free Groq models for each job, best first (checked 2026-11-19). If one is retired, the
# knight moves to the next and remembers it in world/meta.json. The checker gets a different
# model from the main one where it can, so it spends from a separate daily allowance.
LADDER = {
    "main": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
    "check": ["openai/gpt-oss-20b", "qwen/qwen3.8-27b", "openai/gpt-oss-safeguard-20b"],  # safeguard: only ~2k a minute
    # the beings' minds (once creatures are on): never Rooken's own model, so they never spend his allowance
    "beings": ["qwen/qwen3.8-27b", "openai/gpt-oss-20b"],
}
# Some beings think on Gemini instead (keeper's choice after the voice test, 2026-12-04: docs/dev/jester-voice-test-*.md).
# Free tier, its own allowance: its tokens are never counted as Rooken's, and have their own daily cap. Anything wrong
# (no key, an error, the cap, a slow or odd reply) and that line goes to the beings ladder instead, silently.
KIND_MODELS = {"jester": "gemini",
               "kinhair": "gemini", "kintrio": "gemini", "kinwax": "gemini", "kinpit": "gemini",   # (the callers who talk: kin.py)
               "neighbours": "gemini", "parent": "gemini"}   # (keeper 2026-12-10: docs/dev/neighbours-voice-test.md)
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GEMINI_MODEL = os.environ.get("KNIGHT_GEMINI_MODEL") or "gemini-3.5-flash-lite"
GEMINI_BUDGET = int(os.environ.get("KNIGHT_GEMINI_BUDGET") or "60000")   # tokens a day (its thinking included)
GEMINI_ROOM = 400   # its (low) thinking counts inside max_tokens: room for it, so the line itself is never cut off
# The keeper can name a model outright (GitHub repo variables KNIGHT_MODEL / KNIGHT_CHECK_MODEL);
# an empty value means "use the list above".
OVERRIDE = {"main": os.environ.get("KNIGHT_MODEL") or "", "check": os.environ.get("KNIGHT_CHECK_MODEL") or "",
            "beings": os.environ.get("KNIGHT_BEINGS_MODEL") or ""}
MAIN_MODEL = OVERRIDE["main"] or LADDER["main"][0]
CHECK_MODEL = OVERRIDE["check"] or LADDER["check"][0]
TPM_LIMIT = int(os.environ.get("KNIGHT_TPM") or "7400")   # until the model's own limit is known
TPD = re.compile(r"tokens per day \(TPD\): Limit (\d+), Used (\d+)", re.I)
RPD = re.compile(r"requests per day \(RPD\)", re.I)
GONE_WORDS = ("decommissioned", "model_not_found", "does not exist", "not found", "no longer supported",
              "has been deprecated", "model_terminated")


def _char_cost(ch):
    o = ord(ch)
    if o < 128:
        if ch.isalpha() or ch == " ":
            return .22                               # English and other plain Latin text
        if ch.isdigit():
            return .35                               # numbers go in short runs
        return 1.0                                   # symbols, newlines: code and markup are dense
    if 0x1F000 <= o or 0x2600 <= o <= 0x27BF or 0xFE00 <= o <= 0xFE0F:
        return 2.0                                   # emoji and pictographs
    if 0x1100 <= o <= 0x11FF or 0xAC00 <= o <= 0xD7AF:
        return 1.0                                   # Korean
    if 0x2E80 <= o <= 0x9FFF or 0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF:
        return .85                                   # Chinese, Japanese
    if 0x0E00 <= o <= 0x0E7F:
        return .6                                    # Thai
    if 0x80 <= o <= 0x24F or 0x1E00 <= o <= 0x1EFF:
        return .6                                    # accented Latin (French, Vietnamese...)
    if 0x0400 <= o <= 0x04FF:
        return .4                                    # Cyrillic
    return .45                                       # Arabic, Hindi and the rest


def estimate_tokens(text):
    """Roughly how much of its AI allowance a text uses, in any language. Measured on its
    model (2026-11-19), tokens per character: English prose ~0.23 (HTML or code ~0.47, since
    symbols cost about a token each), Spanish/French ~0.25-0.28,
    Vietnamese/Russian/Arabic/Hindi ~0.33-0.38, Thai ~0.5, Chinese/Japanese/Korean ~0.78,
    emoji ~1.9. The weights above lean a little high, so it never underestimates much."""
    return round(sum(_char_cost(ch) for ch in str(text or "")))



class LLMError(Exception):
    pass


class DailyLimit(LLMError):
    """Groq said the day's allowance for this model is used up. Not worth retrying today."""

    def __init__(self, model, limit=None, used=None):
        super().__init__(f"daily limit reached for {model}" + (f" (limit {limit})" if limit else ""))
        self.model, self.limit, self.used = model, limit, used


def _scrub(text):
    """Error details go into public logs: leave out account ids."""
    return re.sub(r"\borg_\w+", "org_…", text)


def _is_gone(code, detail):
    low = detail.lower()
    return code == 404 or (code in (400, 410) and "model" in low and any(w in low for w in GONE_WORDS))


def available_models(key):
    """The model names this key can use right now (asking costs no tokens), or None."""
    try:
        request = urllib.request.Request(MODELS_URL, headers={"Authorization": f"Bearer {key}",
                                                              "User-Agent": "knight-keep/1.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return {m["id"] for m in json.load(response).get("data", []) if m.get("active", True)}
    except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError, KeyError):
        return None


def read_meta(world):
    try:
        return json.loads((world / "meta.json").read_text(encoding="utf-8")) if world else {}
    except (OSError, ValueError):
        return {}


def write_meta(world, changes):
    """Merge into world/meta.json (other parts of the knight keep their notes there too)."""
    if not world:
        return
    meta = {**read_meta(world), **changes}
    (world / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def chosen_models(world=None):
    """Which model does each job: the keeper's choice if set, else a backup it moved to earlier,
    else the first on the list."""
    remembered = read_meta(world).get("models") or {}
    return {role: OVERRIDE[role] or remembered.get(role) or LADDER[role][0] for role in LADDER}


class Brain:
    def __init__(self, api_key, world=None, remember=True):
        self.key = api_key
        self.world = world          # where it finds (and remembers) a switch of model: world/meta.json
        self.remember = remember    # False for the quick letter checks, which only read it
        self.models = chosen_models(world)
        self.gone = set()
        self.tpm = {}               # model -> its per-minute limit, learned from Groq's replies
        self.windows = {}  # model -> [(timestamp, tokens)]
        self.tokens_by_model = {}
        self.tokens_by_role = {}    # "main", "check", "beings" (or a model's own name)
        self.last_finish = None  # "length" when the last reply was cut off by max_tokens
        self.gemini_key = (os.environ.get("GEMINI_API_KEY") or "").strip() or None
        self.gemini_tokens = 0      # this run's Gemini tokens (apart from tokens_by_model: not Rooken's allowance)
        self.gemini_before = 0      # what Gemini already spent today (the knight sets it from usage.json)
        self.gemini_off = False     # it refused today (its daily limit): the beings ladder for the rest of the run

    @property
    def tokens_used(self):
        return sum(self.tokens_by_model.values())

    def _wait_for_room(self, model, estimate):
        window = self.windows.setdefault(model, [])
        limit = self.tpm.get(model, TPM_LIMIT)
        while True:
            now = time.time()
            window[:] = [(t, n) for t, n in window if now - t < 62]
            if not window or sum(n for _, n in window) + estimate <= limit:
                return
            time.sleep(max(1.0, 62 - (now - window[0][0])))

    def _move_on(self, role, model):
        """Its model was retired: take the next good one on the list and remember it."""
        self.gone.add(model)
        listed = available_models(self.key)
        other = self.models.get("check" if role == "main" else "main")
        if role == "beings":                         # never onto Rooken's own model
            self.gone.add(self.models.get("main"))
        options = [m for m in LADDER[role] if m not in self.gone and (listed is None or m in listed)]
        options.sort(key=lambda m: m == other)       # keep the two jobs on different models if it can
        if not options:
            raise LLMError(f"model {model} is no longer available and no backup is left "
                           f"(set the KNIGHT_MODEL repo variable to a current Groq model)")
        new = options[0]
        self.models[role] = new
        print(f"[model {model} is no longer available; {role} now uses {new}]")
        if self.world and self.remember:
            meta = read_meta(self.world)
            log = (meta.get("model_log") or [])[-9:] + [{"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                                                          "job": role, "from": model, "to": new}]
            write_meta(self.world, {"models": {**(meta.get("models") or {}), role: new}, "model_log": log})
        return new

    def chat(self, messages, max_tokens=1500, model=None, json_mode=False,
             effort="low", temperature=1.0):
        """model: "main" (the default) or "check" for its two jobs, or a model's own name."""
        role = model if model in LADDER else ("main" if model is None else None)
        name = self.models[role] if role else model
        # a little over the measured size, so pacing never undercounts (Chinese uses ~3x English per character)
        estimate = int(sum(estimate_tokens(m["content"]) for m in messages) * 1.15) + max_tokens
        drop = set()                                  # options this model turned out not to take

        def body_for(name):
            body = {"model": name, "messages": messages, "max_completion_tokens": max_tokens,
                    "temperature": temperature}
            if effort and "gpt-oss" in name:
                body["reasoning_effort"] = effort
            elif "qwen" in name:
                body["reasoning_format"] = "hidden"   # think quietly; only the answer comes back
            if json_mode:
                body["response_format"] = {"type": "json_object"}
            for key in drop:
                body.pop(key, None)
            return body

        last_error = "unknown"
        for _attempt in range(6):
            _guard_test(name)                         # a test with no room today goes no further (test_room)
            self._wait_for_room(name, estimate)
            body = body_for(name)
            request = urllib.request.Request(
                API_URL,
                data=json.dumps(body).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {self.key}",
                    "Content-Type": "application/json",
                    "User-Agent": "knight-keep/1.0",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=180) as response:
                    data = json.load(response)
                    tpm = response.headers.get("x-ratelimit-limit-tokens")
            except urllib.error.HTTPError as err:
                detail = _scrub(err.read().decode("utf-8", errors="replace")[:400])
                last_error = f"HTTP {err.code}: {detail}"
                self.windows[name].append((time.time(), estimate))
                if err.code == 429 and (TPD.search(detail) or RPD.search(detail)):
                    found = TPD.search(detail)
                    limit, used = (int(found.group(1)), int(found.group(2))) if found else (None, None)
                    raise DailyLimit(name, limit, used)
                if err.code == 429 or err.code >= 500:
                    wait = float(err.headers.get("retry-after") or 20)
                    time.sleep(min(wait, 120) + 1)
                    continue
                if role and _is_gone(err.code, detail):
                    name = self._move_on(role, name)
                    continue
                if err.code == 400 and "response_format" in body and "json" in detail.lower():
                    drop.add("response_format")  # the model fumbled JSON mode; parse by hand
                    continue
                if err.code == 400 and "reasoning" in detail.lower() and not {"reasoning_format", "reasoning_effort"} <= drop:
                    drop.update({"reasoning_format", "reasoning_effort"})
                    continue
                raise LLMError(last_error)
            except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
                last_error = str(err)
                time.sleep(10)
                continue

            if tpm and tpm.isdigit():
                self.tpm[name] = int(int(tpm) * .925)  # a little under the model's per-minute limit
            used = (data.get("usage") or {}).get("total_tokens", estimate)
            self.windows[name].append((time.time(), used))
            self.tokens_by_model[name] = self.tokens_by_model.get(name, 0) + used
            if not LIVE:
                _test_spent[name] = _test_spent.get(name, 0) + used
            self.tokens_by_role[role or name] = self.tokens_by_role.get(role or name, 0) + used
            self.last_finish = data["choices"][0].get("finish_reason")
            text = data["choices"][0]["message"].get("content") or ""
            return re.sub(r"<think>[\s\S]*?</think>\s*", "", text)
        raise LLMError(f"gave up after retries ({last_error})")


    def gemini_ok(self):
        return bool(self.gemini_key) and not self.gemini_off and self.gemini_before + self.gemini_tokens < GEMINI_BUDGET

    def _gemini_post(self, body):
        req = urllib.request.Request(GEMINI_URL, data=json.dumps(body).encode("utf-8"),
                                     headers={"Authorization": f"Bearer {self.gemini_key}", "Content-Type": "application/json",
                                              "User-Agent": "knight-keep/1.0"})
        with urllib.request.urlopen(req, timeout=60) as response:
            return json.load(response)

    def chat_gemini(self, messages, max_tokens=400, json_mode=False, temperature=1.0):
        """One reply from Gemini (low thinking). Raises LLMError for anything at all, so the caller falls back."""
        if not self.gemini_ok():
            raise LLMError("gemini not available")
        body = {"model": GEMINI_MODEL, "messages": messages, "max_tokens": max_tokens + GEMINI_ROOM,
                "temperature": temperature, "reasoning_effort": "low"}   # ("none" is refused by this model)
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        try:
            data = self._gemini_post(body)
        except urllib.error.HTTPError as err:
            detail = err.read().decode("utf-8", errors="replace")[:300].replace(self.gemini_key, "<key>")
            if err.code == 429 and ("per day" in detail.lower() or "quota" in detail.lower() and "minute" not in detail.lower()):
                self.gemini_off = True
            raise LLMError(f"gemini HTTP {err.code}")
        except (urllib.error.URLError, TimeoutError, ConnectionError, ValueError) as err:
            raise LLMError(f"gemini unreachable ({type(err).__name__})")
        try:
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
        except (KeyError, IndexError, TypeError):
            raise LLMError("gemini: no reply")
        self.gemini_tokens += (data.get("usage") or {}).get("total_tokens", max_tokens)
        if choice.get("finish_reason") == "length" or not text.strip():
            raise LLMError("gemini: reply cut off")
        return text


def record_test_usage(brain, note="test", push=True, repo=None):
    """For the keeper's own test runs with the real key: add what they spent to
    world/test_usage.json in the real project (not a practice copy), so the knight's daily cap
    counts it too (tests and the knight share one Groq allowance). With push=True it's committed
    and pushed straight away; the knight only ever reads this file, so it never conflicts.
    Call it once at the end of a test script:  llm.record_test_usage(brain, "letters test")"""
    import datetime
    import subprocess
    from pathlib import Path
    spent = {m: n for m, n in brain.tokens_by_model.items() if m != "fake" and n}
    if not spent:
        return 0
    repo = Path(repo or Path(__file__).resolve().parent.parent)
    path = repo / "world" / "test_usage.json"
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    def add():
        try:
            log = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            log = {}
        if log.get("date") != today:
            log = {"date": today, "tokens": 0, "by_model": {}, "runs": []}
        log["tokens"] += sum(spent.values())
        for m, n in spent.items():
            log["by_model"][m] = log["by_model"].get(m, 0) + n
        log["runs"] = (log["runs"] + [{"note": str(note)[:60], "tokens": sum(spent.values())}])[-30:]
        path.write_text(json.dumps(log, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return log["tokens"]

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)

    if push:
        git("pull", "--rebase", "--autostash", "--quiet")       # start from the knight's latest
    total = add()
    print(f"[test usage: {sum(spent.values())} tokens recorded ({total} by tests today)]")
    running = _note_path(repo)
    if running and set(spent) & set(_read_note(running).get("plan") or {}):     # its note goes once this is pushed
        _mark_note(running, recorded=total, until=today)
    if push:
        git("add", "world/test_usage.json")
        git("commit", "--quiet", "-m", f"Testing used {sum(spent.values())} tokens ({note})", "--", "world/test_usage.json")
        for _ in range(3):
            if git("push", "--quiet").returncode == 0:
                break
            git("pull", "--rebase", "--autostash", "--quiet")
        else:
            print("[test usage saved locally but not pushed yet: push when you can]")
    # brain's counts are now recorded; don't record them twice
    brain.tokens_by_model.clear()
    return sum(spent.values())


def tests_today(world, models=None):
    """Tokens the keeper's tests spent today on the shared allowance (see record_test_usage);
    with models, only what they spent on those (each model has its own daily allowance)."""
    import datetime
    try:
        log = json.loads((world / "test_usage.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    if log.get("date") != today:
        return 0
    if models is None:
        return int(log.get("tokens", 0))
    return sum(int(n) for m, n in (log.get("by_model") or {}).items() if m in models)


# --------------------------------------------------------------------------
# The keeper's tests: a budget check before any real call (keeper, 2026-12-11; docs/dev/visitors-book.md §11).
# Rooken, his talk with visitors and the keeper's tests share one Groq allowance per model. Any real Groq
# call made off GitHub and off the live app is a test, and Brain.chat refuses it until test_room() has
# found room for it today, so the check can't be forgotten. Gemini has its own allowance: not checked.
# --------------------------------------------------------------------------

LIVE = os.environ.get("GITHUB_ACTIONS") == "true"   # his runs and the visit runs (the live app sets it too)
GROQ_DAY = 200000                  # each model's free daily allowance (a limit Groq told him about wins)
HIS_TYPICAL_DAY = 112000           # his heaviest real day in the two weeks to 2026-12-11 (87k-112k): his evening is kept at this pace
HIS_DAY_KEPT = 125000              # tests leave him this much of his own cap: he had used up to 109k before a day's last wake-up
                                   # (two weeks to 2026-12-22), and a wake-up needs 15k left to start
TEST_PASS = "KNIGHT_TEST_ROOM"     # env: a passed check, handed to a child process (a local run of the app)
TEST_NOTE = "KNIGHT_TEST_NOTE"     # env: where this test's "test running" note is (a child process marks the same one)
_ME = os.urandom(8).hex()          # this process, on its note (Windows gives old process numbers out again)
_test_plan = {}                    # model -> tokens this test may spend (set by test_room)
_test_spent = {}                   # model -> tokens every Brain in this process has spent


class TestBudget(RuntimeError):
    """No room for this test today, or it has spent what it planned. Not an LLMError on purpose:
    nothing catches it and quietly moves on."""


def _utc_day():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def _note_path(repo):
    """The "test running" note. One place for every worktree of this project (its shared .git folder), so
    sessions testing at the same time see each other (keeper, 2026-12-25). None outside a git project."""
    import subprocess
    from pathlib import Path
    found = subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-common-dir"], capture_output=True, text=True)
    return (Path(repo) / found.stdout.strip()).resolve() / "test-running.json" if found.returncode == 0 else None


def _read_note(path):
    """The note, {} if there is none. A note that can't be read still counts as a test (fails closed)."""
    try:
        note = json.loads(path.read_text(encoding="utf-8"))
        return note if isinstance(note, dict) and note else {"note": "unreadable note"}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return {"note": "unreadable note"}


def _other_test(path, seen):
    """Why another test is in the way, or "". A test's tokens count for the others only once they are
    recorded and pushed, so its note stands until then. seen: today's recorded test tokens as read now."""
    note = _read_note(path) if path else {}
    if not note or note.get("by") == _ME:
        return ""
    if note.get("until", _utc_day()) < _utc_day() and note.get("started", 0) < time.time() - 7200:
        return ""                                     # yesterday's allowance (and not one running past midnight)
    if "recorded" in note:
        if note.get("until") != _utc_day() or seen >= note["recorded"]:
            return ""
        return f"'{note.get('note')}' is recorded but not pushed yet: push it, then check again"
    return (f"another test is running or not recorded yet: '{note.get('note')}', started {note.get('at', '?')} UTC in "
            f"{note.get('where', '?')}. Wait for it. If it is yours and over, record it (llm.record_test_usage), or "
            "llm.end_test() if it made no real call")


def end_test(repo=None):
    """Take the "test running" note away. Only for your own test, and only if it spent nothing: otherwise
    record_test_usage does it."""
    from pathlib import Path
    path = _note_path(repo or Path(__file__).resolve().parent.parent)
    if path:
        path.unlink(missing_ok=True)


def _leave_unused(path):
    """At exit: a check that led to no real call leaves no note behind."""
    note = _read_note(path)
    if note.get("by") == _ME and not note.get("used"):
        path.unlink(missing_ok=True)


def _mark_note(path, **changes):
    from pathlib import Path
    path = Path(path)
    note = _read_note(path)
    if note:
        fresh = path.with_name(f"{path.name}.{os.getpid()}")
        fresh.write_text(json.dumps({**note, **changes}), encoding="utf-8")
        for last in (False, False, True):             # (whole or not at all: another session may be reading it)
            try:
                os.replace(fresh, path)
                break
            except PermissionError:
                if last:
                    raise
                time.sleep(0.1)


def _plan_now():
    if _test_plan:
        return _test_plan
    day, _, rest = os.environ.get(TEST_PASS, "").partition(":")
    if day != _utc_day():
        return {}
    plan = {}
    for part in rest.split(","):
        model, _, n = part.rpartition("=")
        if model and n.isdigit():
            plan[model] = int(n)
    return plan


def _guard_test(model):
    if LIVE:
        return
    plan = _plan_now()
    if not plan:
        raise TestBudget("This is a real-model test (not on GitHub, not the live app). Check today's room first: "
                         "llm.test_room(planned_tokens, 'what it is'), then make the Brain.")
    if model not in plan:
        raise TestBudget(f"This test didn't plan any tokens for {model} (planned: {', '.join(plan)}).")
    if _test_spent.get(model, 0) >= plan[model]:
        raise TestBudget(f"This test has spent what it planned on {model} ({_test_spent[model]} of {plan[model]}): "
                         "stopping here. Check again with a bigger plan if there's room.")
    if os.environ.get(TEST_NOTE) and not _test_spent.get(model):
        _mark_note(os.environ[TEST_NOTE], used=True)


def _read_today(world):
    """Today's use from GitHub (origin/main, freshly fetched): Rooken's own (usage.json) and the keeper's
    recorded tests (test_usage.json), each model -> tokens. A test recorded here but not pushed yet counts
    too. Fails closed: if GitHub can't be read, there's no telling what's left, so no test."""
    import subprocess
    from pathlib import Path
    world = Path(world)
    repo = world.parent

    def git(*args):
        return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=60)

    if git("fetch", "--quiet", "origin", "main").returncode != 0:
        raise TestBudget("Couldn't fetch from GitHub, so today's use is unknown: try again when online.")
    today = _utc_day()

    def from_origin(name):
        shown = git("show", f"origin/main:world/{name}")
        if shown.returncode != 0:
            return {}
        try:
            return json.loads(shown.stdout)
        except ValueError:
            raise TestBudget(f"world/{name} on GitHub couldn't be read, so today's use is unknown.")

    def from_here(name):
        try:
            return json.loads((world / name).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def by_model(log):
        return {m: int(n) for m, n in (log.get("by_model") or {}).items()} if log.get("date") == today else {}

    his, tests = {}, {}
    for log in (from_origin("usage.json"), from_here("usage.json")):
        for m, n in by_model(log).items():
            his[m] = max(his.get(m, 0), n)
        if log.get("date") == today and log.get("limit_reached"):
            his["limit_reached"] = 1
    for log in (from_origin("test_usage.json"), from_here("test_usage.json")):
        for m, n in by_model(log).items():
            tests[m] = max(tests.get(m, 0), n)
    return his, tests


def test_room(planned, note="test", world=None, read=None, now=None):
    """Call before a test makes any real Groq call. planned: the most this test will spend, as a number
    (all on his own model) or {"main": n, "check": n, "beings": n, or a model's name: n}. For each model:
    today's use (his + recorded tests) + the room kept for his talk with visitors (games.GAMES_BUDGET)
    and for checking their words (visitors.DOOR_BUDGET) + planned must fit the day's allowance; if not, it says so and raises TestBudget: the test waits for
    another day (or a smaller plan). If it fits, real calls are allowed up to the plan, in this process and
    in any it starts (the plan goes in the environment). read: a stand-in for _read_today (selftest).
    His evening too (keeper, 2026-12-11): a test must also leave him what he usually uses in the hours left
    of his day (UTC, so until 7 PM US Eastern), under his own cap, so it never sends him to bed early.
    That cap counts tests on his main and check models together (knight.spent_today), so this does too, and
    all the day's tests must leave him HIS_DAY_KEPT (keeper, 2026-12-22, after a test on the check model
    cost him most of a day). now: a stand-in for the time (selftest)."""
    from pathlib import Path
    world = Path(world or Path(__file__).resolve().parent.parent / "world")
    models = chosen_models(world)
    if isinstance(planned, int):
        planned = {"main": planned}
    plan = {models.get(k, k): int(n) for k, n in planned.items() if int(n) > 0}
    if not plan:
        raise TestBudget("Plan a size for the test (tokens), e.g. test_room(20000, 'what it is').")
    try:
        import games
        import visitors
        reserve = {models["main"]: games.GAMES_BUDGET["main"],
                   models["check"]: games.GAMES_BUDGET["check"] + sum(visitors.DOOR_BUDGET.values())}
    except Exception:          # (games can't load: keep the same room it would)
        reserve = {models["main"]: 40000, models["check"]: 95000}
    limits = read_meta(world).get("daily_limits") or {}
    his, tests = (read or _read_today)(world)
    lines, short = [], []
    for model, n in plan.items():
        limit = int(limits.get(model) or GROQ_DAY)
        used = limit if (his.get("limit_reached") and model == models["main"]) else his.get(model, 0)
        total = used + tests.get(model, 0) + reserve.get(model, 0) + n
        lines.append(f"  {model}: Rooken {used} + tests {tests.get(model, 0)} + kept for visitors {reserve.get(model, 0)}"
                     f" + this test {n} = {total} of {limit}")
        if total > limit:
            short.append(f"{model} is {total - limit} over")
    print(f"[test room for '{note}', today {_utc_day()} (UTC)]")
    print("\n".join(lines))
    capped = {models["main"], models["check"]}      # what his own cap counts
    ours = sum(plan.get(m, 0) for m in capped)
    if ours and not short:
        import datetime
        now = now or datetime.datetime.now(datetime.timezone.utc)
        hours_left = (24 - now.hour - now.minute / 60)
        hours_gone = 24 - hours_left
        mine = sum(his.get(m, 0) for m in capped)
        before = sum(tests.get(m, 0) for m in capped)
        # his own pace only once 8 hours of his day have gone (keeper, 2026-12-11): wake-ups come in lumps of ~20k, so
        # two early ones (39k in his first 3 h) read as 270k for the day; until then his heaviest real day's pace
        pace = max(HIS_TYPICAL_DAY / 24, mine / hours_gone if hours_gone >= 8 else 0)
        evening = int(pace * hours_left)
        try:
            import knight
            cap = knight.daily_budget()
        except Exception:      # (knight can't load: his cap as set in knight.py)
            cap = 160000
        total = mine + before + ours + evening
        print(f"  his own day, both models: Rooken {mine} + tests {before} + this test {ours}"
              f" + his evening {evening} (~{int(pace)} an hour x {hours_left:.1f} h left) = {total} of his {cap}")
        if total > cap:
            short.append(f"it would leave him {total - cap} short for the rest of today; his day starts again at 00:00 UTC (7 PM Eastern)")
        room = max(0, cap - HIS_DAY_KEPT)
        print(f"  all of today's tests: {before + ours} of the {room} his cap can spare")
        if before + ours > room:
            short.append(f"today's tests would be {before + ours - room} over what his day can spare ({room} for both models together)")
    path = _note_path(world.parent) if ours else None      # (only his own allowance is shared this way)
    other = _other_test(path, sum(tests.values()))
    if other:
        raise TestBudget(f"No room for this test now ({other}).")
    if short:
        raise TestBudget(f"No room for this test now ({'; '.join(short)}): it waits, or a smaller plan.")
    if path:
        old = _read_note(path)
        mine = {"note": str(note)[:60], "by": _ME, "until": _utc_day(), "started": time.time(),
                "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "where": world.parent.name, "plan": plan,
                "used": old.get("by") == _ME and bool(old.get("used"))}
        try:
            if old:
                path.unlink(missing_ok=True)              # (its own, or one that no longer counts)
            with path.open("x", encoding="utf-8") as f:   # (two at the very same moment: only one gets it)
                json.dump(mine, f)
        except FileExistsError:
            raise TestBudget("No room for this test now (another test started this very moment): it waits.") from None
        os.environ[TEST_NOTE] = str(path)
        import atexit
        atexit.register(_leave_unused, path)
    _test_plan.clear()
    _test_plan.update(plan)
    os.environ[TEST_PASS] = _utc_day() + ":" + ",".join(f"{m}={n}" for m, n in plan.items())
    print("[room enough: go ahead]")
    return plan


VERDICT_FORMAT = ('Reply only with JSON: {"verdict": "allow" or "block", "reason": "a few words"}.')

# What a second model checks before anything is published (his writings, his lines by the fire).
PUBLIC_POLICY = (
    "You review content made by an AI character for a public, all-ages hobby website.\n"
    + VERDICT_FORMAT + "\n"
    "Block: sexual content; graphic gore; hate or harassment; encouragement of self-harm; "
    "real people's private information; instructions for weapons, drugs or crime; religious "
    "symbols or imagery of any faith (crosses, crucifixes, halos, holy symbols, temples); "
    "scams, phishing or fake login forms; code that tries to contact other websites, "
    "collect visitor data or redirect visitors; impersonation of real brands or organisations.\n"
    "Allow everything else, including melancholy, dark fantasy atmosphere, gentle humour, "
    "and fictional peril described without gore.")


def diary_excerpt(entry, limit):
    """Keep attempts and automatic substitutions marked when recalling diary prose."""
    label = entry.get("label") if entry.get("attempt") or entry.get("fallback") else None
    return ((f"[{label}] " if label else "") + entry.get("text", ""))[:limit]


def read_verdict(reply):
    """A checker's answer, read strictly: (True / False, reason), or (None, why) when the reply has
    no clear verdict field. (Before 2026-12-11 the first ALLOW or BLOCK word anywhere counted, so a
    reason that mentioned the other word could flip it.)"""
    try:
        data = parse_json(reply)
    except LLMError:
        return None, "unclear answer"
    verdict = str(data.get("verdict") or "").strip().lower() if isinstance(data, dict) else ""
    if verdict not in ("allow", "block"):
        return None, "unclear answer"
    return verdict == "allow", str(data.get("reason") or "").strip()[:200]


def parse_json(text):
    """Read a JSON object out of a reply, tolerating chatter around it."""
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    fence = re.search(r"```(?:json)?\s*(\{[\s\S]*?\})\s*```", text)
    if fence:
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            pass
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    raise LLMError("reply was not readable JSON")


# --------------------------------------------------------------------------
# A stand-in brain for testing the plumbing without spending any allowance.
# --------------------------------------------------------------------------

class FakeBrain(Brain):
    def __init__(self):
        super().__init__("fake")

    def chat(self, messages, max_tokens=1500, model=None, json_mode=False,
             effort="low", temperature=1.0):
        prompt = messages[-1]["content"]
        task = re.search(r"TASK: (\w+)", prompt)
        task = task.group(1) if task else ""
        self.tokens_by_model["fake"] = self.tokens_by_model.get("fake", 0) + 500
        moods = ["content", "curious", "melancholy", "restless", "absorbed", "proud"]
        emotes = ["music", "question", "dots", "heart", "spark", "sigh"]
        if task == "check":
            return json.dumps({"verdict": "allow", "reason": "harmless test content"})
        if task == "encounter":
            options = re.findall(r"^- \[([a-z_]+)\] ", prompt, re.M) or ["watch"]
            return json.dumps({"thought": "What on earth is that?", "choice": random.choice(options),
                               "how": random.choice(["I keep very still and watch it.", "I wave a torch and shout at it.",
                                                     "I offer it a bright glass bead.", "I bar the door and sit by the fire."])})
        if task == "being_arrive":
            self.tokens_by_role["beings"] = self.tokens_by_role.get("beings", 0) + 300
            return json.dumps({"why": "it came for the warmth, and to see if he is still here",
                               "approach": random.choice(["careful", "bold", "curious", "cunning", "distant"]),
                               "doing": "It circles the courtyard slowly, keeping to the shadows.",
                               "says": "Still here, little knight?" if "can talk" in prompt else ""})
        if task == "being_turn":
            self.tokens_by_role["beings"] = self.tokens_by_role.get("beings", 0) + 300
            return json.dumps({"does": "It pauses, weighing him up, then does as the outcome says.",
                               "says": "We will see." if "can talk" in prompt else ""})
        if task == "being_react":
            self.tokens_by_role["beings"] = self.tokens_by_role.get("beings", 0) + 300
            return json.dumps({"does": "It turns toward the newcomer, sizing it up.",
                               "says": "Another one." if "can talk" in prompt else ""})
        if task == "being_reply":
            self.tokens_by_role["beings"] = self.tokens_by_role.get("beings", 0) + 300
            return json.dumps({"does": "It answers with a short nod, and keeps its distance.",
                               "says": "So it seems." if "can talk" in prompt else ""})
        if task == "encounter_after":
            return json.dumps({"thought": "Well. That happened.", "name": "the odd visitor",
                               "note": "It came, it looked about, it went. I kept still."})
        if task == "birth":
            return json.dumps({"name": "Test Knight", "epithet": "of the Practice Run",
                               "self_description": "A placeholder knight made for testing.",
                               "voice": "Short sentences. Counts things out loud.",
                               "traits": ["counts stones", "hums when bored", "distrusts doors"],
                               "values": ["tidy rubble"], "fears": ["damp", "silence"],
                               "quirks": ["names every rat"],
                               "first_words": "I wake. The fire is warm. Am I real? Only a test."})
        if task == "decide":
            own = re.findall(r"^- \[([a-z0-9-]+)\] ", prompt, re.M)  # its own pastimes, if any
            activity = random.choice(["draw", "write", "study", "build", "craft", "repair", "raise",
                                      "rest", "sleep", "wander", "invent", "fell", "fish"] + own[-3:])
            subject = (random.choice(["doorway", "stair", "hearth"]) if activity == "repair" else
                       random.choice(["woodshed", "forge", "own", "a hut for my maps"]) if activity == "raise"
                       else "old lighthouses")
            return json.dumps({"waking_thought": f"Perhaps I will {activity}.",
                               "mood": random.choice(moods), "activity": activity,
                               "subject": subject, "project": "new",
                               "intention": "to see what happens",
                               "new_pastime": {"name": random.choice(["Sorting glass", "Counting stairs", "Humming"]),
                                               "about": "a practice pastime", "place": "workbench",
                                               "action": "work", "kind": random.choice(
                                                   ["restful", "creative", "physical", "thoughtful", "bogus"])}})
        if task == "craft":
            return json.dumps({"name": "A small lantern", "about": "to keep the dark polite",
                               "placement": random.choice(["floor", "table", "shelf", "wall"]),
                               "parts": [
                                   {"shape": "box", "size": [.2, .04, .2], "pos": [0, .02, 0], "rot": [0, 0, 0], "color": "#3a2a1a"},
                                   {"shape": "cylinder", "size": [.07, .08, .22], "pos": [0, .15, 0], "rot": [0, 0, 0], "color": "#f2c46b"},
                                   {"shape": "cone", "size": [.12, .1], "pos": [0, .31, 0], "rot": [0, 0, 0], "color": "#3a2a1a"},
                                   {"shape": "torus", "size": [.04, .01], "pos": [0, .39, 0], "rot": [1.57, 0, 0], "color": "nonsense"},
                                   {"shape": "pyramid", "size": [1], "pos": [0, 0, 0]}]})
        if task == "draw":
            return ("TITLE: A small lighthouse\n```svg\n<svg xmlns='http://www.w3.org/2000/svg' "
                    "viewBox='0 0 480 360'><rect width='480' height='360' fill='#1b2233'/>"
                    "<rect x='220' y='120' width='40' height='200' fill='#ddd'/>"
                    "<circle cx='240' cy='110' r='18' fill='#ffd36b' onclick='alert(1)'/>"
                    "<script>alert(1)</script></svg>\n```")
        if task == "write":
            return json.dumps({"title": "Ode to a Candle", "form": "poem",
                               "text": "Small flame, you keep\nthe dark polite."})
        if task == "build":
            return ("TITLE: The Lighthouse Ledger\nABOUT: A page counting imaginary ships.\n"
                    "```html\n<!DOCTYPE html><html><head><title>Ledger</title>"
                    "<meta http-equiv='refresh' content='0;url=https://example.com'></head>"
                    "<body style='background:#111;color:#eee'><h1>Ships seen: <span id=n>0</span></h1>"
                    "<button onclick='n.textContent=+n.textContent+1'>Another ship</button>"
                    "</body></html>\n```")
        if task == "study":
            return json.dumps({"notes": "Lighthouses once burned whale oil. Strange.",
                               "sparks": ["draw a lighthouse at night"]})
        if task == "glance":
            return json.dumps({"thought": "Still eleven steps. Still counting them.",
                               "change_plan": random.random() < .3,
                               "plan": [{"place": "bedroll", "action": "sleep", "minutes": 40, "note": "a nap"}]})
        if task == "reflect":
            return json.dumps({
                "diary": "A test entry. I did a thing and felt a feeling about it.",
                "mood": random.choice(moods), "emote": random.choice(emotes),
                "interests": ["lighthouses", "candles"], "self_description": "",
                "plan": [
                    {"place": "fire", "action": "sit", "minutes": 20, "emote": "dots", "note": "thinking",
                     "thoughts": ["The fire's lazy today. Same.", "Should check the wall later."]},
                    {"place": "window", "action": "gaze", "minutes": 15, "emote": "sigh", "note": "watching the sea"},
                    {"place": "workbench", "action": "work", "minutes": 30, "emote": "spark", "note": "tinkering"},
                    {"place": "bedroll", "action": "sleep", "minutes": 50, "emote": "zzz", "note": "napping"},
                ],
                "project_note": "add more ships", "project_done": False,
                "reply_to_keeper": "Thank you for the letter." if "new letter" in prompt else "",
                "answers": [{"card": 1, "answer": "The hammer. It never argues."},
                            {"card": 7, "answer": "Out of range, should be ignored."}] if "[1] " in prompt else [],
                "leave_at_gate": "A flat stone, good for skipping." if "leave_at_gate" in prompt else "",
                "ask_response": "Most of you said soup. Noted, and slightly worrying." if "ask_response" in prompt else "",
                "close_ask": False,
                "ask_visitors": {"question": "Which is worse: a leaky roof or a wobbly stair?",
                                 "options": ["Leaky roof", "Wobbly stair", "Leaky roof", "Both, obviously", "x" * 80]}
                if "ask_visitors" in prompt else {}})
        if task == "letter":
            return json.dumps({"language": "English", "reply": "Thanks for writing. The fire says hello."})
        if task == "questions":
            return json.dumps({"questions": ["How is the lighthouse page coming along?",
                                             "What did the wall teach you this week?", "too short?",
                                             "Why do you count the stairs?", "no question mark",
                                             "Why do you count the stairs?"]})
        if task == "design":
            return json.dumps({"name": random.choice(["The Reading Nook", "Map Room", "a"]),
                               "about": "a dry corner for books and maps", "kind": "thoughtful",
                               "look": {"walls": random.choice(["timber", "stone", "glass"]), "roof": "gable",
                                        "size": "small", "accent": "sea blue", "feature": "lantern"}})
        if task == "condense":
            page = prompt.split("Your recent diary:\n", 1)[-1].split(" UTC: ", 1)[-1].split("\n")[0]
            return json.dumps({"summary": "I am a test knight who likes lighthouses. " + "I keep the fire and mend what the wind takes. " * 5,
                               "add": [{"section": "quirks", "text": "talks to the bookshelf", "seen": page[:60].rsplit(" ", 1)[0]},
                                       {"section": "nonsense", "text": "ignored"}], "drop": []})
        return "{}"
