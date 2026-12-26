"""The knight's home page. It only reads; the knight lives in the GitHub job."""

import base64
import datetime as dt
import hmac
import json
import os
import re
import sys
import time
import urllib.request
import uuid
from html import escape
from pathlib import Path

import streamlit as st

APP = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("KNIGHT_ROOT", APP))

st.set_page_config(page_title="Knight-friend · The Keep", page_icon="🔥", layout="wide")


# ------------------------------------------------------------------ reading the knight's world
def local_meta():
    try:
        return json.loads((ROOT / "world" / "meta.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


META = local_meta()
REMOTE = bool(META.get("repo")) and "KNIGHT_ROOT" not in os.environ
RAW = f"https://raw.githubusercontent.com/{META['repo']}/{META.get('branch', 'main')}" if REMOTE else ""
PAGES = ""  # the knight's own website (GitHub Pages), which also carries a copy of world/
if REMOTE:
    _owner, _repo = META["repo"].split("/", 1)
    PAGES = f"https://{_owner.lower()}.github.io/{_repo}/"


def _fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "knight-keep-home/1.0"})
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.read().decode("utf-8")


@st.cache_data(ttl=120, show_spinner=False)
def read_source(rel):
    """(text, where it came from). Fresh from the knight's website first, then GitHub's raw
    files, then this app's own copy of the repository (which can be hours old)."""
    remote = []
    # Gifts aren't mirrored to Pages. If GitHub is unavailable, skip the personal
    # line rather than attributing an old copy of the pile to a returning browser.
    gifts = rel == "world/gifts.json"
    if PAGES and not gifts:
        site_path = rel[len("docs/"):] if rel.startswith("docs/") else f"data/{rel}"
        remote.append(("its website", f"{PAGES}{site_path}?t={int(time.time())}"))
    if RAW:
        remote.append(("GitHub", f"{RAW}/{rel}"))
    for label, url in remote:
        try:
            return _fetch(url), label
        except Exception as err:  # shows in the app's logs (Manage app → logs)
            print(f"[home page] couldn't read {rel} from {label}: {err}", file=sys.stderr)
    if gifts and remote:
        return None, ""
    path = ROOT / rel
    if path.exists():
        if remote:
            print(f"[home page] using this app's saved copy of {rel}", file=sys.stderr)
        return path.read_text(encoding="utf-8"), "a saved copy"
    return None, ""


def read_text(rel):
    return read_source(rel)[0]


def read_json(rel, default):
    text = read_text(rel)
    try:
        return json.loads(text) if text else default
    except json.JSONDecodeError:
        return default


def read_lines(rel):
    text = read_text(rel) or ""
    rows = []
    for line in text.splitlines():
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return rows


def when(stamp):
    try:
        moment = dt.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return ""
    if moment.tzinfo is None:
        return ""
    hours = (dt.datetime.now(dt.timezone.utc) - moment).total_seconds() / 3600
    if hours < 1 / 30:
        return "just now"
    if hours < 1:
        return f"{int(hours * 60)} min ago"
    if hours < 24:
        return f"{int(hours)}h ago"
    days = int(hours // 24)
    return f"{days} day{'s' if days > 1 else ''} ago"


identity = read_json("world/identity.json", {})
memory = read_json("world/memory.json", {})
plan = read_json("world/plan.json", {})
status = read_json("world/status.json", {})
usage = read_json("world/usage.json", {})
diary = read_json("world/recent.json", [])
gallery = read_json("world/gallery.json", [])
writings = read_lines("world/writings.jsonl")
letters = read_lines("world/letters.jsonl")
# before letters.jsonl, only answered letters were kept (in replies.jsonl)
if not letters:
    letters = read_lines("world/replies.jsonl")
needs_history = read_lines("world/needs_history.jsonl")
bestiary = read_json("world/bestiary.json", {"points": 0, "step": 0, "kinds": {}})
pages_url = ""
if META.get("repo"):
    owner, repo = META["repo"].split("/", 1)
    pages_url = f"https://{owner.lower()}.github.io/{repo}/"

# ------------------------------------------------------------------ the knight's own code
# Streamlit re-runs this page after an update but keeps modules it imported before, so the
# page could end up calling old brain code (a letter once failed that way). Any brain module
# whose file has changed since it was loaded is loaded again, along with those after it in
# this list (they hold names taken from the ones before).
sys.path.insert(0, str(APP / "brain"))
BRAIN_MODULES = ("llm", "games", "known", "fireside", "letterbox", "visitors", "possessions",
                 "field_guide", "chronicle", "home", "whatsnew")


def fresh_brain():
    import importlib
    reload_rest = False
    for name in BRAIN_MODULES:
        module, just_loaded = sys.modules.get(name), False
        if module is None:
            module, just_loaded = importlib.import_module(name), True
        try:
            mtime = Path(module.__file__).stat().st_mtime
        except (OSError, TypeError):
            continue
        if not just_loaded and (reload_rest or getattr(module, "_page_loaded_mtime", None) != mtime):
            module = importlib.reload(module)
            reload_rest = True
        module._page_loaded_mtime = mtime


fresh_brain()
try:            # the live app (its key is a Streamlit secret): real calls are visitors', not a test (llm.test_room)
    sys.modules["llm"].LIVE = sys.modules["llm"].LIVE or "groq_api_key" in st.secrets
except Exception:
    pass
import fireside  # noqa: E402
import home  # noqa: E402
import chronicle  # noqa: E402
import games  # noqa: E402
import letterbox  # noqa: E402
import visitors  # noqa: E402
import whatsnew  # noqa: E402


@st.cache_resource(show_spinner=False)
def door_checks():
    """The checks of visitors' words, for everyone on this page together (visitors.DoorChecks)."""
    return visitors.DoorChecks()


@st.cache_resource(show_spinner=False)
def mail_lock():
    return letterbox.PasscodeLock()


def door_check(kind, words, screen):
    """True / False, or None if it couldn't be checked (then the words go no further). screen(brain) -> verdict."""
    key = secret("groq_api_key")
    if not key:
        return None

    def run():
        from llm import Brain
        brain = Brain(key, world=ROOT / "world", remember=False)
        try:
            verdict = screen(brain)
        except Exception as err:         # never the words in the logs
            print(f"[check] could not run: {type(err).__name__}", file=sys.stderr)
            verdict = None
        return verdict, brain.tokens_used
    return door_checks().ask(kind, st.session_state.setdefault("door_visit", uuid.uuid4().hex), words, run)


def checked(text, sender="a visitor", kind="answer"):
    """The quick AI check of a letter or answer (door_check). The workflow that posts it checks it again."""
    return door_check(kind, f"{sender}: {text}", lambda brain: letterbox.screen(brain, sender, text)[0])


# ------------------------------------------------------------------ visits (knock, gift, candle, question)

VISITS_PER_DAY = 100          # all visits together; past this the gate is shut until tomorrow
PER_VISIT = {"knock": 1, "gift": 2, "candle": 1, "question": 1, "answer": 3, "help": 99}   # (help: once per being, see help_section)   # per visitor, per visit (and one answer per question)


def secret(key):
    try:
        return str(st.secrets[key]).strip()
    except Exception:            # (a local test run can hand one in as KNIGHT_APP_<NAME>; the live app never does)
        return os.environ.get(f"KNIGHT_APP_{key.upper()}", "").strip()


def keeper_day_start():
    now = dt.datetime.now(dt.timezone.utc)
    return (now - dt.timedelta(hours=5)).replace(hour=0, minute=0, second=0, microsecond=0) + dt.timedelta(hours=5)


@st.cache_data(ttl=45, show_spinner=False)
def todays_visits():
    """Visits since yesterday evening, straight from the Visit runs on GitHub, or None."""
    if not META.get("repo"):
        return None
    since = keeper_day_start() - dt.timedelta(hours=6)          # back to 6 PM yesterday, for candles
    url = (f"https://api.github.com/repos/{META['repo']}/actions/workflows/visit.yml/runs?per_page=100"
           f"&created=%3E%3D{since.strftime('%Y-%m-%dT%H:%M:%SZ')}")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "knight-keep-home/1.0"}
    if secret("github_token"):
        headers["Authorization"] = f"Bearer {secret('github_token')}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as r:
            runs = json.load(r).get("workflow_runs", [])
    except Exception as err:
        print(f"[visits] couldn't read today's visits: {err}", file=sys.stderr)
        return None
    found = []
    for run in runs:
        parsed = visitors.parse_title(run.get("display_title"))
        if parsed and run.get("conclusion") not in ("failure", "cancelled"):
            found.append({"kind": parsed[0], "item": parsed[1], "who": parsed[2],
                          "time": run.get("created_at", "").replace("Z", "+00:00")})
    return found


