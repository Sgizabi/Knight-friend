"""Runs the home page for real, on a throwaway copy, and sends a letter and a written answer
through it, with Groq and GitHub faked (nothing is spent or posted). It catches the page and
the knight's code drifting apart, including the page holding on to brain code from before an
update. Needs streamlit installed.  Run: py brain/apptest.py   (also runs on GitHub on push)"""

import io
import json
import os
import shutil
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
T = Path(tempfile.mkdtemp(prefix="keep-apptest-"))
for part in ("world", "docs", "brain"):
    shutil.copytree(REPO / part, T / part, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy(REPO / "streamlit_app.py", T / "streamlit_app.py")
os.environ["KNIGHT_ROOT"] = str(T)
os.environ["KEEP_ASSET_BASE"] = "https://keep.test/"
# a question of its own with no options, so the written-answer form shows
(T / "world" / "asks.json").write_text(json.dumps({"current": {
    "id": "a202601010900", "time": "2026-01-01T09:00:00+00:00", "text": "What should I build first?",
    "options": [], "tally": {}, "said": []}, "past": []}), encoding="utf-8")
# a hostile being at the keep right now, so the "help drive it off" form shows
import datetime as _dt  # noqa: E402
_now = _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0)
HOSTILE = {"id": "ashwolves-209901010000", "kind": "ashwolves", "start": (_now - _dt.timedelta(minutes=5)).isoformat(),
           "end": (_now + _dt.timedelta(minutes=40)).isoformat(), "nature": "hostile", "help": 0, "help_full": 5, "help_open": True}
_state = json.loads((T / "docs" / "data" / "state.json").read_text(encoding="utf-8"))
_state["creatures"] = {"current": [HOSTILE], "seeing": 0, "traces": []}
_state.update(gifts=[], display={"bookshelf": "book:sea"}, gift_count=1)
(T / "docs" / "data" / "state.json").write_text(json.dumps(_state), encoding="utf-8")

calls = []
sent = []
groq_down = []        # (anything in it: the checker can't be reached)


class _Reply(io.BytesIO):
    status = 204
    headers = {}

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(request, timeout=0):
    url = getattr(request, "full_url", request)
    calls.append(url)
    if getattr(request, "data", None):
        sent.append(request.data.decode("utf-8", "replace"))
    if "groq.com" in url and "asks to sit by your fire" in (sent[-1] if sent else ""):   # his one call by the fire
        import re as _r
        ids = [i for i in _r.findall(r'\\n\[([a-z]+)\] ', sent[-1]) if len(i) > 1]
        ask = {"pick": "a", "say": "", **{str(i): f"Glad you said {i}." for i in range(1, 5)}, "smile": "A smile, then."}
        said = {"sit": True, "open": "Come in, sit.", "things": {p: f"About {p}, then." for p in ids}, "ask": ask,
                "quiet": "", "bye": "Mind the step."}
        return _Reply(json.dumps({"choices": [{"message": {"content": json.dumps(said)}, "finish_reason": "stop"}],
                                  "usage": {"total_tokens": 10}}).encode())
    if "groq.com" in url and groq_down:
        raise OSError("offline")
    if "groq.com" in url:
        return _Reply(json.dumps({"choices": [{"message": {"content": json.dumps({"verdict": "allow", "reason": "fine"})}, "finish_reason": "stop"}],
                                  "usage": {"total_tokens": 10}}).encode())
    if "api.github.com" in url and getattr(request, "method", "GET") == "GET":
        return _Reply(json.dumps({"workflow_runs": []}).encode())
    return _Reply(b"")


urllib.request.urlopen = fake_urlopen
import streamlit.components.v2 as _v2  # noqa: E402
from streamlit.testing.v1 import AppTest  # noqa: E402

# the test runner can't mount the Games tab's two-way board bridge ("not registered"), so it
# gets a stand-in that mounts nothing and reports no move; the rest of the tab still runs
# (and what the visitor's browser has kept: at first nothing, a browser that has never been here)
from types import SimpleNamespace  # noqa: E402
browser = {"kept": "|||"}
_v2.component = lambda name, **kw: (lambda **kw2: SimpleNamespace(**browser) if name == "notes_bridge" else None)


def shown(at):
    """What st.html put on the page (plain words) and what st.markdown did."""
    return [h.proto.body for h in at.get("html")] + [m.value for m in at.markdown]


# 1. a page that has been up a while: brain code loaded, then an update lands underneath
sys.path.insert(0, str(T / "brain"))
import llm  # noqa: E402
brain_before_update = llm.Brain
time.sleep(1.1)
for name in ("llm.py", "letterbox.py", "visitors.py"):
    path = T / "brain" / name
    path.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")   # same code, newer file

at = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
at.secrets["mailbox_passcode"] = "test passcode"
at.secrets["github_token"] = "test-token"
at.secrets["groq_api_key"] = "test-key"
at.run()
assert not at.exception, at.exception
assert sys.modules["llm"].Brain is not brain_before_update, "the page kept brain code from before the update"
assert next(m.value for m in at.metric if m.label == "Gifts he has kept") == "1"
# the keep inside the page loads its 3D library from the website, in full (a relative address means nothing in there)
_keep = next(s for s in (str(e.proto) for e in at.get("iframe")) if "three.module.js" in s)
assert _keep.count("https://keep.test/vendor/three") == 3 and "./vendor/three" not in _keep

