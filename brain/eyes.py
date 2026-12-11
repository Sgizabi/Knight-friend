"""His eyes: a drawing he made, turned into a picture a vision model can look at.

The easel gives SVG code; the model that draws never sees the result. Here the code is drawn by a
real browser (headless Chrome, the same engine visitors see it in), and the picture goes to a
model that can see. Everything fails soft: no browser, no picture, no look (he draws as before).
"""

import base64
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

WIDTH, HEIGHT = 768, 576     # 480x360 drawings at 1.6x: one 768-pixel tile for the vision model

# The page the drawing sits on while it's photographed: nothing loads, nothing runs.
PAGE = ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; style-src 'unsafe-inline'; "
        "img-src data:\">"
        "<style>html,body{margin:0;padding:0;background:#fbf7ee;overflow:hidden}"
        "svg{display:block;width:%dpx;height:%dpx}</style></head><body>%s</body></html>")

_WINDOWS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]


def browser():
    """Where a Chromium browser is, or None."""
    named = os.environ.get("KNIGHT_CHROME")
    if named and Path(named).exists():
        return named
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    if platform.system() == "Windows":
        for path in _WINDOWS:
            if Path(path).exists():
                return path
    return None


def render(svg, width=WIDTH, height=HEIGHT):
    """PNG bytes of a (sanitized) SVG as a browser draws it, or None. The page's CSP lets nothing run
    or load, on top of craft.sanitize_svg having taken out anything that could. (Chrome's own
    scripts-off switch can't be used: it stops the screenshot itself.)"""
    exe = browser()
    if not exe or not svg:
        return None
    with tempfile.TemporaryDirectory(prefix="knight-eyes-") as tmp:
        page = Path(tmp) / "drawing.html"
        shot = Path(tmp) / "drawing.png"
        page.write_text(PAGE % (width, height, svg), encoding="utf-8")
        base = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--mute-audio",
                "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--disable-sync",
                "--disable-background-networking",
                f"--user-data-dir={Path(tmp) / 'profile'}", f"--window-size={width},{height}",
                f"--screenshot={shot}", page.as_uri()]
        # Some machines (containers) refuse Chrome's sandbox; then once more without it. The page
        # has no scripts and may load nothing, so the sandbox has little to guard there.
        for extra in ([], ["--no-sandbox"]):
            try:
                subprocess.run(base[:1] + extra + base[1:], capture_output=True, timeout=45)
            except (OSError, subprocess.SubprocessError):
                return None
            if shot.exists() and shot.stat().st_size > 500:
                return shot.read_bytes()
    return None


def image_part(png):
    """The picture as a chat message part (OpenAI-style, which Gemini's endpoint reads)."""
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(png).decode("ascii")}}


# --- the look -------------------------------------------------------------------
# One call to a model that can see (Gemini): a plain description, what a stranger would call it,
# and, piece by piece, whether what he meant to show can be recognised. It is told neither to
# praise nor to criticise; in the first test (docs/dev/eyes-test/) it praised nothing that wasn't
# there and caught a missing face, a mouse that read as an antenna, hats floating off heads.
LOOK_TOKENS = 900          # its reply (its own thinking gets llm.GEMINI_ROOM on top)
ROOM_LEFT = 6000           # look only while this much of Gemini's day is left, so the beings who
                           # speak through Gemini (jester, neighbours) keep their voices
LESSONS_KEPT = 8           # his drawing notebook: the newest this many


def see_prompt(meant, items=None):
    pieces = "".join(f"\n- {x}" for x in (items or [])) or f"\n- {meant}"
    return ("Someone drew this picture. They meant it to show: " + meant + ".\n"
            "Look only at the picture, as a stranger would. Describe what is actually there, then go "
            "through what they meant to show, piece by piece:" + pieces + "\n"
            "For each, say whether a stranger would recognise it, and if not, what it looks like instead. "
            "Then note what a stranger would find odd at first glance, at most three things (for example "
            "something cut off by the frame, a missing face, a thing hanging in the air with nothing holding "
            "it). Shapes that overlap are touching. Be plain, neither kind nor harsh; say nothing about "
            "skill or style.\n"
            'Reply as JSON: {"see": "what is there, 40-80 words", "first_glance": "what a stranger would '
            'call it, one short line", "pieces": [{"meant": "", "recognisable": "yes|partly|no", '
            '"looks_like": ""}], "odd": [""]}')


def read_look(data):
    """The look's reply, trimmed to what's usable, or None."""
    if not isinstance(data, dict) or not str(data.get("see") or "").strip():
        return None
    pieces = []
    for p in (data.get("pieces") or [])[:8]:
        if isinstance(p, dict) and p.get("meant"):
            r = str(p.get("recognisable") or "").lower()
            pieces.append({"meant": str(p["meant"])[:80], "recognisable": r if r in ("yes", "partly", "no") else "partly",
                           "looks_like": str(p.get("looks_like") or "")[:120]})
    glance = _clean(data.get("first_glance")).rstrip(". ")[:120]
    glance = glance[:1].lower() + glance[1:] if glance[:2] != "I " else glance
    return {"see": _clean(data["see"])[:600], "first_glance": glance,
            "pieces": pieces, "odd": [_clean(x)[:140] for x in (data.get("odd") or []) if _clean(x)][:3]}