def visit_counts(found):
    """Knocks today and candles in the window now, as the keep shows them."""
    if found is None:
        return None
    now = dt.datetime.now(dt.timezone.utc)
    start = keeper_day_start().isoformat()
    evening = (now - dt.timedelta(hours=5)).replace(hour=18, minute=0, second=0, microsecond=0) + dt.timedelta(hours=5)
    if now < evening:
        evening -= dt.timedelta(days=1)
    knocks = sum(1 for r in found if r["kind"] == "knock" and r["time"] >= start)
    candles = sum(1 for r in found if r["kind"] == "candle" and r["time"] >= evening.isoformat())
    return {"knocks_today": min(knocks, visitors.DAILY_CAPS["knock"]),
            "candles_tonight": min(candles, visitors.DAILY_CAPS["candle"]) if visitors.is_candle_time() else 0,
            "updated": now.replace(microsecond=0).isoformat()}


def send_visit(kind, item="-", token=None, who=""):
    """Press the Visit workflow's button; its run checks the visit and records it.
    (token: the gate key, handed in when this runs outside a page run, as a finished game does;
    who: the visitor's fingerprint, see visitor_who.)"""
    inputs = {"kind": kind, "item": item, **({"who": who} if who else {})}
    body = json.dumps({"ref": META.get("branch", "main"), "inputs": inputs}).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.github.com/repos/{META['repo']}/actions/workflows/visit.yml/dispatches",
        data=body, method="POST",
        headers={"Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "Authorization": f"Bearer {token or secret('github_token')}",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "knight-keep-home/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status == 204
    except Exception as err:
        print(f"[visits] could not record a visit: {err}", file=sys.stderr)
        return False


# ------------------------------------------------------------------ the keep, in 3D
# The same page the knight's website serves, with its current state handed in directly.
keep_state = read_json("docs/data/state.json", {})
live_counts = visit_counts(todays_visits())
if live_counts:
    keep_state["visits"] = live_counts
svgs = {g["file"]: read_text(f"docs/{g['file']}") or "" for g in keep_state.get("gallery", [])}
keep_page = (APP / "docs" / "keep.html").read_text(encoding="utf-8")
# In the browser the keep re-reads its state from the website (GitHub Pages) every minute.
asset_base = os.environ.get("KEEP_ASSET_BASE") or PAGES or (f"{RAW}/docs/" if RAW else None)   # (KEEP_ASSET_BASE: local tests)
payload = json.dumps({"state": keep_state, "svgs": svgs, "asset_base": asset_base})
GAMES_SHOWN = games.OPEN or "games" in st.query_params
FIRE_SHOWN = fireside.OPEN or "fire" in st.query_params
GALLERY_SHOWN = bool(gallery)
tab_labels = (["Keep", "New", "Diary", "Mind", "Bestiary", "Archive", "Workshop"] + (["Gallery"] if GALLERY_SHOWN else [])
              + ["Writings", "Visit", "Letters"] + (["Games"] if GAMES_SHOWN else []) + ["About"])
records = home.field_guide.records(bestiary)
home.field_guide.BASE = asset_base or ""   # the drawings load from the website, only as they scroll into view
style = (APP / "brain" / "home.css").read_text(encoding="utf-8")
st.html(f"<style>{style}\n{home.navigation(tab_labels)}</style>")
# Only trusted, static code enters the viewer. Writing and correspondence stay in sanitised st.html.
dock = (APP / "brain" / "observatory.html").read_text(encoding="utf-8")
keep_page = keep_page.replace('<script id="knight-data"', dock + '<script id="knight-data"')
page_time = dt.datetime.now(dt.timezone.utc)
st.html(home.masthead(identity, keep_state, page_time))
with st.container(key="keep"):
    st.iframe(keep_page.replace("__DATA__", payload.replace("</", "<\\/")), height=600)


def seems_unwell(state):
    """Several check-ins failed in a row, or none got through for half a day (its alarm may have
    stopped): the keeper should take a look (see MAINTAINING.md)."""
    if (state.get("health") or {}).get("unwell"):
        return True
    try:
        quiet = dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(state.get("needs_at") or "")
    except (TypeError, ValueError):
        return False
    return quiet > dt.timedelta(hours=12)


if seems_unwell(keep_state):
    st.markdown(f"<p class='muted' style='text-align:center;color:#d9a7a0'>{escape(identity.get('name', 'The knight').split()[0])} "
                "seems unwell: his last few check-ins didn't go through. He should be back soon.</p>",
                unsafe_allow_html=True)
# How fresh this page is, and where it got its data (handy when something looks out of date).
sources = sorted({read_source(rel)[1] for rel in ("world/identity.json", "world/recent.json",
                                                  "docs/data/state.json")} - {""})
fresh = f"Last woke {when(identity.get('last_wake', '')) or '—'}"
if sources:
    fresh += " · read from " + " and ".join(sources)
links = (f' · <a href="{escape(pages_url)}keep.html" target="_blank" rel="noopener">Open full screen ↗</a>'
         if pages_url else "")


# The archive uses the deployed index. No extra network wait on Keep or Visit.
@st.cache_data(max_entries=2, show_spinner=False)
def saved_archive(path, version):
    return chronicle.read_index(path)


def archive_entries():
    """(every dated public entry, the saved index), for the Archive and What's New."""
    path = ROOT / "docs/data/archive.json"
    try:
        saved = saved_archive(path, path.stat().st_mtime_ns)
    except OSError:
        saved = {}
    return chronicle.timeline(page_time, identity, records, memory.get("projects"),
                              writings, gallery, saved), saved


# Streamlit's hosting keeps a page's own cookies from the app (st.context.cookies is empty there, though not on
# your own computer), so never read them that way: the browser hands them over itself, once, a moment after the
# page opens. Everything that needs one reads kept_note, and copes with not knowing yet.
VISITOR_COOKIE, LOOK_COOKIE = "keep_visitor", "keep_look"
NOTES = (whatsnew.SEEN, whatsnew.READ, VISITOR_COOKIE, LOOK_COOKIE)
NOTES_JS = """
export default function (component) {
  const { data, setStateValue } = component;
  if (data) return;   // (already told)
  const kept = name => (document.cookie.split('; ').find(c => c.startsWith(name + '=')) || '').slice(name.length + 1, name.length + 41);
  setStateValue('kept', %s.map(kept).join('|'));
}
""" % json.dumps(NOTES)


@st.cache_resource(show_spinner=False)
def notes_bridge():
    return st.components.v2.component("notes_bridge", js=NOTES_JS)


def hear_notes(state):
    """Take in what this browser has kept (the same page, its own visitor only). True once it has answered."""
    told = notes_bridge()(data="told" if "kept" in state else "", key="notes_bridge", on_kept_change=lambda: None)
    said = getattr(told, "kept", None)
    if "kept" not in state and isinstance(said, str) and said.count("|") == len(NOTES) - 1:
        state.kept = dict(zip(NOTES, (part[:40] for part in said.split("|"))))
    return "kept" in state


def kept_note(state, name):
    return (state.get("kept") or {}).get(name, "")


@st.fragment   # the browser's answer reruns only this part, so the keep above doesn't reload
def whats_new():
    """What is going on now, and what they missed (brain/whatsnew.py). Their last visit is worked out once a
    session, so what this page says about it doesn't move while they look around."""
    state, notes = st.session_state, st.container()
    if not hear_notes(state):
        notes.html(whatsnew.page(None, None, 0, tab_labels, titles, when))
        return
    if "last_here" not in state:
        state.last_here = whatsnew.last_visit(kept_note(state, whatsnew.SEEN), page_time)
    since, lines, newest, gifts = state.last_here, [], 0, []
    if since:
        lines, newest = whatsnew.news(since, page_time, diary, archive_entries()[0], records, letters,
                                      read_lines("world/answers.jsonl"), keep_state.get("gate") or [])
        # Only the pile is cached. Match it privately on each run, without minting a visitor code.
        if kept_secret(state) and (who := visitor_who(state)):
            gifts = whatsnew.gift_news(page_time, who, read_json("world/gifts.json", []),
                                       gallery, memory.get("pastimes"))
    if whatsnew.unread(newest, kept_note(state, whatsnew.READ)):
        notes.html(whatsnew.dot(tab_labels.index("New") + 1))
    notes.html(whatsnew.page(since, lines, newest, tab_labels, titles, when, gifts))


titles = home.titles(tab_labels, identity)   # (what the tabs say; the code keeps the short names)
tabs = dict(zip(tab_labels, st.tabs([titles[label] for label in tab_labels])))
with tabs["Keep"]:
    leaves = home.highlights(diary, records)
    if leaves:
        st.html(leaves)
    st.html(home.hill_image(keep_state, page_time, "small-hill"))
    st.html(f'<div class="keep-source"><span>{escape(fresh)}</span>'
            f'<span>Click the keep to use the keyboard{links}</span></div>')

for label, panel in tabs.items():
    if label != "Keep":
        with panel:
            st.html(home.destination(label, titles[label], FIRE_SHOWN))

# ------------------------------------------------------------------ diary
with tabs["Diary"]:
    if not diary:
        st.markdown("<p class='muted'>The diary is empty.</p>", unsafe_allow_html=True)
    else:
        st.html(home.daybook(diary, when))


@st.fragment
def archive_tab():
    entries, saved = archive_entries()
    if not entries:
        st.caption("No dated public entries are available yet.")
        return
    st.html(home.journal_heading(entries))
    if not saved or chronicle.moment(saved["born"]) != chronicle.moment(identity.get("born")):
        st.caption("The older crafts and building sketches are unavailable in this copy.")
    chooser = st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center", gap="xsmall")
    section = chooser.segmented_control("Collection", ["All", "Keep", "Works", "Bestiary"], width="content",
                                        default="All", key="archive_section", label_visibility="collapsed")
    selected = [e for e in entries if section in (None, "All", e.section)]
    if not selected:
        st.caption("No dated entries in this collection yet.")
        return
    pages = home.journal_pages(selected)
    key = "archive_leaf_" + (section or "All")
    if st.session_state.get(key, 0) >= len(pages):
        st.session_state[key] = 0

    def turn(step):
        st.session_state[key] = max(0, min(len(pages) - 1, st.session_state[key] + step))

    if len(pages) > 1:
        chooser.button("Latest", key="archive_latest", help="Go to the newest page", on_click=turn, args=(len(pages),),
                       disabled=st.session_state.get(key) == len(pages) - 1)
        with st.container(horizontal=True, vertical_alignment="center", gap="small"):
            st.button("←", key="archive_back", help="Previous page", on_click=turn, args=(-1,),
                      disabled=not st.session_state.get(key))
            leaf = st.selectbox("Archive page", range(len(pages)), format_func=lambda i: pages[i][0],
                                key=key, label_visibility="collapsed")
            st.button("→", key="archive_forward", help="Next page", on_click=turn, args=(1,),
                      disabled=leaf == len(pages) - 1)
    else:
        leaf = 0
    st.html(home.journal_page(pages[leaf][1], leaf + 1, len(pages)))
    if len(pages) > 1:   # (brain/observatory.html returns you to the top of the leaf when these turn it)
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.button("← Earlier", key="archive_end_back", on_click=turn, args=(-1,), disabled=leaf == 0)
            st.button("Later →", key="archive_end_forward", on_click=turn, args=(1,), disabled=leaf == len(pages) - 1)


with tabs["Archive"]:
    archive_tab()


# ------------------------------------------------------------------ games: the game stone (brain/games.py, docs/games.js)
# One stone for everyone on this page: whoever is here sees the game in the keep above. The table lives in
# this app's memory; the Games tab hands it to the keep every two seconds through a tiny bridge on the page
# (window.__gameBridge), and the keep hands back the moves.
GAME_BRIDGE_JS = """
export default function (component) {
  const { data, setTriggerValue } = component;
  const before = window.__gameBridge;
  window.__gameBridge = { v: ((before && before.v) || 0) + 1, data, send: m => setTriggerValue('act', Object.assign({}, m, { at: Date.now() + Math.random() })) };
}
"""
SOON = "quoits, skittles, kubb, liar's dice, and twenty questions"


@st.cache_resource(show_spinner=False)
def game_bridge():
    return st.components.v2.component("game_stone_bridge", js=GAME_BRIDGE_JS)


@st.cache_resource(show_spinner=False)
def talk_allowance():
    """His talk with visitors at the keep (the game stone and the fire) shares one daily allowance
    (games.GAMES_BUDGET), apart from his own."""
    return games.Allowance()


def public_check(tag):
    """check(text): True if lines he says to a visitor may be shown (llm.PUBLIC_POLICY), None if it couldn't run."""
    speak = talker(tag)

    def check(text):
        import llm
        reply = speak(llm.PUBLIC_POLICY, "TASK: check\n\nLines a character says to a visitor:\n\n" + text,
                      fireside.CHECK_TOKENS, True, job="check", temperature=.2)
        return llm.read_verdict(reply)[0] if reply else None
    return check


def talker(tag):
    """speak(system, prompt, max_tokens, json_mode, job=None): one call in his voice, from the talk
    allowance (his own model first, then the checker's), or None."""
    allowance, key = talk_allowance(), secret("groq_api_key")

    def speak(system, prompt, max_tokens, json_mode, job=None, temperature=.9):
        job = (job if job and allowance.has(job) else None) if job else allowance.pick()
        if not (key and job):
            return None
        from llm import Brain
        brain = Brain(key, world=ROOT / "world", remember=False)
        try:
            return brain.chat([{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                              max_tokens=max_tokens, model=job, json_mode=json_mode, effort="low", temperature=temperature)
        except Exception as err:     # never the prompt in the logs
            print(f"[{tag}] no words this time: {type(err).__name__}", file=sys.stderr)
            return None
        finally:
            allowance.spend(job, brain.tokens_used)
            print(f"[{tag}] {job}: {brain.tokens_used} tokens (today {allowance.used[job]})", file=sys.stderr)
    return speak


@st.cache_resource(show_spinner=False)
def game_stone():
    """The one game stone, shared by everyone on this page. His lines come from his own model with
    the talk allowance (talk_allowance); a finished game goes to him as a visit."""
    token = secret("github_token")
    speak = talker("games")

    def record(snapshot):
        item = games.visit_item(snapshot)
        if not (token and META.get("repo")):
            print(f"[games] a game ended (no gate key here, so not sent): {item}", file=sys.stderr)
            return
        if not send_visit("game", item, token=token):
            print("[games] a finished game could not be sent", file=sys.stderr)

    return games.Table(speak=speak, record=record, check=public_check("games"))


# ------------------------------------------------------------------ sit by the fire (brain/fireside.py)
# One seat across his hearth, shared by everyone on this page like the game stone: the Visit tab hands the
# sitting to the keep above every two seconds (window.__fireBridge); the keep walks the guest in and shows
# what is said. Hidden until released (fireside.OPEN), or with ?fire in the address (a preview).
FIRE_BRIDGE_JS = """
export default function (component) {
  const { data } = component;
  const before = window.__fireBridge;
  window.__fireBridge = { v: ((before && before.v) || 0) + 1, data };
}
"""


@st.cache_resource(show_spinner=False)
def fire_bridge():
    return st.components.v2.component("fire_bridge", js=FIRE_BRIDGE_JS)


@st.cache_resource(show_spinner=False)
def hearth():
    """The seat across his hearth. His one call per sitting and its public check come from the talk
    allowance; a finished sitting goes to him as a visit (with the sitter's fingerprint)."""
    token, speak = secret("github_token"), talker("fire")

    def record(snapshot):
        item = fireside.visit_item(snapshot)
        if not (token and META.get("repo")):
            print(f"[fire] a sitting ended (no gate key here, so not sent): {item}", file=sys.stderr)
            return
        if not send_visit("sit", item, token=token, who=snapshot.get("who") or ""):
            print("[fire] a finished sitting could not be sent", file=sys.stderr)

    return fireside.Hearth(speak=speak, check=public_check("fire"), record=record)


@st.fragment(run_every=2)   # the table, every two seconds (just this part reruns; the keep above stays)
def games_tab():
    state = st.session_state
    sid = state.setdefault("game_sid", uuid.uuid4().hex)
    stone = game_stone()
    now_state = read_json("docs/data/state.json", {}) or keep_state
    memory = read_json("world/memory.json", {}) or {}
    stone.context(now_state, identity)
    stone.seen(sid)

    def ask(name, game):
        if FIRE_SHOWN and hearth().busy():
            state.game_note = "He's sitting by the fire with someone just now. Try again after."
            return False
        ok, said = stone.invite(sid, name, game, now_state, identity, memory.get("games"))
        state.game_note = said
        return ok

    result = game_bridge()(data=stone.view(sid), key="game_bridge", on_act_change=lambda: None)
    act = getattr(result, "act", None)
    if isinstance(act, dict) and act.get("at") != state.get("game_last_act"):
        state.game_last_act = act.get("at")
        kind = act.get("kind")
        if kind == "move":
            stone.move(sid, act.get("n"), act.get("move"), act.get("side"), str(act.get("moment") or "")[:20],
                       str(act.get("board") or "")[:900], act.get("end"))
        elif kind == "seated":
            stone.start_line(sid)
        elif kind == "leave":
            stone.leave(sid)
        elif kind == "again" and state.get("game_choice"):
            ask(*state.game_choice)
    view = stone.view(sid)
    table, me = view["table"], view["me"]
    knight = identity.get("name") or "The knight"

    st.markdown(f"{escape(knight)} plays visitors over the courtyard's low south wall, on a flat stone he "
                "keeps there. You stay on the road side; the board comes up over the keep above, and "
                "everyone here can watch. Whether he plays is up to him.")
    if table and me == "player":
        if table["status"] == "asking":
            st.info("You've called over the wall. He's thinking about it…")
        elif table["status"] == "playing":
            st.success("You're at the stone. Play on the board over the keep above.")
        elif table["status"] == "declined":
            st.info("He chose not to play this time." if table["reason"] == "choice"
                    else "No answer came from the wall this time.")
        else:
            st.info("The game is over. The board above has the end of it.")
    elif table and table["status"] == "declined":
        st.info("No game started this time.")
    elif table:
        who = escape(table.get("name") or "A visitor")
        game_name = games.GAMES[table["game"]]["name"]
        st.info(f"{who} is at the stone ({game_name}). Watch it in the keep above (the ♟ button there); "
                "the stone is free again when they're done.")
    else:
        c1, c2 = st.columns([3, 2])
        game = c1.radio("Game", list(games.GAMES), format_func=lambda g: games.GAMES[g]["name"].capitalize(),
                        horizontal=True, key="game_pick")
        who = c2.text_input("Name for this game (optional)", key="game_name", max_chars=16,
                            placeholder="letters only", help=f"{knight} may say it. Anyone using the same name shares its game record.")
        if st.button("♟ Call him over to play", key="game_ask"):
            who, said = settle_name(who)
            if who is None:
                st.warning(said)
            else:
                state.game_choice = (who, game)
                ask(who, game)
                state.game_note = " ".join(x for x in (state.game_note, said) if x)
                st.rerun(scope="fragment")
        if state.get("game_note"):
            st.caption(state.game_note)
    if state.get("game_note") and table and me == "player" and table["status"] == "declined":
        state.game_note = ""
    st.markdown("#### The rules")
    for gid, g in games.GAMES.items():
        with st.expander(g["name"].capitalize()):
            st.markdown(games.RULES[gid])
    st.caption(f"Coming to the stone later: {SOON}.")


@st.fragment(run_every=2)   # the seat by the fire, every two seconds (just this part reruns; the keep above stays)
def fire_section():
    state = st.session_state
    sid = state.setdefault("fire_sid", uuid.uuid4().hex)
    seat, stone = hearth(), game_stone()
    seat.seen(sid)
    view = seat.view(sid)
    fire_bridge()(data=view, key="fire_bridge")
    sitting, me = view["sit"], view["me"]
    knight = identity.get("name") or "The knight"
    st.markdown("#### Sit by the fire")

    def say_lines(lines):
        for l in lines[-6:]:
            if l["who"] == "rooken":
                st.html(f"<div class='entry'><div class='when'>{escape(knight.split()[0])}</div>{escape(l['text'])}</div>")
            elif l.get("kind") == "do":     # (something they do, not words: the deck's button, as it happened)
                st.markdown(f"<p class='muted'><i>↳ {escape(l['text'])}</i></p>", unsafe_allow_html=True)
            else:
                st.markdown(f"<p class='muted'><i>{escape(sitting.get('name') or ('You' if me == 'sitter' else 'The visitor'))}: "
                            f"{escape(l['text'])}</i></p>", unsafe_allow_html=True)

    if sitting and me == "sitter":
        status = sitting["status"]
        if status == "asking":
            st.info("You've asked at the gate. He's thinking about it…")
        elif status == "declined":
            say_lines(sitting["lines"])
            # A sitting already cached during an update may have no reason.
            st.info({"choice": "He declined company this time.",
                     "quiet": "No answer from the hall this time."}.get(sitting.get("reason"), "Not this time."))
        elif status in ("coming", "sitting"):
            st.success("He lets you in. You're on the log across the hearth from him: watch the keep above."
                       if status == "sitting" else "He lets you in. You walk in through the gate and his doorway…")
            say_lines(sitting["lines"])
            if status == "sitting":
                ready = sitting.get("can_pick")
                replies = sitting.get("replies") or []
                if replies:                                   # he has asked you something: answer, or just smile
                    st.caption("He's asked you something. Answer with one of these, or just smile.")
                    for pid, words in replies:                # (clicks run before the section is drawn again: on_click)
                        st.button(words, key=f"fire_{pid}", disabled=not ready, use_container_width=True,
                                  on_click=seat.pick, args=(sid, pid))
                picks = sitting.get("picks") or []
                if picks:
                    cols = st.columns(len(picks))
                    for col, (pid, words) in zip(cols, picks):
                        col.button(words, key=f"fire_{pid}", disabled=not ready, use_container_width=True,
                                   on_click=seat.pick, args=(sid, pid))
                q, b = st.columns(2)
                q.button("Sit quietly a while", key="fire_quiet", use_container_width=True,
                         disabled=not ready or bool(replies) or sitting.get("quiet_done"), on_click=seat.pick, args=(sid, fireside.QUIET))
                b.button("Say goodnight" if fireside.dark() else "Say goodbye", key="fire_bye", use_container_width=True,
                         on_click=seat.pick, args=(sid, fireside.BYE))
                if not ready:
                    st.caption("…")
        else:
            say_lines(sitting["lines"])
            st.info("You've gone back out through the gate.")
        return
    if sitting and sitting["status"] not in ("declined",):
        who = escape(sitting.get("name") or "A visitor")
        st.info(f"{who} is sitting with him by the fire. Watch it in the keep above; the seat is free again when they've gone.")
        say_lines(sitting["lines"])
        return
    st.markdown(f"Ask at the gate to come in and sit with {escape(knight)} by his fire a while. Whether he lets you "
                "in is up to him. You won't type anything: you choose what to say from a few things. Everyone here "
                "sees the two of you by the fire in the keep above.")
    look_section(state)
    c1, c2 = st.columns([3, 2])
    c1.text_input("A name he may call you (optional)", key="fire_name", max_chars=16, placeholder="letters only",
                        help=f"{knight} may say it, and hear of your visit later.")
    c2.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)

    def ask():
        name, said = settle_name(state.get("fire_name"))
        if name is None:
            state.fire_note = said
            return
        now_state = read_json("docs/data/state.json", {}) or keep_state
        fingerprint = visitor_who(state)
        table = stone.view(sid)["table"]
        ok, state.fire_note = seat.invite(sid, fingerprint, name, now_state, identity, fire_context(fingerprint),
                                          game_busy=bool(table and table["status"] in ("asking", "playing")),
                                          look=chosen_look(state))
        state.fire_note = " ".join(x for x in (state.fire_note, said) if x)
        state.fire_keep_cookie = ok
    c2.button("🔥 Ask to sit by his fire", key="fire_ask", use_container_width=True, on_click=ask)
    if state.pop("fire_keep_cookie", False):
        remember_visitor(state)
    if state.get("fire_note"):
        st.caption(state.fire_note)


# How a visitor looks by the fire (fireside.LOOK_*): chosen here before they ask (the seat takes it at the gate, so
# never swapped mid-sitting), in plain words with no picture. Kept only in their own cookie on this page, beside
# their secret: never in the visit's record, its run title or anywhere on GitHub. Left to chance, the fingerprint
# picks, as before.
LOOK_PARTS = (("fire_hair", "Hair", fireside.LOOK_HAIR), ("fire_build", "Build", fireside.LOOK_BUILD),
              ("fire_cloak", "Cloak", fireside.LOOK_CLOAK))


def chosen_look(state):
    """This visitor's choice as fireside.look_choice gives it: what they set on this page (fire_look, which outlives
    the boxes while they sit), else what their browser had kept when the page opened."""
    if "fire_look" in state:
        return state.fire_look
    return fireside.look_choice(kept_note(state, LOOK_COOKIE))


def look_section(state):
    # (the boxes start at what they chose before, once the browser has said; never over a choice made meanwhile)
    if "fire_hair" not in state or ("kept" in state and "look_filled" not in state and "fire_look" not in state):
        if "kept" in state:
            state.look_filled = True
        for (key, _, opts), v in zip(LOOK_PARTS, chosen_look(state)):
            state[key] = opts[v - 1] if v else fireside.CHANCE

    def changed():
        state.fire_look = fireside.look_choice([(opts.index(state[key]) + 1) if state.get(key) in opts else 0
                                                for key, _, opts in LOOK_PARTS])
        state.fire_look_changed = True
    with st.expander("How you look by the fire"):
        st.caption("If he lets you in, this is how you'll look walking in and sitting across the hearth from him. "
                   "Anything left to chance stays as it would have been.")
        for col, (key, label, opts) in zip(st.columns(3), LOOK_PARTS):
            col.selectbox(label, (fireside.CHANCE,) + opts, key=key, on_change=changed)
    if state.pop("fire_look_changed", False):          # (kept for next time: their own cookie, a year)
        st.iframe("<script>try{window.parent.document.cookie="
                  f"'{LOOK_COOKIE}={fireside.look_cookie(chosen_look(state))}; max-age=31536000; path=/; SameSite=Lax; Secure'"
                  "}catch(e){}</script>", height=1)


def fire_context(fingerprint):
    """What he knows going in: his diary today (the last two entries); plain facts about a visitor he has
    seen before, his own name for them and what they told him at his fire (never his private note on them);
    and what's happened today that the room-now picks can touch on (the being that came, today's visits)."""
    from llm import diary_excerpt
    today = fireside.keeper_date()
    recent = [diary_excerpt(e, 300) for e in diary[-2:]
              if e.get("time") and fireside.keeper_date(dt.datetime.fromisoformat(e["time"])) == today]
    rec = ((read_json("world/known.json", {}).get("people") or {}).get(fingerprint) if fingerprint else None) or {}
    being = ""
    last = (read_text("world/encounters.jsonl") or "").strip().splitlines()[-1:]
    try:
        met = json.loads(last[0]) if last else {}
        if (met.get("steps") and not met.get("driven_off_by_visitors") and met.get("time")
                and fireside.keeper_date(dt.datetime.fromisoformat(met["time"])) == today):
            being = ((read_json("world/bestiary.json", {}).get("kinds") or {}).get(met.get("kind")) or {}).get("name") or ""
    except (ValueError, TypeError, AttributeError):
        being = ""
    start = keeper_day_start().isoformat()
    visits = [v for v in todays_visits() or [] if v["time"] >= start]
    count = lambda kind: sum(1 for v in visits if v["kind"] == kind)
    return {"recent": recent, "known": fireside.known_line(rec), "call": rec.get("call") or "",
            "days": len(rec.get("days") or []), "fire": rec.get("fire") or {}, "being": being,
            "candles": count("candle"), "gifts": count("gift"), "games": count("game")}


# ------------------------------------------------------------------ visit
def react_in_keep(kind, item="-"):
    """Show the visit in the 3D keep above right away (just on this screen; Rooken itself
    notices at its next wake-up). A tiny same-page script finds the keep and tells it."""
    data = json.dumps({"kind": kind, "item": item}).replace("</", "<\\/")
    st.iframe("<script>try{for(const f of window.parent.document.querySelectorAll('iframe')){"
              "const k=f.contentWindow&&f.contentWindow.__keep;"
              f"if(k&&k.visitorArrived){{k.visitorArrived({data});break;}}}}}}catch(e){{}}</script>", height=1)


def ask_section(name, state, today, of_kind, visit):
    """Rooken's own question at the gate, if it has one up, and what visitors answered."""
    asks = read_json("world/asks.json", {"current": None, "past": []})
    ask, past = asks.get("current"), [p for p in asks.get("past", []) if p.get("response")]
    if not ask and not past:
        return
    st.markdown(f"#### {escape(name)} asks")
    if ask:
        options = ask.get("options") or []
        st.html(f"<div class='entry'><div class='when'>{escape(when(ask['time']))} · left at the gate by "
                f"{escape(name)}</div><strong>{escape(ask['text'])}</strong></div>")
        done_key = f"answered_{ask['id']}"
        waiting = sum(1 for r in today if r["kind"] == "answer" and r["item"].startswith(ask["id"] + ":"))
        if state.get(done_key):
            st.caption(f"Thanks for answering! {name} reads answers when he next wakes.")
        elif of_kind("answer") >= visitors.DAILY_CAPS["answer"]:
            st.caption(f"{name} has had plenty of answers today. Come back tomorrow!")
        else:
            def answered(item):
                if visit("answer", item, f"Answer left at the gate. {name} reads answers when he next wakes."):
                    state[done_key] = True
            if options:
                cols = st.columns(len(options))
                for i, (col, option) in enumerate(zip(cols, options)):
                    if col.button(option, key=f"opt_{ask['id']}_{i}", use_container_width=True):
                        answered(f"{ask['id']}:o{i}")
            else:
                with st.form(f"answer_{ask['id']}", clear_on_submit=True, border=False):
                    words = st.text_input("Your answer", max_chars=170, placeholder="A line is plenty",
                                          label_visibility="collapsed")
                    if st.form_submit_button("Leave your answer"):
                        text = visitors.clean_answer(words)
                        if not text:
                            st.warning("That answer can't be posted. Keep it to a short line, without links.")
                        else:
                            with st.spinner("Checking it…"):
                                verdict = checked(text)
                            if verdict is False:
                                st.warning("That answer couldn't be posted. Please reword it.")
                            elif verdict is None:
                                st.info("Answers can't be checked just now, so yours wasn't left. Please try again later.")
                            else:
                                answered(f"{ask['id']}:t:{text}")
        tally = ask.get("tally") or {}
        if options and any(tally.values()):
            st.html("<p class='muted'>So far: " + " · ".join(f"{escape(o)} {tally.get(str(i), 0)}" for i, o in enumerate(options)) + "</p>")
        said = ask.get("said") or []
        if said:
            # (st.html, never st.caption or st.markdown: those would turn a visitor's words into links and pictures)
            st.html("<p class='muted'>Visitors said: " + " · ".join(f"“{escape(s['text'])}”" for s in said[-6:]) + "</p>")
        if waiting:
            st.caption(f"{waiting} answer{'s' if waiting > 1 else ''} today, waiting for {name} to read.")
        if ask.get("response"):
            st.html(f"<div class='entry'><div class='when'>{escape(name)} replied</div>"
                    f"{escape(ask['response']['text'])}</div>")
    if past:
        with st.expander("Earlier questions"):
            for p in reversed(past[-6:]):
                st.html(f"<p><strong>{escape(p['text'])}</strong><br>{escape(p['response']['text'])}</p>")


def settle_name(typed):
    """A name to be remembered by, checked: (the name to use, what to tell them). None: ask again. A name that
    couldn't be checked is left out, and the visit goes ahead without it (the Visit run checks it again too)."""
    name = (typed or "").strip()
    if not name:
        return "", ""
    if not visitors.NAME.fullmatch(name):
        return None, "Names are letters only, 2 to 16 of them. Or leave it blank."
    verdict = door_check("name", name, lambda brain: visitors.screen_name(brain, name))
    if verdict is False:
        return None, "That name can't be used. Try another, or leave it blank."
    return (name, "") if verdict else ("", "(Your name couldn't be checked just now, so it was left out.)")


# Who a visitor is (brain/known.py): a long random secret kept in their cookie, which never leaves
# this page; every visit carries only a keyed fingerprint of it (12 hex characters). The key is the
# visitor_key secret, so a fingerprint copied from the public list of visits can't be turned back
# into a secret, and the page only ever takes a secret, never a fingerprint. Nothing about the
# person: just a random code. An old 6-character tag (before 2026-12; it was public in the visit
# titles) is replaced quietly with a new secret on the next visit.
SECRET_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_")


def visitor_key():
    """The fingerprint key: the visitor_key secret (set it in the app's secrets; changing it makes
    everyone a stranger again). Until it's set, one derived from the gate key, which works the same
    but changes if the gate key is ever replaced."""
    import hashlib
    key = secret("visitor_key")
    if key:
        return key.encode("utf-8")
    gate = secret("github_token")
    return hmac.new(gate.encode("utf-8"), b"keep-visitor-v1", hashlib.sha256).digest() if gate else b""


def kept_secret(state):
    kept = kept_note(state, VISITOR_COOKIE)
    return kept if len(kept) == 32 and set(kept) <= SECRET_CHARS else ""


def visitor_who(state):
    """This visitor's fingerprint ('' if the page can't make one). Reads (or makes) their secret."""
    import hashlib
    import secrets as _secrets
    if not state.get("secret_kept") and (kept := kept_secret(state)):
        state.visitor_secret, state.secret_kept = kept, True      # (also when the browser answered only just now)
    elif "visitor_secret" not in state:
        state.visitor_secret, state.secret_kept = _secrets.token_urlsafe(24), False
    key = visitor_key()
    if not key:
        return ""
    return hmac.new(key, state.visitor_secret.encode("utf-8"), hashlib.sha256).hexdigest()[:12]


with tabs["New"]:
    whats_new()


def remember_visitor(state):
    """Keep the secret in a cookie on the home page (a year) once they've done something, so a
    reload, or coming back next week, is the same visitor. The same tiny same-page script as
    react_in_keep. A secret already there is never replaced: someone quicker than hear_notes stays who they were."""
    if state.get("secret_kept") or "visitor_secret" not in state:
        return
    st.iframe("<script>try{const d=window.parent.document;"
              f"if(!/(^|; ){VISITOR_COOKIE}=[\\w-]{{32}}(;|$)/.test(d.cookie))d.cookie="
              f"'{VISITOR_COOKIE}={state.visitor_secret}; max-age=31536000; path=/; SameSite=Lax; Secure'"
              "}catch(e){}</script>", height=1)
    state.secret_kept = "kept" in state   # (not settled until the browser has said what it had)


def help_section(name, state, found, visit):
    """A hostile or nuisance being at the keep, or whose signs have begun: visitors can help
    (DESIGN.md section 8). Each browser visit counts once per being; the meter is full at
    visitors.HELP_FULL helpers. A full meter sends a hostile one away before he meets it once a
    week at most; otherwise, and always for a nuisance, it only improves his odds."""
    now = dt.datetime.now(dt.timezone.utc)
    signs = dt.timedelta(minutes=visitors.HELP_SIGNS)
    here = [a for a in (keep_state.get("creatures") or {}).get("current", [])
            if a.get("nature") in visitors.HELP_NATURES and a.get("help_open", True)
            and dt.datetime.fromisoformat(a["start"]) - signs <= now < dt.datetime.fromisoformat(a["end"])]
    if not here:
        return
    me = visitor_who(state)            # the same visitor after a reload: the secret lives in a cookie
    if not me:
        return
    helped = state.setdefault("helped", [])
    events = [e for e in (found or []) if e["kind"] == "help"]
    for e in events:                   # what this visitor already helped with, before a reload too
        parsed = visitors.help_from(e)
        if parsed and parsed[1] == me and parsed[0] not in helped:
            helped.append(parsed[0])
    for a in here:
        meter = visitors.help_for(a, events)["count"]
        full, who = visitors.HELP_FULL, escape(name)
        coming = now < dt.datetime.fromisoformat(a["start"])
        hostile = a.get("nature") == "hostile"
        st.markdown(f"#### {'Something dangerous' if hostile else 'Something troublesome'} "
                    f"{'is coming to' if coming else 'is at'} the keep")
        sign = f" ({escape(a['sign'])})" if coming and a.get("sign") else ""
        if hostile and a.get("help_sends", True):
            what = (f"when {full} visitors have helped, it may leave before {who} has to face it, and if {who} "
                    f"faces it, the help makes it a little easier")
        elif hostile:
            what = (f"visitors already sent one away this week, so this time help can't send it away: it makes "
                    f"it a little easier for {who} to face it")
        else:
            what = (f"help can't send a nuisance away, but it makes it a little easier for {who} to "
                    f"deal with it")
        st.markdown(f"<p>{'There are signs of something on its way' + sign if coming else 'Something has come'}. "
                    f"You can help from outside the walls. Your help adds to everyone's: {what}. {who} still "
                    f"decides what to do. The meter takes in one helper every {visitors.HELP_GAP} minutes, so it "
                    f"fills over a little while.</p>", unsafe_allow_html=True)
        st.progress(min(1.0, meter / full), text=f"Helping drive it off: {min(meter, full)} of {full}")
        if a["id"] in helped:
            st.caption("You've helped with this one. Thank you!")
            continue
        c1, c2 = st.columns([3, 2])
        who = c1.text_input("A name to be remembered by (optional)", key=f"helpname-{a['id']}", max_chars=16,
                            placeholder="letters only, not your real name",
                            help=f"{name} may read it, as a plain fact, and may mention it in his diary.")
        c2.write("")
        if c2.button("📣 Help drive it off", key=f"help-{a['id']}", use_container_width=True):
            who, said = settle_name(who)
            if who is None:
                st.warning(said)
                continue
            if said:
                st.caption(said)
            item = f"{a['id']}:{me}" + (f":{who}" if who else "")
            if visit("help", item, f"You shout and clatter from beyond the walls. {name} hears of it "
                                   "within a minute or two."):
                helped.append(a["id"])


def gallery_cells(items):
    cells = []
    for item in reversed(items):
        svg = read_text(f"docs/{item['file']}")
        if not svg:
            continue
        data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        cells.append(f"<figure><img src='data:image/svg+xml;base64,{data}' alt='{escape(item['title'])}'>"
                     f"<figcaption>{escape(item['title'])} · {escape(when(item['time']))}</figcaption></figure>")
    return f"<div class='gal'>{''.join(cells)}</div>"


def helpers_roll(name):
    """The roll of helpers: recent deeds, newest first, with a small count of each name's deeds.
    Not a ranking (names aren't unique), and only screened names, never the visitor tags."""
    roll = (keep_state.get("creatures") or {}).get("helpers") or {}
    deeds = roll.get("deeds") or []
    if not deeds:
        return
    st.markdown("#### Recent helpers")
    lines = []
    for d in deeds[:5]:
        try:
            day = (dt.datetime.fromisoformat(d["time"]) - dt.timedelta(hours=5))
            old = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(d["time"])).days >= 6
            label = day.strftime("%b %d").replace(" 0", " ") if old else day.strftime("%A")
        except (KeyError, ValueError):
            label = ""
        line = visitors.roll_line(d, roll.get("counts"), name)
        lines.append(f"<div>{escape(line)}<span class='when'> · {escape(label)}</span></div>")
    st.markdown("<div class='entry'>" + "".join(lines) + "</div>", unsafe_allow_html=True)


@st.fragment   # pressing a button here reruns only this part, so the keep above doesn't reload
def visit_tab():
    name = identity.get("name") or "the knight"
    state = st.session_state
    state.setdefault("visits_made", {})
    found = todays_visits()
    counts = visit_counts(found) or keep_state.get("visits") or {}
    kept = keep_state.get("gift_count", len(keep_state.get("gifts") or []))
    st.markdown(f"Stop by the gate. You can't go in (unless {escape(name)} lets you sit by his fire), but he "
                "notices who came by when he next wakes (usually within two hours). No passcode needed, "
                "and nothing you do here can change who he is." if FIRE_SHOWN else
                f"Stop by the gate. You can't go in, and {escape(name)} won't come out to chat, but he "
                "notices who came by when he next wakes (usually within two hours). No passcode needed, "
                "and nothing you do here can change who he is.")
    cols = st.columns(3)
    cols[0].metric("Knocks today", counts.get("knocks_today", 0))
    cols[1].metric("Candles in the window", counts.get("candles_tonight", 0))
    cols[2].metric("Gifts he has kept", kept)
    if FIRE_SHOWN:
        fire_section()

    if not (secret("github_token") and META.get("repo")):
        st.markdown("<p class='muted'>The gate isn't open yet.</p>", unsafe_allow_html=True)
        return
    start = keeper_day_start().isoformat()
    today = [r for r in (found or []) if r["time"] >= start]
    if len([r for r in today if r["kind"] not in ("help", "game")]) >= VISITS_PER_DAY:
        st.info(f"The gate is quiet for today: {escape(name)} has had a lot of visitors. Come back tomorrow!")
        return
    of_kind = lambda kind: sum(1 for r in today if r["kind"] == kind)

    def visit(kind, item, thanks):
        made = state.visits_made
        if made.get(kind, 0) >= PER_VISIT[kind]:
            st.info("That's plenty for one visit. Come back another time!")
            return
        if of_kind(kind) >= visitors.DAILY_CAPS[kind]:
            st.info(f"{escape(name)} has had plenty of those today. Come back tomorrow!")
            return
        with st.spinner("At the gate…"):
            ok = send_visit(kind, item, who=visitor_who(state))
        if ok:
            remember_visitor(state)
            made[kind] = made.get(kind, 0) + 1
            todays_visits.clear()
            st.success(thanks)
            react_in_keep(kind, item if kind in ("gift", "help") else "-")
        else:
            st.error("The gate didn't answer just now. Please try again in a little while.")
        return ok

    help_section(name, state, found, visit)
    helpers_roll(name)
    ask_section(name, state, today, of_kind, visit)

    st.markdown("#### Knock, or light a candle")
    left, right = st.columns(2)
    if left.button("🚪 Knock on the gate", use_container_width=True):
        visit("knock", "-", f"Knock knock. {name} will hear about it when he next wakes.")
    evening = visitors.is_candle_time()
    if right.button("🕯️ Light a candle in the window", use_container_width=True, disabled=not evening,
                    help=None if evening else "Candles are for the evening and night (6 PM to 7 AM, US Eastern)."):
        visit("candle", "-", "A small light in the window. It shows in the keep above in a minute or two.")

    st.markdown("#### Leave a gift by the door")
    gifts_today = [r["item"] for r in today if r["kind"] == "gift"]
    choices = {label: gid for gid, (_, label) in visitors.GIFTS.items()
               if gifts_today.count(gid) < visitors.GIFT_EACH}
    if choices:
        g1, g2 = st.columns([3, 2])
        picked = g1.selectbox("Gift", list(choices), label_visibility="collapsed")
        if g2.button("Leave it by the door", use_container_width=True):
            item = choices[picked]
            note = "" if item == "log" else " If he uses it later, check What’s New in this browser."
            visit("gift", item, "Sent to the gate." + note)
    else:
        st.markdown("<p class='muted'>The doorstep is full for today.</p>", unsafe_allow_html=True)

    st.markdown("#### Leave a question card")
    st.caption(f"Pick one of three cards. {name} may answer when he wakes, or may not; answers appear below.")
    pool = read_json("world/questions.json", {"days": []})
    if "cards" not in state:
        state.cards = visitors.draw_cards(pool=pool)
    texts = {qid: text for qid, text in state.cards}
    chosen = st.radio("Cards", list(texts), format_func=texts.get, label_visibility="collapsed")
    q1, q2 = st.columns(2)
    if q1.button("Leave this card at the gate", use_container_width=True):
        visit("question", chosen, f"Card left at the gate. {name} may answer it when he next wakes.")
    if q2.button("Draw three other cards", use_container_width=True):
        state.cards = visitors.draw_cards(pool=pool)
        st.rerun(scope="fragment")

    gate = keep_state.get("gate") or []
    if gate:
        st.markdown("#### Left at the gate for visitors")
        st.html(f"<div class='entry'><div class='when'>{escape(when(gate[-1]['time']))} · from {escape(name)}"
                f"</div>{escape(gate[-1]['text'])}</div>")
    answers = read_lines("world/answers.jsonl")
    st.markdown(f"#### {escape(name)} answered")
    if not answers:
        st.markdown("<p class='muted'>No answers yet.</p>", unsafe_allow_html=True)
    for a in reversed(answers[-10:]):
        st.html(f"<div class='entry'><div class='when'>{escape(when(a['time']))} · "
                f"{escape(a['question'])}</div>{escape(a['answer'])}</div>")


if GAMES_SHOWN:
    with tabs["Games"]:
        games_tab()

with tabs["Visit"]:
    visit_tab()

# ------------------------------------------------------------------ gallery
if GALLERY_SHOWN:
    with tabs["Gallery"]:
        st.markdown(gallery_cells(gallery[-48:]), unsafe_allow_html=True)

# ------------------------------------------------------------------ workshop
with tabs["Workshop"]:
    projects = sorted(memory.get("projects") or [], key=lambda p: p.get("updated", ""), reverse=True)
    if not projects:
        st.markdown("<p class='muted'>The workbench is bare.</p>", unsafe_allow_html=True)
    else:
        labels = {f"{p['title']} ({p.get('status', '')})": p for p in projects}
        chosen = labels[st.selectbox("His projects", list(labels))]
        st.html(f'<div class="entry workshop"><div class="when">{escape(chosen.get("status") or "Project")} · '
                f'version {escape(str(chosen.get("versions", 1)))}</div><h3>{escape(chosen["title"])}</h3>'
                f'<div class="prose">{escape(chosen.get("about", ""))}</div>'
                f'<div class="muted">Next: {escape(chosen.get("next") or "—")}</div></div>')
        page = read_text(f"docs/workshop/{chosen['slug']}.html")
        if page:
            # A walled-off frame: the page can run its own code but cannot reach this site.
            st.iframe(f"<iframe sandbox='allow-scripts' srcdoc=\"{escape(page, quote=True)}\" "
                            "style='box-sizing:border-box;width:100%;height:560px;border:1px solid #483b30;border-radius:4px;"
                            "background:#fff'></iframe>", height=575)
        if pages_url:
            st.markdown(f"[Open it on the knight's own website]({pages_url}workshop/{chosen['slug']}.html)")

# ------------------------------------------------------------------ writings
with tabs["Writings"]:
    if not writings:
        st.markdown("<p class='muted'>No writings yet.</p>", unsafe_allow_html=True)
    for w in reversed(writings[-20:]):
        st.html(home.writing(w, when))

# ------------------------------------------------------------------ mind
with tabs["Mind"]:
    if identity.get("self_description"):
        st.markdown("### In his own words")
        st.html(f"<div class='entry'>{escape(identity['self_description'])}</div>")
    sheet, added = identity.get("sheet") or {}, identity.get("added") or {}
    if sheet:
        st.markdown("### His character sheet")
        st.caption("Written by the knight when he was born. Lines marked ✦ he added later, "
                   "from what he noticed about himself.")
        if sheet.get("voice"):
            st.markdown(f"**Voice:** {escape(sheet['voice'])}", unsafe_allow_html=True)
        for section in ["traits", "values", "fears", "quirks"]:
            items = [escape(i) for i in sheet.get(section) or []]
            items += [f"✦ {escape(a['text'])}" for a in added.get(section, [])]
            if items:
                st.markdown(f"**{section.capitalize()}:** " + " · ".join(items), unsafe_allow_html=True)
    interests = memory.get("interests") or {}
    if interests:
        st.markdown("### Current fascinations")
        st.caption("These fade unless the knight keeps returning to them.")
        strongest = max(interests.values())
        for topic, strength in list(interests.items())[:10]:
            st.progress(min(1.0, strength / strongest), text=re.sub(r"([^\w\s])", r"\\\1", topic))   # (words, not Markdown)
    if memory.get("summary"):
        st.markdown("### His life so far, as he remembers it")
        st.markdown(f"<div class='entry'>{escape(memory['summary'])}</div>", unsafe_allow_html=True)
    pastimes = memory.get("pastimes") or []
    if pastimes:
        st.markdown("### Pastimes he came up with")
        st.caption("Things he invented for himself. Ones he stops doing fade away.")
        st.markdown("\n".join(
            f"- **{escape(p['name'])}**: {escape(p.get('about', ''))} "
            f"<span class='muted'>(at the {escape(p.get('place', ''))}, done {p.get('times', 0)} "
            f"time{'' if p.get('times', 0) == 1 else 's'})</span>" for p in pastimes), unsafe_allow_html=True)
    needs = keep_state.get("needs") or {}
    before = keep_state.get("needs_prev") or {}
    if needs and identity.get("name"):
        st.markdown("### How he feels")
        st.caption("As of his last wake-up; ▲▼ is the change since the one before. "
                   "In the keep above, the bars move live with what he's doing.")
        for name, value in needs.items():
            change = round(value - before[name]) if name in before else 0
            mark = f"  ▲{change}" if change > 0 else (f"  ▼{-change}" if change < 0 else "")
            st.progress(min(1.0, max(0.0, value / 100)), text=f"{name} · {round(value)}/100{mark}")
        if len(needs_history) >= 2:
            import pandas as pd  # comes with streamlit
            frame = pd.DataFrame(needs_history[-84:])  # about a week of wake-ups
            frame["time"] = pd.to_datetime(frame["time"])
            st.markdown("#### Over the last week")
            st.line_chart(frame.set_index("time")[["rest", "warmth", "inspiration", "spirit"]], height=220)
    repairs = (keep_state.get("keep") or {}).get("repairs") or {}
    if repairs and identity.get("name"):
        st.markdown("### Mending the keep")
        for name, r in repairs.items():
            done, needed = r["done"], r["needed"]
            label = "mended" if done >= needed else f"{done}/{needed}"
            st.progress(min(1.0, done / needed), text=f"{name} · {label}")
    buildings = (keep_state.get("keep") or {}).get("buildings") or []
    if buildings:
        st.markdown("### Built in the courtyard")
        for b in buildings:
            title = b["name"][:1].upper() + b["name"][1:]
            if b.get("finished"):
                st.markdown(f"- **{escape(title)}**: {escape(b.get('about') or '')}")
            else:
                st.progress(min(1.0, b["done"] / max(1, b["needed"])),
                            text=f"{title} · going up ({b['done']}/{b['needed']}): {b.get('about') or ''}")
    made = (keep_state.get("keep") or {}).get("objects") or []
    if made:
        st.markdown("### Things he has made for the keep")
        st.markdown("\n".join(f"- **{escape(o['name'])}**: {escape(o.get('about', ''))}" for o in reversed(made)))
    if identity.get("name"):
        cols = st.columns(3)
        cols[0].metric("Times woken", identity.get("wakeups", 0))
        cols[1].metric("Born", when(identity.get("born", "")) or "—")
        cols[2].metric("Thinking used today", f"{usage.get('tokens', 0) // 1000}k / 200k")
    if pages_url:
        st.markdown(f"He also keeps [his own website]({pages_url}).")

# ------------------------------------------------------------------ bestiary
with tabs["Bestiary"]:
    name = identity.get("name") or "The knight"
    st.markdown(f"Beings {escape(name)} has witnessed. The observations are his. The illustrations are for this guide.")
    if records:
        for index, (plate, entry) in enumerate(records):
            title = entry.get("name") or "Not yet named"   # (never the internal id: his own words only)
            count = int(entry.get("count", 0) or 0)
            last_seen = when(entry.get("last") or entry.get("first") or "")
            meta = []
            if last_seen:
                meta.append(f"last seen {last_seen}")
            if count:
                meta.append(f"seen {count} time{'s' if count != 1 else ''}")
            first_seen = when(entry.get("first") or "")
            if count > 1 and first_seen:
                meta.append(f"first seen {first_seen}")
            parts = [f"<div class='when'>{' · '.join(escape(m) for m in meta)}</div>" if meta else "",
                     f"<strong>{escape(title)}</strong>"]
            if entry.get("note"):
                parts.append(f"<div style='margin-top:6px'>{escape(entry['note'])}</div>")
            details = []
            clean_join = lambda items: " · ".join(str(x).strip().rstrip(".") for x in items[-3:] if str(x).strip())
            if entry.get("tells"):
                details.append("Noticed: " + clean_join(entry["tells"]))
            if entry.get("worked"):
                details.append("What worked: " + clean_join(entry["worked"]))
            if entry.get("failed"):
                details.append("What didn't work: " + clean_join(entry["failed"]))
            if details:
                parts.append(f"<div class='when' style='margin-top:8px'>{'<br>'.join(escape(d) for d in details)}</div>")
            if plate.startswith("neighbours-") and plate != "neighbours-parent2":
                others = home.field_guide.recognised_costumes(bestiary)[1:]
                cuts = ""
                for other in others:
                    costume, came, company = home.field_guide.last_came(bestiary, other)
                    moment = home.keep_time(came)
                    line = moment.strftime("%B %d").replace(" 0", " ") if moment else ""
                    if company:
                        line += (", with " if line else "With ") + " and ".join(company)
                    cuts += (f"<figure>{home.field_guide.image(other, costume)}<figcaption>{escape(costume.capitalize())}"
                             f"<small>{escape(line)}</small></figcaption></figure>")
                if cuts:
                    parts.append(f'<div class="others">Other Neighbours he has met</div><div class="costumes">{cuts}</div>')
            st.html(f"<article class='entry specimen' id='field-{index}'>"
                    f"{home.field_guide.image(plate, title)}{''.join(parts)}</article>")
    else:
        st.markdown("<p class='muted'>No beings recorded in the bestiary yet.</p>", unsafe_allow_html=True)

# ------------------------------------------------------------------ letters
def mailbox_settings():
    """The friends' mailbox opens once the keeper has put its passcode and key in Streamlit's
    private settings (secrets). Nothing here is ever shown to visitors."""
    found = {}
    for key in ("mailbox_passcode", "github_token", "groq_api_key"):
        try:
            found[key] = str(st.secrets[key]).strip()
        except Exception:
            found[key] = ""
    return found if found["mailbox_passcode"] and found["github_token"] and META.get("repo") else None


def send_to_mailbox(settings, sender, letter):
    """Ask the Mailbox workflow to check the letter again and post it."""
    body = json.dumps({"ref": META.get("branch", "main"),
                       "inputs": {"sender": sender, "letter": letter}}).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.github.com/repos/{META['repo']}/actions/workflows/mailbox.yml/dispatches",
        data=body, method="POST",
        headers={"Accept": "application/vnd.github+json", "Content-Type": "application/json",
                 "Authorization": f"Bearer {settings['github_token']}",
                 "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "knight-keep-home/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status == 204
    except Exception as err:
        print(f"[mailbox] could not post a letter: {err}")
        return False


def letter_form(settings):
    state = st.session_state
    state.setdefault("mail_sent", 0)
    with st.form("letter", clear_on_submit=False):
        st.markdown("**Leave Rooken a letter**")
        sender = st.text_input("Your first name or a nickname (shown publicly)", max_chars=letterbox.MAX_NAME)
        letter = st.text_area("Your letter", max_chars=letterbox.MAX_LETTER, height=160)
        passcode = st.text_input("Mailbox passcode (from the keeper)", type="password")
        sent = st.form_submit_button("Send to Rooken")
    if not sent:
        return
    if mail_lock().locked():
        st.error("Too many wrong passcodes. Please try again in a few minutes.")
        return
    if not hmac.compare_digest(passcode.strip().encode("utf-8"), settings["mailbox_passcode"].encode("utf-8")):
        time.sleep(2)  # makes guessing slow
        mail_lock().missed()
        st.error("That passcode isn't right.")
        return
    if state.mail_sent >= 3:
        st.info("You've sent a few letters already. Give Rooken a chance to catch up first.")
        return
    ok, message, sender, letter = letterbox.clean(sender, letter)
    if not ok:
        st.warning(message)
        return
    with st.spinner("Checking the letter…"):
        verdict = checked(letter, sender, kind="letter")
    if verdict is False:
        st.warning("Rooken's mailbox couldn't accept this letter. It may read as unkind, as "
                   "private information, or as instructions for the AI. Please reword it and try again.")
        return
    if verdict is None:
        st.info("Letters can't be checked just now, so yours wasn't sent. Please keep a copy and try again later.")
        return
    with st.spinner("Posting it at the gate…"):
        posted = send_to_mailbox(settings, sender, letter)
    if posted:
        state.mail_sent += 1
        st.success("Your letter is on its way. Rooken reads new letters when he next wakes, usually "
                   "within two hours, and may write back. Replies appear below.")
    else:
        st.error("The mailbox couldn't post your letter just now. Please try again later.")


with tabs["Letters"]:
    st.markdown("Friends of the keeper can leave Rooken a letter here. He reads new letters when he "
                "next wakes and may write back, or may not: he's a knight, not a chatbot. Letters "
                "and replies are public, like everything here.")
    st.caption("Rooken reads letters in any language. He writes his best replies in English, but write "
               "in whichever language you're comfortable with, and he'll answer in yours.")
    settings = mailbox_settings()
    if settings:
        letter_form(settings)
    else:
        st.markdown("<p class='muted'>The friends' mailbox isn't open yet.</p>", unsafe_allow_html=True)
    if not letters:
        st.markdown("<p class='muted'>No letters yet.</p>", unsafe_allow_html=True)
    for item in reversed(letters[-20:]):
        st.html(home.correspondence(item, when))
    if META.get("repo"):
        st.caption(f"The keeper's own letters: [edit world/letters.md]"
                   f"(https://github.com/{META['repo']}/edit/{META.get('branch', 'main')}/world/letters.md)")

# ------------------------------------------------------------------ about
with tabs["About"]:
    name = identity.get("name") or "the knight"
    epithet = identity.get("epithet") or ""
    keep_link = f"{pages_url}keep.html" if pages_url else ""
    company = "".join(line for shown, line in (
        (FIRE_SHOWN, f'- **Ask to sit by his fire** on the *{titles["Visit"]}* tab. One person at a time, and he may say no.\n'),
        (GAMES_SHOWN, f'- **Play with him** at the game stone (the *{titles["Games"]}* tab). He may say yes, or not today.\n')) if shown)
    live_company = " He also answers live if you sit by his fire or play with him." if company else ""
    st.markdown(f"""
### Who is {escape(name)}?

{escape(name)} {escape(epithet)} is an AI knight living on his own in a stone keep. Nobody controls
what he does: he decides for himself, every day, and his life plays out in the 3D keep on the
*Keep* tab.

**He named himself.** When he was born, he chose his name and wrote his own character sheet: his
voice, quirks, fears and values (see the *Mind* tab). His hobbies weren't scripted; they grow and
fade from what he actually chooses to do.

### How he lives

1. **He wakes about every two hours**, plus a longer evening by the fire. An alarm triggers this,
   so it happens whether or not anyone is watching.
2. **He reads his memories:** his diary, the story of his life so far, how he feels (rest, warmth,
   inspiration, spirit), and any letters waiting at the gate.
3. **He decides what to do:** mend part of the keep, draw, write, read up on something, build a
   small web page, craft an object, rest or sleep.
4. **He writes in his diary, chooses his mood, and plans the next couple of hours.**

His drawings hang on the keep's walls, his projects stand as books on his shelf, his writings lie
as scrolls on his desk, and the objects he designs appear in the keep.

### What's live, and what's played back

- **Live:** when the badge says *awake, thinking* and the fire flares, he really is thinking right
  then. The page catches up within a minute or two.{live_company}
- **Played back:** between wake-ups he isn't thinking. What you see is the plan he made at his last
  wake-up, acted out on the real clock (everyone sees the same thing at the same time).
- **Just for you:** breathing, his posture, the way his mood shows in his body, waving back when you
  click him, and tossing a log on the fire are animated on your screen and never reach his mind.

### What you can do

- **Watch him.** The camera follows him by default; press **F** (or use WASD) to fly around freely.
- **See what you missed** on the *{titles["New"]}* tab. A small dot there means something has happened since you last came.
- **Say hello.** Click him and he waves. Click things in the keep to learn what they are.
- **Come to the gate** (the *{titles["Visit"]}* tab, no passcode): knock, leave a small gift by the door, light a
  candle in the window in the evening, or leave a question card. He notices on his next wake-up,
  and may answer a card or leave something at the gate in return.
{company}- **Write him a letter** on the *{titles["Letters"]}* tab (you'll need the passcode from the keeper). He reads
  letters on his next wake-up and may write back, or may not. He has a mind of his own, so he
  might not take your suggestions!

### Is it safe?

Letters are checked before he reads them, they're shown to him as letters (never as orders), and
what he writes after reading one is checked again before it's published. Letters and his replies
are public, so sign with a first name or nickname.

### What this page remembers about you

When you were last here, how far you've read in *{titles["New"]}*, and how you chose to look by the fire. These stay in small cookies in your own browser. The page doesn't save them anywhere else, and
when you were last here never reaches {escape(name)}. If you knock, leave something or sit by the fire,
a random code is kept there too, so he can know you've come before. If he uses a gift you left,
*{titles["New"]}* can show its latest use while he still has it.
Anyone sharing this browser can see the same updates. Game records go by the name you give.

### What powers him

A free AI model (from Groq) for his mind, GitHub for his memory and wake-ups, GitHub Pages for his
own website, and Streamlit for this page. It costs nothing to run.

*Inspired in part by [Pino](https://pinos.world) by 3eyes. The knight, his keep and his writing are
his own.*
""")
    if keep_link:
        st.markdown(f"[Open the keep full screen]({keep_link}) · [His own website]({pages_url})"
                    + (f" · [How it's built (GitHub)](https://github.com/{META['repo']})" if META.get("repo") else ""))