# 2. a letter, all the way to the mailbox
fields = {w.label: w for w in at.text_input}
fields["Your first name or a nickname (shown publicly)"].input("Tester")
at.text_area[0].input("Hello Rooken, how is the wall coming along?")
fields["Mailbox passcode (from the keeper)"].input("test passcode")
next(b for b in at.button if b.label == "Send to Rooken").click()
at.run()
assert not at.exception, at.exception
assert any("on its way" in m.value for m in at.success), [m.value for m in at.error] + [m.value for m in at.warning]
assert any(c.endswith("/mailbox.yml/dispatches") for c in calls), calls

# 3. a written answer to its question, all the way to the gate
fields = {w.label: w for w in at.text_input}
fields["Your answer"].input("The woodshed, so the fire stays happy.")
next(b for b in at.button if b.label == "Leave your answer").click()
at.run()
assert not at.exception, at.exception
assert any(c.endswith("/visit.yml/dispatches") for c in calls), calls
assert sum("groq.com" in c for c in calls) >= 2, "the letter and the answer should both have been checked"

# 3b. hostile answers already up are words on the page, never links or pictures; and nothing goes up unchecked
_asks = json.loads((T / "world" / "asks.json").read_text(encoding="utf-8"))
_evil = ["![x](//evil.example/a.png)", "[a song](//evil.example/b)", "<img src=x onerror=alert(1)>"]
_open = json.loads(json.dumps(_asks))
_open["current"]["said"] = [{"text": t, "time": _now.isoformat()} for t in _evil]
(T / "world" / "asks.json").write_text(json.dumps(_open), encoding="utf-8")
import streamlit as _st  # noqa: E402
_st.cache_data.clear()
ev = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
for _k, _v in (("mailbox_passcode", "test passcode"), ("github_token", "test-token"), ("groq_api_key", "test-key")):
    ev.secrets[_k] = _v
ev.run()
assert not ev.exception, ev.exception
_said = next(h.proto.body for h in ev.get("html") if "Visitors said" in h.proto.body)
assert all(t in _said for t in _evil[:2]) and "&lt;img" in _said and "<img" not in _said, _said
assert not any("evil.example" in m.value for m in list(ev.markdown) + list(ev.caption))
groq_down.append(1)
time_sleep, time.sleep = time.sleep, lambda s: time_sleep(min(s, .02))        # (its retries needn't really wait)
_before = len(sent)
{w.label: w for w in ev.text_input}["Your answer"].input("The roof, before the rain.")
next(b for b in ev.button if b.label == "Leave your answer").click()
ev.run()
assert any("can't be checked just now" in i.value for i in ev.info), [i.value for i in ev.info]
{w.label: w for w in ev.text_input}["Your first name or a nickname (shown publicly)"].input("Tester")
{w.label: w for w in ev.text_input}["Mailbox passcode (from the keeper)"].input("test passcode")
ev.text_area[0].input("Hello Rooken, a second letter for you.")
next(b for b in ev.button if b.label == "Send to Rooken").click()
ev.run()
assert any("yours wasn't sent" in i.value for i in ev.info), [i.value for i in ev.info]
ev.text_input(key=f"helpname-{HOSTILE['id']}").input("Bramble")
next(b for b in ev.button if b.label == "📣 Help drive it off").click()
ev.run()
_new = [b for b in sent[_before:] if '"inputs"' in b]
assert len(_new) == 1 and '"kind": "help"' in _new[0] and "Bramble" not in _new[0], _new   # (the help counts, without the name)
groq_down.clear()
# wrong passcodes are counted for everyone: a fresh visit is no fresh set of guesses
_tried = 0
for _ in range(3):
    g = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
    g.secrets["mailbox_passcode"], g.secrets["github_token"] = "test passcode", "test-token"
    g.run()
    for _ in range(4):
        {w.label: w for w in g.text_input}["Mailbox passcode (from the keeper)"].input("wrong")
        next(b for b in g.button if b.label == "Send to Rooken").click()
        g.run()
        assert not g.exception, g.exception
        _tried += any("isn't right" in e.value for e in g.error)
assert _tried == sys.modules["letterbox"].PasscodeLock.MOST, _tried
time.sleep = time_sleep
(T / "world" / "asks.json").write_text(json.dumps(_asks), encoding="utf-8")
_st.cache_data.clear()

# 4. helping drive off a hostile being, with a name to be remembered by
at.text_input(key=f"helpname-{HOSTILE['id']}").input("Kitty")   # by key: the Games tab has a field with the same label
next(b for b in at.button if b.label == "📣 Help drive it off").click()
at.run()
assert not at.exception, at.exception
helps = [b for b in sent if '"kind": "help"' in b]
assert helps and HOSTILE["id"] in helps[-1] and ':Kitty"' in helps[-1], helps
at.run()
assert any("helped with this one" in c.value for c in at.caption), "a second help from the same visit should not be offered"
import re as _re  # noqa: E402
_who = _re.search(r'"who": "([0-9a-f]{12})"', helps[-1])
assert _who and f":{_who.group(1)}:Kitty" in helps[-1], helps[-1]          # the fingerprint, never the cookie's secret
assert "secret_kept" in at.session_state and len(at.session_state["visitor_secret"]) == 32
assert at.session_state["visitor_secret"] not in " ".join(sent)