def tell(look):
    """What he sees, in the second person, for his own prompt."""
    lines = [f"What you see: {look['see']}"]
    if look["first_glance"]:
        lines.append(f"Someone who didn't know what you meant would say it's: {look['first_glance']}.")
    for p in look["pieces"]:
        if p["recognisable"] == "yes":
            lines.append(f"- {p['meant']}: easy to make out.")
        else:
            lines.append(f"- {p['meant']}: {'hard to make out' if p['recognisable'] == 'partly' else 'not there to a stranger'}"
                         + (f"; it looks like {p['looks_like']}" if p["looks_like"] else "") + ".")
    if look["odd"]:
        lines.append("What reads oddly: " + "; ".join(look["odd"]) + ".")
    return "\n".join(lines)


def choice_prompt(what, title, look, svg, lessons, again_rules=""):
    notes = notebook(lessons)
    return (f"You step back from the easel and look at what you drew: {what} ('{title}').\n\n"
            f"{tell(look)}\n\n"
            f"The drawing's code, as it is:\n```svg\n{svg}\n```\n\n"
            f"{notes}"
            "It's your drawing. You can hang it as it is, or draw it once more (only once; whichever "
            f"you choose is what hangs).{again_rules}\n"
            "Write what you make of it, in your own words. If looking taught you something about "
            "drawing that isn't in your notebook yet and you'd like to keep, write it in a line (or "
            "leave it empty).\n"
            "Reply with these lines:\nCHOICE: hang or again\nTHOUGHT: <a sentence or two>\n"
            "LESSON: <a short line, or empty>\n"
            "and if again: a line 'TITLE: <title>' and the new SVG in a ```svg code block (viewBox "
            "'0 0 480 360', the same simple shapes, no images, links or scripts).")


def read_choice(reply):
    import craft
    text = reply or ""
    choice = _line(text, "CHOICE", 20).lower().strip("*_ ")
    return {"again": choice.startswith("again"),
            "thought": _line(text, "THOUGHT", 240),
            "lesson": _lesson(_line(text, "LESSON", 200)),
            "title": craft.header_value(text, "TITLE"),
            "svg": craft.sanitize_svg(text) if choice.startswith("again") else None}


def _line(text, key, limit):
    match = re.search(rf"^\s*\**{key}\**:[ \t]*(.*)$", text or "", re.I | re.M)
    return _clean(match.group(1))[:limit] if match else ""


def _clean(text):
    """One plain line: no control characters (a reply once carried a NUL), no runs of spaces."""
    return re.sub(r"\s+", " ", re.sub(r"[\x00-\x08\x0b-\x1f\x7f]", "", str(text or ""))).strip()


def _lesson(text):
    text = _clean(text).strip(" .-\"'*")
    if len(text) < 4 or text.lower() in ("empty", "none", "nothing", "n/a", "<empty>", "(empty)"):
        return ""
    return text[:120]


# --- his drawing notebook --------------------------------------------------------
# Lessons he wrote himself after looking. Kept apart from his character sheet (condense never
# reads them); shown back to him only when he draws, as his own notes to use or not.

def load_lessons(world):
    try:
        data = json.loads((Path(world) / "drawing_notes.json").read_text(encoding="utf-8"))
        return [x for x in data.get("lessons", []) if isinstance(x, dict) and x.get("text")][-LESSONS_KEPT:]
    except (OSError, ValueError, AttributeError):
        return []


def add_lesson(world, text, when):
    text = _lesson(text)
    if not text:
        return False
    lessons = load_lessons(world)
    if any(x["text"].lower() == text.lower() for x in lessons):
        return False
    # a line that says what an older note says (most of its words) takes that note's place, so the
    # notebook keeps several lessons rather than one lesson in several wordings
    lessons = [x for x in lessons if not _same(x["text"], text)]
    lessons = (lessons + [{"text": text, "time": when}])[-LESSONS_KEPT:]
    (Path(world) / "drawing_notes.json").write_text(json.dumps({"lessons": lessons}, indent=2, ensure_ascii=False) + "\n",
                                                   encoding="utf-8")
    return True


_FILLER = {"their", "them", "they", "make", "makes", "look", "looks", "keep", "even", "every", "just", "with",
           "that", "this", "from", "into", "than", "what", "when", "should", "need", "needs", "always", "never",
           "more", "less", "like", "your", "mine", "only", "also", "will", "would", "can't", "don't", "each"}


def _words(text):
    return {w[:5] for w in re.findall(r"[a-z']+", text.lower()) if len(w) > 3 and w not in _FILLER}


def _same(a, b):
    a, b = _words(a), _words(b)
    shared = len(a & b)
    return shared >= 3 and shared / min(len(a), len(b)) >= 0.5


def notebook(lessons):
    if not lessons:
        return ""
    return ("Notes you've kept in your drawing notebook, from looking at earlier drawings (yours, to use or not):\n"
            + "\n".join(f"- {x['text']}" for x in lessons) + "\n\n")


def summary(note):
    """What looking added, for the activity's summary (and so his diary)."""
    if not note:
        return ""
    text = f" Stepping back, it looked to you like {note['seen'] or 'something you could not name'}."
    if note.get("thought"):
        text += f" You thought: {note['thought']}"
        text += "" if text.endswith((".", "!", "?")) else "."
    if note["tries"] == 2:
        text += " You drew it once more and hung that one" + (f"; now it looks like {note['seen_after']}." if note.get("seen_after") else ".")
    elif note.get("redraw_failed"):
        text += " You tried it once more, but that one smeared, so the first one hangs."
    if note.get("lesson"):
        text += f" In your drawing notebook you wrote: {note['lesson']}."
    return text