# 4b. coming back: the browser hands over what it kept (Streamlit's hosting hides cookies from the app), so he
# knows them again. Someone quicker than their browser is a stranger only until it answers, and nothing kept
# is ever replaced; damaged notes make a stranger, never an error.
assert "st.context.cookies or" not in (T / "streamlit_app.py").read_text(encoding="utf-8")


def _comes(kept):
    browser["kept"] = kept
    who = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
    for k in ("github_token", "groq_api_key"):
        who.secrets[k] = "test-token"
    who.query_params["fire"] = "1"
    who.run()
    assert not who.exception, who.exception
    return who


def _knocks(who):
    who.session_state["visits_made"] = {}   # (past the few knocks allowed in one visit)
    before = len(sent)
    next(b for b in who.button if b.label == "🚪 Knock on the gate").click()
    who.run()
    assert not who.exception and len(sent) > before, who.exception
    return _re.search(r'"who": "([0-9a-f]{12})"', [b for b in sent if '"kind": "knock"' in b][-1]).group(1)


_wren, _was = "Wren" * 8, "0-1790000000"
_first, _again = _comes(f"{_was}||{_wren}|4.0.5"), _comes(f"{_was}||{_wren}|4.0.5")
assert _knocks(_first) == _knocks(_again) and _first.session_state["visitor_secret"] == _wren
assert _again.selectbox(key="fire_hair").value == "shaved" and _again.selectbox(key="fire_cloak").value == "plum"
assert any("Since you were here <i>" in h.proto.body for h in _again.tabs[1].get("html"))
_known = _knocks(_first)
# Same cached pile, two browsers. Give the two pebbles distinct, unmistakable uses.
_other = "Finch" * 6 + "xx"
_second = _knocks(_comes(f"{_was}||{_other}|"))
assert _known != _second
_gift_at = (_now - _dt.timedelta(days=2)).isoformat()
_used_at = (_now - _dt.timedelta(minutes=5)).isoformat()
_pile = [{"item": "pebble", "number": i, "who": tag, "time": _gift_at, "impression": "PRIVATE",
          "last_use": {"time": _used_at, "object": title}}
         for i, (tag, title) in enumerate([(_known, "Small <Ladle>"), (_second, "Wren's Cup")], 1)]
(T / "world" / "gifts.json").write_text(json.dumps(_pile), encoding="utf-8")
_st.cache_data.clear()
_seen = f"0-{int(_now.timestamp()) - 86400}"


def gift_page(code):
    return " ".join(h.proto.body for h in _comes(f"{_seen}||{code}|").tabs[1].get("html"))


_one, _two = gift_page(_wren), gift_page(_other)
assert "Small &lt;Ladle&gt;" in _one and "Wren&#x27;s Cup" in _two
assert all(x not in _one + _two for x in (_known, _second, _wren, _other, "PRIVATE"))
assert "Wren&#x27;s Cup" not in _one and "Small &lt;Ladle&gt;" not in _two
for _stranger in ("", _known, "Wren", "X" * 32):
    assert "your smooth pebble" not in gift_page(_stranger)
_quick = _comes(None)
assert _knocks(_quick) != _known and not _quick.session_state["secret_kept"]
browser["kept"] = f"{_was}||{_wren}|4.0.5"
_quick.run()
assert _knocks(_quick) == _known and _quick.selectbox(key="fire_hair").value == "shaved"
for _bad in ("|||", "||abc123|9.9.9", "junk", "||" + "<" * 32 + "|x", "|" * 9):
    assert _knocks(_comes(_bad)) != _known, _bad
assert _wren not in " ".join(sent)
browser["kept"] = "|||"

# 5. help opens when the signs begin; past the weekly send-away, and for a nuisance, help only
# improves his odds (and the page says so); the roll of helpers shows screened names only
COMING = {**HOSTILE, "id": "basilisk-209901010010", "kind": "basilisk", "start": (_now + _dt.timedelta(minutes=10)).isoformat(),
          "help_sends": False, "sign": "a patch of grass gone grey and stiff"}
NUISANCE = {**HOSTILE, "id": "moths-209901010000", "kind": "moths", "nature": "nuisance", "help_sends": False}
LATER = {**HOSTILE, "id": "wyrm-209901010100", "kind": "wyrm", "start": (_now + _dt.timedelta(minutes=40)).isoformat()}
_state["creatures"] = {"current": [COMING, NUISANCE, LATER], "seeing": 0, "traces": [], "helpers": {
    "deeds": [{"time": (_now - _dt.timedelta(days=1)).isoformat(), "being": "the Ashwolves", "deed": "drove off",
               "names": ["Kitty", "cc"], "unnamed": 1}], "counts": {"Kitty": 2, "cc": 1}}}
(T / "docs" / "data" / "state.json").write_text(json.dumps(_state), encoding="utf-8")
_st.cache_data.clear()                     # (the page keeps what it read for two minutes)
at = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
at.secrets["github_token"] = "test-token"
at.secrets["groq_api_key"] = "test-key"
at.run()
assert not at.exception, at.exception
page = " ".join(m.value for m in at.markdown)
assert "Something dangerous is coming to the keep" in page and "grass gone grey" in page, page[-2000:]
assert "already sent one away this week" in page and "can't send a nuisance away" in page
assert "Something troublesome is at the keep" in page and "wyrm" not in page.lower()
assert "Kitty (2), cc and one other helped drive off the Ashwolves" in page
assert len([b for b in at.button if b.label == "📣 Help drive it off"]) == 2
assert "Gallery" not in [x.label for x in at.tabs] and "Workshop" in [x.label for x in at.tabs]   # nothing drawn: no Gallery tab
assert "portrait" not in " ".join(m.value for m in at.markdown).lower()

# 6. the Gallery tab appears with his first drawing, and shows it
(T / "docs" / "gallery").mkdir(parents=True, exist_ok=True)
(T / "docs" / "gallery" / "x.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 480 360'><rect width='9' height='9'/></svg>", encoding="utf-8")
(T / "world" / "gallery.json").write_text(json.dumps([{"file": "gallery/x.svg", "title": "Stair stones", "time": "2026-01-01T09:00:00+00:00", "subject": "stones"}]), encoding="utf-8")
# (and an archive with two crafts on each of thirty days, for turning its pages)
_born = _now - _dt.timedelta(days=40)
_who = json.loads((T / "world" / "identity.json").read_text(encoding="utf-8"))
(T / "world" / "identity.json").write_text(json.dumps({**_who, "born": _born.isoformat()}), encoding="utf-8")
(T / "docs" / "data" / "archive.json").write_text(json.dumps({"born": _born.isoformat(), "maps": [], "objects": [
    [(_born.replace(hour=15, minute=m) + _dt.timedelta(days=d)).isoformat(), "Oak peg", ""] for d in range(1, 31) for m in (0, 30)]}),
    encoding="utf-8")
_st.cache_data.clear()
at = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
at.secrets["github_token"] = "test-token"
at.run()
assert not at.exception, at.exception
_labels = [x.label for x in at.tabs]
assert _labels.index("Gallery") == _labels.index("Workshop") + 1
assert _labels.index("Archive") == _labels.index("Bestiary") + 1
assert {"Visit Rooken", "Write to Rooken"} <= set(_labels) and "Visit" not in _labels, _labels
assert any("The first waking" in item and 'class="journal"' in item for item in shown(at))
def leaf():
    return next(item for item in shown(at) if 'class="journal"' in item)


def turned():   # what the reader sees after turning: the page shown, and which arrows are closed
    keys = ("archive_back", "archive_forward", "archive_latest", "archive_end_back", "archive_end_forward")
    assert not at.exception, at.exception
    number, total = map(int, _re.search(r"Page (\d+) of (\d+)", leaf()).groups())
    return number, total, "".join("x" if at.button(key=k).disabled else "o" for k in keys)


_total = turned()[1]   # (his own records are in there too, so the number of pages grows)
assert _total > 2 and turned()[::2] == (1, "xooxo"), turned()
at.button(key="archive_end_forward").click().run()
assert turned() == (2, _total, "ooooo"), turned()
at.button(key="archive_latest").click().run()
assert turned() == (_total, _total, "oxxox") and "The first waking" not in leaf(), turned()
at.button(key="archive_end_back").click().run()
assert turned() == (_total - 1, _total, "ooooo"), turned()
at.selectbox(key="archive_leaf_All").set_value(0).run()
assert turned()[::2] == (1, "xooxo"), turned()
assert any("Stair stones" in m.value for m in at.tabs[_labels.index("Gallery")].markdown)

# 7. sitting by the fire (?fire): he lets them in, they ask one thing and say goodbye; it goes to him as a visit
(T / "world" / "recent.json").write_text(json.dumps([{
    "time": _now.isoformat(), "text": "A pause.", "label": "rest by default", "activity": "rest",
    "fallback": True, "mood": "content"}]), encoding="utf-8")
(T / "world" / "encounters.jsonl").write_text(json.dumps({
    "time": _now.isoformat(), "kind": "ashwolves", "steps": [], "driven_off_by_visitors": True}), encoding="utf-8")
(T / "world" / "bestiary.json").write_text(json.dumps({
    "kinds": {"ashwolves": {"name": "Absent Pack"}}}), encoding="utf-8")
_state["creatures"] = {"current": [], "seeing": 0, "traces": []}
_state["status"] = {"awake": True, "since": _now.isoformat(), "place": "fire", "action": "read", "note": "reading by the fire"}
(T / "docs" / "data" / "state.json").write_text(json.dumps(_state), encoding="utf-8")
_st.cache_data.clear()
at = AppTest.from_file(str(T / "streamlit_app.py"), default_timeout=90)
at.secrets["github_token"] = "test-token"
at.secrets["groq_api_key"] = "test-key"
at.query_params["fire"] = "1"
at.run()
assert not at.exception, at.exception
_fs = sys.modules["fireside"]
_fs.WALK_IN, _fs.THINK, _fs.LEAVE = .3, .1, .3
_fs.Hearth._read_time = staticmethod(lambda text: 0)
_looks = []
_look_of = _fs.look_of
_fs.look_of = lambda who, sid, choice=None: _looks.append(choice) or _look_of(who, sid, choice)
assert at.selectbox(key="fire_hair").value == _fs.CHANCE                 # (nothing chosen before: all left to chance)
at.selectbox(key="fire_hair").select("shaved")
at.selectbox(key="fire_cloak").select("plum")
at.run()
assert not at.exception, at.exception
assert at.session_state["fire_look"] == (4, 0, 5)
at.text_input(key="fire_name").input("Wren")
next(b for b in at.button if b.key == "fire_ask").click()
at.run()
assert not at.exception, at.exception


def _until(test, what):
    for _ in range(40):
        time.sleep(.15)
        at.run()
        assert not at.exception, at.exception
        if test():
            return
    raise AssertionError(f"never {what}: " + " | ".join(m.value for m in list(at.info) + list(at.success)))


_until(lambda: any(b.key and b.key.startswith("fire_") and b.key not in ("fire_ask", "fire_quiet", "fire_bye") and not b.disabled
                   for b in at.button), "let in")
_pick = next(b for b in at.button if b.key and b.key.startswith("fire_") and b.key not in ("fire_ask", "fire_quiet", "fire_bye"))
_prompt = next(body for body in sent if "asks to sit by your fire" in body)
assert "half-ruined" not in _prompt
assert "Absent Pack" not in _prompt
assert "rest by default" in _prompt
_pick.click()
at.run()
_until(lambda: any(f"About {_pick.key[5:]}, then." in t for t in shown(at)), "answered")
assert all("&lt;" not in t for t in shown(at) if "About" in t)
_until(lambda: any(b.key == "fire_r1" and not b.disabled for b in at.button), "asked the visitor something")   # he asks them back
assert any(b.key == "fire_smile" for b in at.button) and not any(b.key == _pick.key for b in at.button)
next(b for b in at.button if b.key == "fire_r1").click()
at.run()
_until(lambda: any("Glad you said 1." in t for t in shown(at)), "reacted to the answer")
next(b for b in at.button if b.key == "fire_bye").click()
at.run()
_until(lambda: any('"kind": "sit"' in b for b in sent), "sent the sitting")
_sit = [b for b in sent if '"kind": "sit"' in b][-1]
_item = _re.search(r'"item": "([^"]+)"', _sit).group(1)
_parsed = _fs.parse_item(_item)
assert _parsed and _parsed["asked"] == [_pick.key[5:]] and _parsed["name"] == "Wren" and len(_parsed["answers"]) == 1 and _parsed["answers"][0]["r"] > 0, _item
assert _re.search(r'"who": "[0-9a-f]{12}"', _sit), _sit
assert at.session_state["visitor_secret"] not in " ".join(sent)
assert _looks == [(4, 0, 5)], _looks                                      # how they chose to look reached the seat at the gate,
assert all(w not in _sit for w in ("shaved", "plum", "4.0.5", "look"))    # and never the record sent to GitHub
_fs.look_of = _look_of

# Missing replies are never described as choices. An old seat may still be cached during an update.
from unittest.mock import patch  # noqa: E402

for _reason, _fire_text, _game_text in [
    ("choice", "He declined company", "He chose not to play"),
    ("quiet", "No answer from the hall", "No answer came from the wall"),
    (None, "Not this time.", "No answer came from the wall"),
]:
    _seat = {"status": "declined", "lines": [], **({"reason": _reason} if _reason else {})}
    _stone = {"status": "declined", "reason": _reason or "quiet"}
    with patch.object(_fs.Hearth, "view", return_value={"me": "sitter", "sit": _seat}), \
            patch.object(_fs.games.Table, "view", return_value={"me": "player", "table": _stone}):
        at.run()
        assert not at.exception, at.exception
        assert any(_fire_text in m.value for m in at.info), at.info
        assert any(_game_text in m.value for m in at.info), at.info

# 8. Public writing uses the keeper's day (05:00 UTC boundary), even for
# equivalent stamps with offsets. No Markdown interpretation of a letter.
import home  # noqa: E402

_rows = [{"time": stamp, "text": text, "label": "rest by default", "mood": "quiet"}
         for stamp, text in [("2026-01-02T04:59:00Z", "earlier"),
                             ("2026-01-02T05:00:00Z", "midnight"),
                             ("2026-01-02T07:01:00+02:00", "latest <img>\nsecond line")]]
_book = home.daybook(_rows, lambda stamp: "a while ago")
assert _book.count("<section") == 2 and "23:59" in _book and "00:00" in _book
assert _book.index("latest &lt;img&gt;\nsecond line") < _book.index("midnight") < _book.index("earlier")
assert _book.count("rest by default") == 3
assert home.daybook(_rows * 10, str).count("<article") == 25
assert "Undated" in home.daybook([{"text": "untimed", "time": "unknown"}], str)
_letter = {"kind": "visitor", "from": "<Wren>", "letter": "A\n\n[B](https://example.invalid)",
           "reply": "held text", "held": True}
_posted = home.correspondence(_letter, str)
assert "held text" not in _posted and "&lt;Wren&gt;" in _posted and "example.invalid" not in _posted
_posted = home.correspondence(dict(_letter, held=False, received=_rows[0]["time"], time=_rows[1]["time"]), str)
assert "recorded · January 2, 2026" in _posted and "example.invalid" in _posted and "<a " not in _posted
assert "Rooken replied" in home.correspondence({"reply": "hello"}, str)
assert "Rooken replied" not in home.correspondence({}, str)
assert "No reply was recorded" in home.correspondence({"letter": "Hello"}, str)
assert "&lt;title&gt;" in home.writing({"title": "<title>", "text": "body"}, str)
for _optional in ([], ["Gallery"], ["Games"], ["Games", "Gallery"]):
    _tabs = ["Diary", "Visit"] + _optional + ["Workshop"]
    _rules = home.signs(_tabs).splitlines()[1:]
    assert len(_rules) == len(_tabs)
    for _i, _tab in enumerate(_tabs, 1):
        assert _rules[_i - 1] == home.signs([_tab]).splitlines()[1].replace("nth-child(1)", f"nth-child({_i})")
# The notes under the keep: only what his records say, after the visitor's own last visit.
import chronicle  # noqa: E402
import whatsnew  # noqa: E402

_t = _dt.datetime(2026, 12, 25, 12, tzinfo=_dt.timezone.utc)
_s = int(_t.timestamp())
_ago = lambda **k: (_t - _dt.timedelta(**k)).isoformat()
# The latest use lives on the physical gift. No match on item, day, display name or score.
_drawing = dict(time=_ago(hours=3), title="Sea & sky", file="gallery/test.svg")
_habit = dict(invented=_ago(days=2), last=_ago(hours=1), name="Sorting", slug="sorting")
_pebble = dict(_pile[0], time=_ago(days=2), last_use=dict(time=_ago(hours=3), file=_drawing["file"]))
_book = dict(_pebble, number=2, item="book:sea", last_use=dict(time=_ago(hours=1), pastime="sorting"))


def updates(*pile, gallery=(_drawing,), habit=_habit):
    return whatsnew.gift_news(_t, _known, list(pile), list(gallery), [habit])


_notes = updates(_pebble, _book)
assert [tab for _, _, tab in _notes] == ["Mind", "Gallery"]
assert "your book about the sea" in _notes[0][1] and "Sorting" in _notes[0][1]
assert "your smooth pebble as a reference for “Sea &amp; sky”" in _notes[1][1]
for _old in (dict(_habit, invented=_t.isoformat()), dict(_habit, last=_ago(hours=2))):
    assert "Sorting" not in updates(_book, habit=_old)[0][1]
_split = whatsnew.page(_t - _dt.timedelta(hours=3), [], 0, [], {}, str, _notes)
assert _split.index("Sorting") < _split.index("<details>") < _split.index("Sea &amp; sky")
assert _split.count("smooth pebble") == 1 and 'data-newest="0"' in _split
assert not updates(_pebble, dict(_pebble, who=_second))
for _bad in (dict(_drawing, held=True), dict(_drawing, file="gallery/other.svg"), dict(_drawing, time=_t.isoformat())):
    assert not updates(_pebble, gallery=[_bad])
assert not updates(_pebble, gallery=[_drawing, _drawing])
for _change in (dict(who=""), dict(who=_second), dict(number=None), dict(number=True), dict(number=0),
                dict(time="bad"), dict(time=_ago(hours=2)), dict(item="log"), dict(item=[]), dict(held=True),
                dict(last_use={}), dict(last_use=None), dict(last_use=dict(_pebble["last_use"], object="Cup")),
                *(dict(last_use=dict(time=stamp, object="Cup")) for stamp in
                  ("bad", _ago(days=3), _ago(hours=-1)))):
    assert not updates(dict(_pebble, **_change)), _change
assert not updates(None) and not updates()
assert updates(dict(_book, last_use=dict(time=_t.isoformat(), object="Cup")))
assert whatsnew.last_visit(f"0-{_s - 60}", _t) is None                      # still the first visit
assert whatsnew.last_visit(f"0-{_s - 7200}", _t).timestamp() == _s - 7200   # back after a while
assert whatsnew.last_visit(f"{_s - 90000}-{_s - 60}", _t).timestamp() == _s - 90000   # a reload keeps the news
assert whatsnew.last_visit(f"{_s - 90000}-{_s + 9000}", _t).timestamp() == _s - 90000   # a fast clock
for _bad in ("", None, "x", "1-2", f"0-{_s + 9000}", "<b>-1", "-", "1--2", "9" * 40 + "-1", "²-³", f"{_s}"):
    assert whatsnew.last_visit(_bad, _t) is None, _bad
_say = home.titles(["Keep", "New", "Diary", "Bestiary", "Archive", "Workshop", "Writings", "Visit", "Letters", "About"], {"name": "<Ro> of"})
_tabs = list(_say)
assert _say["Visit"] == "Visit <Ro>" and _say["Diary"] == "Diary" and home.titles(["Visit"], {})["Visit"] == "Visit the knight"
assert "&lt;Ro&gt;" in home.destination("Visit", _say["Visit"]) and "invite" not in home.destination("Diary", "Diary")
_book = [("fog", {"name": "<Mist>", "first": _ago(hours=2), "last": _ago(hours=2), "count": 1}),
         ("glassbeak", {"name": "Heron", "first": _ago(days=9), "last": _ago(hours=3), "count": 2}),
         ("crawl", {"name": "Old one", "first": _ago(days=9), "last": _ago(days=8), "count": 1})]
_made = chronicle.timeline(_t, {"born": _ago(days=20)}, _book, [],
    [{"time": _ago(hours=1), "title": "A page", "text": "x"}, {"time": _ago(days=6), "title": "Old page", "text": "x"}], [],
    {"born": _ago(days=20), "maps": [], "objects": [[_ago(hours=5), "Bowl", ""], [_ago(hours=4), "Bowl", ""]]})
_pages = [{"time": _ago(days=3), "text": "old"}, {"time": _ago(hours=2), "text": "new"}]
_post = [{"kind": "visitor", "from": "PRIVATE", "time": _ago(hours=1), "reply": "hi"},
         {"kind": "visitor", "from": "PRIVATE", "time": _ago(minutes=10), "reply": ""},
         {"kind": "visitor", "from": "PRIVATE", "time": _ago(hours=1), "reply": "no", "held": True},
         {"kind": "visitor", "from": "PRIVATE", "time": _ago(days=5), "reply": "old"}]
_news, _newest = whatsnew.news(_t - _dt.timedelta(days=1), _t, _pages, _made, _book, _post, [{"time": _ago(hours=1)}], [])
assert [x for x, _ in _news] == ["He wrote 1 diary entry.", "New in his Bestiary: &lt;Mist&gt;.", "New in his writings: A page.",
                                 "He answered 1 letter.", "He answered 1 question card.", "Made for the keep: Bowl.",
                                 "Seen again: Heron."], _news
# the dot: for the newest thing that isn't an everyday one, until this browser has been shown it
assert _newest == _s - 3600
_daily = whatsnew.news(_t - _dt.timedelta(days=1), _t, _pages, [e for e in _made if e.label == "Craft"], _book[1:], [], [], [])
assert len(_daily[0]) == 3 and _daily[1] == 0, _daily
assert whatsnew.news(_t - _dt.timedelta(days=1), _t, [], [], [], [], [], [{"time": _ago(hours=2)}])[1] == _s - 7200
assert whatsnew.unread(_s, None) and whatsnew.unread(_s, str(_s - 1)) and whatsnew.unread(_s, "x") and whatsnew.unread(_s, "9" * 40)
assert not whatsnew.unread(_s, str(_s)) and not whatsnew.unread(0, None)
assert whatsnew.named(["Stone\u2011Fit <P>", "StoneFit <p>", "Bowl", "Cup"], 2) == "Stone\u2011Fit &lt;P&gt;, Bowl and 1 more"
assert "more than 2" in whatsnew.news(_t - _dt.timedelta(days=9), _t, _pages, [], [], [], [], [])[0][0][0]
assert whatsnew.news(_t, _t, _pages, _made, _book, _post, [], []) == ([], 0)
_page = whatsnew.page(_t - _dt.timedelta(days=1), _news, _newest, _tabs, _say, lambda x: "1 day ago")
assert "PRIVATE" not in _page and f'value="{_tabs.index("Letters")}"' in _page and "Write to &lt;Ro&gt;" in _page
assert "Next time" not in whatsnew.page(None, None, 0, _tabs, _say, str)
assert "Nothing new" in whatsnew.page(_t, [], 0, _tabs, _say, str) and "Next time you come by" in whatsnew.page(None, [], 0, _tabs, _say, str)
assert _labels[1] == "What's New" and _labels[-1] == "About the keep"
assert any("Next time you come by" in h.proto.body for h in at.tabs[1].get("html"))
assert not any("happening" in h.proto.body for h in at.tabs[0].get("html"))
# About: both residents, each while he is shown; what a visitor can do, only while it is open; nobody's words as code
import about  # noqa: E402
_about = "".join(h.proto.body for h in at.tabs[-1].get("html"))
assert "<h2>Meet Rooken</h2>" in _about and "Orren" not in _about and "Gemini" not in _about   # (nobody else is shown here)
_who, _him = {"name": "<Ro> of", "epithet": "the <b>"}, {"name": "<Or>", "epithet": " the  <i>Walker "}
_say2 = home.titles(list(home.SIGNS), _who)
_full = about.page(_who, _him, _say2 | {"Games": "Play"}, "https://x.test/", True, True, False, "https://x.test/", "a/b")
assert "Meet the residents" in _full and "calls himself the &lt;i&gt;Walker." in _full and "&lt;Or&gt; can’t receive visitors yet" in _full
assert "named himself &lt;Ro&gt; of the &lt;b&gt;." in _full and not any(x in _full for x in ("<Ro>", "<Or>", "<b>", "<i>"))
assert "drawings on the walls" not in _full and "drawings on the walls" in about.page(_who, {}, _say2, drawings=True)
assert "sit by his fire" in _full and "challenge him to a game in <em>Play</em>" in _full and "Google’s Gemini" in _full
_shut = about.page(_who, {}, _say2, "https://x.test/", fire=False, games=False)
assert not any(x in _shut.lower() for x in ("by his fire", "by the fire", "game", "gemini", "orren", "&lt;or", "residents", "github.com"))
assert about.page({}, None, _say2).count("<img") == 0 and "born without a name" in about.page({}, None, _say2)
assert all((about.PICTURES / (x.split("about/")[1])).is_file() for x in __import__("re").findall(r'src="([^"]+)"', _full)) and _full.count("<img") == 5
# (brain/observatory.html opens these two by their place)
assert (_labels.index("Diary"), _labels.index("Bestiary")) == (2, 4)
# 9. Only the public Bestiary can reveal an illustration. The record can
# contain writing before the encounter ends and its count is filled in.
from xml.etree import ElementTree as _xml  # noqa: E402

_guide = home.field_guide
assert not _guide.records({"kinds": {"fog": {}, "reaper": {"count": 4}, "measurer": {"note": "preview"}},
                           "people": {"stranger-1": {"count": 2}}})
assert not home.highlights([], [])
assert not home.highlights([], _guide.records({"kinds": {"glassbeak": {"count": 1}}}))
_seen = {"name": "<Heron>", "note": "<b>reed</b>", "last": _rows[0]["time"]}
_observed = _guide.records({"kinds": {"glassbeak": _seen, "fog": {"first": _rows[1]["time"]}}})
assert _observed == [("fog", {"first": _rows[1]["time"]}), ("glassbeak", _seen)]
_leaves = home.highlights(_rows, _observed)
assert 'value="1"' in _leaves and _guide.image("glassbeak") in _leaves and _leaves.count("<img") == 1
assert "&lt;Heron&gt;" in _leaves and "&lt;b&gt;reed&lt;/b&gt;" in _leaves and "&lt;img&gt;" in _leaves
assert _guide.records({"people": {"pedlar-curios": _seen}}) == [("pedlar-curios", _seen)]
_family = {"kinds": {"neighbours": {"count": 2}}}
assert _guide.records(_family)[0][0] == "neighbours"
_family["neighbours"] = {"costumes": {"ghost": _seen, "witch": {"last": _rows[1]["time"]},
                                     "all": {"count": 1}, "robot": {"count": 0}}}
assert _guide.recognised_costumes(_family) == ["neighbours-witch", "neighbours-ghost"]
assert _guide.records(_family)[0][0] == "neighbours-witch"
for _key in ("bloom", "warden"):
    _sighting = {"kinds": {_key: {"note": "A first impression."}}}
    assert _guide.records(_sighting)[0][0] == _key + "-closed"
    assert _guide.records(dict(_sighting, step=2))[0][0] == _key

# Art is released in small batches. A missing plate must never hide the
# observation, break its link, or leave a broken image on the page.
for _plate in ("glassbeak", "axolotl", "crawl", "jester-friendly"):
    assert _guide.image(_plate), _plate
_missing = home.highlights([], [("unillustrated", _seen)])
assert "&lt;Heron&gt;" in _missing and "read-field" in _missing and "<img" not in _missing
# Journal pages: only for a being that has one, never hiding the older drawing when the website is unknown.
_base, _guide.BASE = _guide.BASE, "https://example.test/x/"
try:
    assert 'src="https://example.test/x/plates/glassbeak.webp"' in _guide.image("glassbeak")
    assert _guide.image("glassbeak", '"><b>').count("<") == 3 and "<b>" not in _guide.image("glassbeak", '"><b>')
    assert not _guide.image("reaper") and not _guide.image("../../world/known")
    # the lute belongs to a minstrel, the pots to a tinker: nobody else is shown with them
    _road = {"people": {"traveller-1": {"name": "Yolande the minstrel", "count": 1}, "traveller-2": {"name": "Mab, messenger", "count": 1},
                        "traveller-3": {"count": 1}, "pedlar-tinker": {"count": 1}, "pedlar-spicer": {"count": 1}}}
    assert sorted(p for p, _ in _guide.records(_road) if _guide.image(p)) == ["pedlar-tinker", "traveller-minstrel"]
finally:
    _guide.BASE = _base
# The other children are told apart by costume, with the company the record shows and no more.
_kids = {"kinds": {"parent": {"first": "2026-12-14T21:32:00+00:00", "last": "2026-12-20T21:32:00+00:00", "count": 2}},
         "neighbours": {"costumes": {"cat": {"count": 1, "last": "2026-12-14T21:32:00+00:00"},
                                     "witch": {"count": 1, "last": "2026-12-22T20:44:00+00:00"}, "robot": {"count": 1},
                                     "ghost": {"count": 2, "last": "2026-12-22T20:44:00+00:00"}, "fish": {}}}}
assert _guide.last_came(_kids, "neighbours-witch") == ("witch", "2026-12-22T20:44:00+00:00", ["the sheet ghost"])
assert _guide.last_came(_kids, "neighbours-cat")[2] == ["the Parent"]
assert _guide.last_came(_kids, "neighbours-robot") == ("cardboard-box robot", "", [])
# A page in the project is public, so each one must be of a being he has met.
_book = json.loads((REPO / "world" / "bestiary.json").read_text(encoding="utf-8"))
_log = [json.loads(line) for line in (REPO / "world" / "encounters.jsonl").read_text(encoding="utf-8").splitlines()]
_met = {p for p, _ in _guide.records(_book)} | set(_guide.recognised_costumes(_book))
_met |= {f"{_guide.PORTRAITS[k]}-{a}" for k, ages in _guide.ages_met(_log).items() if k in _guide.PORTRAITS for a in ages if a}
_met |= {p for k in _guide.FACES for p in _guide.faces_met(k, _log)}
for _file in _guide.PAGES.glob("*"):
    assert _file.suffix == ".webp" and _file.stem in _met, f"{_file.name}: he hasn't met this one yet"
    assert _file.stat().st_size < 160000, _file
for _file in _guide.ART.glob("*.svg"):
    assert _file.stat().st_size < 24000, _file
    for _node in _xml.parse(_file).iter():
        assert _node.tag.split("}")[-1] in {"svg", "path", "circle", "g"}, _file
        assert set(_node.attrib) <= {"viewBox", "transform", "fill", "stroke", "stroke-width", "d",
                                    "cx", "cy", "r", "opacity"}, _file
assert home.margin({"activity": "repair"}) != home.margin({"activity": "sleep"})
assert not home.margin({"activity": "fish", "attempt": True})
assert not home.margin({"activity": "build", "fallback": True})
assert not home.margin({"activity": "unfamiliar"})
assert 'opacity="0.50"' in home.landscape({"repairs": {"roof": {"done": 1, "needed": 2}}})
assert home.landscape({"buildings": [{"plot": 7}]}) == home.landscape({})
assert len({home.landscape({"buildings": [{"plot": 0, **site}]}) for site in
            ({}, {"done": 1, "needed": 2}, {"finished": True})}) == 3
shutil.rmtree(T, ignore_errors=True)
print("home page checks passed")
