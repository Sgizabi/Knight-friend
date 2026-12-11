"""His portrait of you: a visitor describes themselves from a picker at the gate, and Rooken may
draw them at his easel (his choice, like everything he does).

Nothing is typed but an optional name (screened like every name): the picks are numbers into the
fixed lists below, so a request can't put words in his mouth.

How a request travels: the Visit tab sends a visit of kind "portrait" whose item is the picks
('p:031247', or 'p:031247:Kitty' with a name). When he wakes he reads it with the other visits and
it waits in world/portraits.json. When he chooses 'portrait' he draws the oldest request through
the same easel path as his own drawings, and a code check (judge) decides whether what he drew is
a portrait at all before it can hang: one more try if not, then it ends as the easel does
("the ink smeared").
"""

import datetime as dt
import json
import math
import re
import xml.etree.ElementTree as ET

# --- the picker -----------------------------------------------------------------
# id order is the item's digit order: wear, head, carry, with, main colour, second colour
WEAR = ["a hooded cloak", "a long travelling coat", "a plain tunic with a belt", "a patched jerkin",
        "a thick knitted jumper", "a scarf wound up to the chin", "an apron with deep pockets",
        "a raincoat", "a fur-trimmed coat"]
HEAD = ["the hood up", "a wide-brimmed hat", "a woolly cap", "short hair", "long hair", "a braid",
        "curly hair", "a bald head", "spectacles"]
CARRY = ["nothing in hand", "a lantern", "a walking staff", "a satchel of books", "a basket of apples",
         "a fishing rod", "a flute", "a bunch of wildflowers", "a mug of something hot", "a kite"]
WITH = ["no one", "a small bird on the shoulder", "a cat at their feet", "a dog beside them",
        "a crow on the shoulder", "a frog peeking from a pocket", "a hedgehog in their hands",
        "a moth on the hat", "a mouse on the shoulder"]
# name, hex (the check looks for these, or near them; he is told the hex as a hint)
COLOURS = [("moss green", "#5a7a3a"), ("rust red", "#a0442c"), ("deep blue", "#2e4a7a"),
           ("ochre yellow", "#c9962e"), ("plum", "#6b3a5e"), ("slate grey", "#5f6b73"),
           ("cream", "#e8dcc0"), ("charcoal", "#2b2b2b"), ("teal", "#2f7a74"), ("rose pink", "#c97a86")]
FIELDS = [("wear", WEAR), ("head", HEAD), ("carry", CARRY), ("with", WITH), ("main", COLOURS), ("second", COLOURS)]
ITEM = re.compile(r"^p:(\d{6})(?::(.+))?$")

DAILY = 3            # requests accepted a day, all visitors (each drawing is ~7k of his tokens, ~14k with a retry)
WAITING_MOST = 6     # the queue at the easel; past this, new requests aren't taken
WAIT_DAYS = 4        # a request he hasn't drawn after this long is let go
TRIES = 2            # one more try when the first doesn't come out as a portrait


def encode(picks, name=None):
    item = "p:" + "".join(str(int(picks[f])) for f, _ in FIELDS)
    return item + (f":{name}" if name else "")


def parse(item, name_ok=None):
    """'p:031247' or 'p:031247:Kitty' -> {"wear": 0, ..., "name": None|"Kitty"}, or None if invalid.
    name_ok: the pattern a name must match (visitors.NAME)."""
    m = ITEM.fullmatch((item or "").strip())
    if not m:
        return None
    digits = [int(c) for c in m.group(1)]
    if any(d >= len(options) for d, (_, options) in zip(digits, FIELDS)):
        return None
    if m.group(2) is not None and not (name_ok and name_ok.fullmatch(m.group(2))):
        return None
    picks = {f: d for d, (f, _) in zip(digits, FIELDS)}
    picks["name"] = m.group(2)
    return picks


def describe(p):
    """The person, in plain words, from their picks."""
    main, second = COLOURS[p["main"]], COLOURS[p["second"]]
    colours = (f"{main[0]} (about {main[1]})" if p["main"] == p["second"] else
               f"{main[0]} (about {main[1]}) and {second[0]} (about {second[1]})")
    head = HEAD[p["head"]]
    head = f"with {head}" if not head.startswith("spectacles") else "wearing spectacles"
    carry = CARRY[p["carry"]]
    carry = "their hands empty" if p["carry"] == 0 else f"carrying {carry}"
    along = "" if p["with"] == 0 else f", with {WITH[p['with']]}"
    return f"someone in {WEAR[p['wear']]}, {head}, {carry}{along}; their colours are {colours}"


def short(p):
    """'a hooded cloak, a lantern, a crow' (for the page and his news)."""
    bits = [WEAR[p["wear"]]] + ([CARRY[p["carry"]]] if p["carry"] else []) + ([WITH[p["with"]]] if p["with"] else [])
    return ", ".join(bits)


def checklist(p):
    """What the visitor will look for in it: 'the hooded cloak, the hood up, the lantern, the crow'."""
    def the(x):
        return re.sub(r"^(a|an) ", "the ", x)
    bits = [the(WEAR[p["wear"]]), the(HEAD[p["head"]])]
    if p["carry"]:
        bits.append(the(CARRY[p["carry"]]))
    if p["with"]:
        bits.append(the(re.sub(r" (on|at|beside|peeking|in|from) .*$", "", WITH[p["with"]])))
    return ", ".join(bits)


def seen_as(p):
    """What his eyes are told he meant (eyes.py): the picks without the hex or any name."""
    return "a portrait of " + re.sub(r" \(about #[0-9a-fA-F]{6}\)", "", describe(p))


def pieces(p):
    """The pieces the look goes through one by one: what the visitor will look for, and their colours."""
    main, second = COLOURS[p["main"]][0], COLOURS[p["second"]][0]
    return checklist(p).split(", ") + [f"their colours, {main}" + ("" if main == second else f" and {second}")]


def prompt(p, problem=None, notes=""):
    name = f" They gave the name {p['name']}." if p.get("name") else ""
    again = (f"\nYour first try didn't come out as a portrait of them: {problem}. Draw them again."
             if problem else "")
    return (
        f"A visitor at the gate asked for their portrait. They described themselves from the list at "
        f"the gate: {describe(p)}.{name}\n"
        "Draw them as one SVG image: viewBox '0 0 480 360', simple shapes (rect, circle, ellipse, path, "
        "polygon, line, text, gradients). Under 6000 characters. No images, links or scripts.\n"
        "This one is a portrait: the person is the picture. Draw the one figure large, filling most of "
        "the frame's height, head and shoulders or the whole figure, as you like, with the whole head "
        f"(and any hat) inside the frame. They'll look for: {checklist(p)}. Each should be easy to "
        "spot, in their colours; an animal with them big enough to see what it is. A little background "
        f"is fine. Your own style; it can be clumsy, odd or lovely.{again}\n{notes}"
        "Reply with a line 'TITLE: <title>' and then the SVG in a ```svg code block.")


# --- the code check ------------------------------------------------------------
# Rough on purpose: it only has to tell a portrait from a muddle. It finds the shapes drawn in
# the visitor's two colours (their clothes, mostly) and asks: are there enough shapes in all, are
# both colours there, and does what's in their colours reach a fair height of the frame?
MIN_SHAPES = 10          # drawn shapes in all, backgrounds not counted
FIGURE_HEIGHT = 0.45     # the part in their colours spans at least this share of the frame's height
COLOUR_NEAR = 80         # how far (RGB distance) a shade can be from a picked colour and still count
SHAPES = {"rect", "circle", "ellipse", "line", "polygon", "polyline", "path"}

NAMED = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff",
         "yellow": "#ffff00", "gray": "#808080", "grey": "#808080", "brown": "#a52a2a", "orange": "#ffa500",
         "purple": "#800080", "pink": "#ffc0cb", "navy": "#000080", "teal": "#008080", "olive": "#808000",
         "maroon": "#800000", "silver": "#c0c0c0", "gold": "#ffd700", "tan": "#d2b48c", "beige": "#f5f5dc",
         "darkgreen": "#006400", "darkblue": "#00008b", "darkred": "#8b0000", "darkgray": "#a9a9a9",
         "darkgrey": "#a9a9a9", "dimgray": "#696969", "dimgrey": "#696969", "slategray": "#708090",
         "slategrey": "#708090", "sienna": "#a0522d", "saddlebrown": "#8b4513", "peru": "#cd853f",
         "chocolate": "#d2691e", "goldenrod": "#daa520", "darkgoldenrod": "#b8860b", "khaki": "#f0e68c",
         "plum": "#dda0dd", "indigo": "#4b0082", "crimson": "#dc143c", "firebrick": "#b22222",
         "forestgreen": "#228b22", "olivedrab": "#6b8e23", "darkolivegreen": "#556b2f", "seagreen": "#2e8b57",
         "steelblue": "#4682b4", "midnightblue": "#191970", "royalblue": "#4169e1", "cadetblue": "#5f9ea0",
         "darkslategray": "#2f4f4f", "darkslategrey": "#2f4f4f", "lightgray": "#d3d3d3", "ivory": "#fffff0",
         "wheat": "#f5deb3", "linen": "#faf0e6", "cornsilk": "#fff8dc", "rosybrown": "#bc8f8f",
         "hotpink": "#ff69b4", "palevioletred": "#db7093", "darkslateblue": "#483d8b", "darkcyan": "#008b8b",
         "lightslategray": "#778899", "burlywood": "#deb887", "moccasin": "#ffe4b5", "salmon": "#fa8072",
         "coral": "#ff7f50", "tomato": "#ff6347", "darkmagenta": "#8b008b", "mediumpurple": "#9370db",
         "thistle": "#d8bfd8", "lavender": "#e6e6fa", "lightyellow": "#ffffe0", "lemonchiffon": "#fffacd"}


def _rgb(value):
    v = (value or "").strip().lower()
    v = NAMED.get(v, v)
    m = re.fullmatch(r"#([0-9a-f]{3}|[0-9a-f]{6})", v)
    if m:
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(\s*(\d+)%?\s*,\s*(\d+)%?\s*,\s*(\d+)%?.*\)", v)
    if m:
        return tuple(min(255, int(x)) for x in m.groups())
    return None


def _near(a, b):
    return a is not None and b is not None and math.dist(a, b) <= COLOUR_NEAR


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def _num(value, default=0.0):
    try:
        return float(re.match(r"\s*(-?[\d.]+(?:e-?\d+)?)", str(value)).group(1))
    except (AttributeError, TypeError, ValueError):
        return default


def _mul(a, b):
    """Affine matrices as (a, b, c, d, e, f): x' = a x + c y + e, y' = b x + d y + f."""
    return (a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3],
            a[1] * b[2] + a[3] * b[3], a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5])


IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _transform(text):
    m = IDENTITY
    for name, args in re.findall(r"(\w+)\s*\(([^)]*)\)", text or ""):
        n = [float(x) for x in re.findall(r"-?[\d.]+(?:e-?\d+)?", args)]
        name = name.lower()
        if name == "translate" and n:
            t = (1, 0, 0, 1, n[0], n[1] if len(n) > 1 else 0)
        elif name == "scale" and n:
            t = (n[0], 0, 0, n[1] if len(n) > 1 else n[0], 0, 0)
        elif name == "rotate" and n:
            r = math.radians(n[0])
            t = (math.cos(r), math.sin(r), -math.sin(r), math.cos(r), 0, 0)
            if len(n) >= 3:
                t = _mul(_mul((1, 0, 0, 1, n[1], n[2]), t), (1, 0, 0, 1, -n[1], -n[2]))
        elif name == "matrix" and len(n) == 6:
            t = tuple(n)
        else:
            continue
        m = _mul(m, t)
    return m


def _path_points(d):
    """Every point a path passes through or pulls toward (end and control points), absolute."""
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", d or "")
    pts, x, y, sx, sy, cmd, i = [], 0.0, 0.0, 0.0, 0.0, None, 0
    sizes = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7, "z": 0}
    while i < len(tokens):
        if re.fullmatch(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                x, y = sx, sy
                continue
        if cmd is None:
            break
        n = sizes[cmd.lower()]
        try:
            args = [float(t) for t in tokens[i:i + n]]
        except ValueError:
            break
        if len(args) < n:
            break
        i += n
        rel = cmd.islower()
        c = cmd.lower()
        if c == "h":
            x = args[0] + (x if rel else 0)
        elif c == "v":
            y = args[0] + (y if rel else 0)
        elif c == "a":
            x, y = args[5] + (x if rel else 0), args[6] + (y if rel else 0)
            pts.append((x - args[0], y - args[1]))       # an arc can bulge by its radii
            pts.append((x + args[0], y + args[1]))
        else:
            for j in range(0, n - 2, 2):
                pts.append((args[j] + (x if rel else 0), args[j + 1] + (y if rel else 0)))
            x, y = args[n - 2] + (x if rel else 0), args[n - 1] + (y if rel else 0)
        pts.append((x, y))
        if c == "m":
            sx, sy = x, y
            cmd = "l" if rel else "L"                    # more pairs after a move are lines
    return pts


def _points(el):
    t = _local(el.tag)
    g = el.get
    if t == "rect":
        x, y, w, h = _num(g("x")), _num(g("y")), _num(g("width")), _num(g("height"))
        return [(x, y), (x + w, y + h), (x + w, y), (x, y + h)]
    if t == "circle":
        cx, cy, r = _num(g("cx")), _num(g("cy")), _num(g("r"))
        return [(cx - r, cy - r), (cx + r, cy + r), (cx + r, cy - r), (cx - r, cy + r)]
    if t == "ellipse":
        cx, cy, rx, ry = _num(g("cx")), _num(g("cy")), _num(g("rx")), _num(g("ry"))
        return [(cx - rx, cy - ry), (cx + rx, cy + ry), (cx + rx, cy - ry), (cx - rx, cy + ry)]
    if t == "line":
        return [(_num(g("x1")), _num(g("y1"))), (_num(g("x2")), _num(g("y2")))]
    if t in ("polygon", "polyline"):
        n = [float(v) for v in re.findall(r"-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", g("points") or "")]
        return list(zip(n[0::2], n[1::2]))
    if t == "path":
        return _path_points(g("d"))
    return []


def _style(el):
    out = {}
    for part in (el.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    for k in ("fill", "stroke"):
        if el.get(k) is not None and k not in out:
            out[k] = el.get(k)
    return out


def shapes(svg):
    """[(kind, bbox, colours)] for each drawn shape, transforms applied; and the frame (x, y, w, h)."""
    root = ET.fromstring(svg)
    vb = [float(v) for v in re.findall(r"-?[\d.]+", root.get("viewBox") or "")]
    frame = tuple(vb) if len(vb) == 4 else (0.0, 0.0, _num(root.get("width"), 480), _num(root.get("height"), 360))
    gradients = {}
    for el in root.iter():
        if _local(el.tag) in ("lineargradient", "radialgradient") and el.get("id"):
            stops = [_rgb(_style(s).get("stop-color") or s.get("stop-color")) for s in el.iter() if _local(s.tag) == "stop"]
            gradients[el.get("id")] = [c for c in stops if c]
    out = []

    def colours(value):
        m = re.match(r"\s*url\(\s*#([^)\s]+)\s*\)", value or "")
        if m:
            return gradients.get(m.group(1), [])
        c = _rgb(value)
        return [c] if c else []

    def walk(el, matrix, paint):
        t = _local(el.tag)
        if t in ("defs", "lineargradient", "radialgradient", "clippath", "mask", "pattern", "symbol", "style", "title"):
            return
        matrix = _mul(matrix, _transform(el.get("transform")))
        st = _style(el)
        paint = {k: st.get(k, paint.get(k)) for k in ("fill", "stroke")}
        if t in SHAPES:
            pts = [(matrix[0] * x + matrix[2] * y + matrix[4], matrix[1] * x + matrix[3] * y + matrix[5])
                   for x, y in _points(el)]
            if pts:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                fill = paint.get("fill")
                cols = (colours(fill) if fill is not None else [(0, 0, 0)]) + colours(paint.get("stroke"))
                out.append((t, (min(xs), min(ys), max(xs), max(ys)), cols))
        for child in el:
            walk(child, matrix, paint)

    walk(root, IDENTITY, {})
    return out, frame


def judge(svg, p):
    """(True, "") if this reads as their portrait, else (False, what was off, in his words)."""
    if not svg:
        return False, "the drawing didn't come out at all"
    try:
        found, (fx, fy, fw, fh) = shapes(svg)
    except (ET.ParseError, ValueError, ZeroDivisionError):
        return False, "the drawing didn't come out at all"
    if fw <= 0 or fh <= 0:
        return False, "the drawing didn't come out at all"

    def clip(b):
        return (max(b[0], fx), max(b[1], fy), min(b[2], fx + fw), min(b[3], fy + fh))
    drawn = []
    for kind, box, cols in found:
        x0, y0, x1, y1 = clip(box)
        if x1 <= x0 and y1 <= y0:
            continue                                     # off the page
        if (x1 - x0) >= 0.9 * fw:                        # sky, ground, a backdrop: scenery, not the person
            continue
        drawn.append(((x0, y0, x1, y1), cols))
    if len(drawn) < MIN_SHAPES:
        return False, "it came out as only a few shapes, too bare to be anyone"
    want = [_rgb(COLOURS[p["main"]][1]), _rgb(COLOURS[p["second"]][1])]
    missing = [COLOURS[i][0] for i, c in zip((p["main"], p["second"]), want)
               if not any(_near(c, col) for _, cols in drawn for col in cols)]
    if missing:
        return False, f"their colours aren't there ({' and '.join(dict.fromkeys(missing))})"
    theirs = [b for b, cols in drawn if any(_near(c, col) for c in want for col in cols)]
    top, bottom = min(b[1] for b in theirs), max(b[3] for b in theirs)
    if (bottom - top) < FIGURE_HEIGHT * fh:
        return False, "they came out small in the frame, not the picture"
    return True, ""


# --- the queue at the easel (world/portraits.json) -------------------------------

def load(world):
    try:
        return json.loads((world / "portraits.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"waiting": [], "done": []}


def save(world, queue):
    (world / "portraits.json").write_text(json.dumps(queue, ensure_ascii=False, indent=2), encoding="utf-8")


def take_requests(world, events, now, name_ok=None):
    """Add new requests (visit events of kind 'portrait') to the queue: one waiting per visitor, at
    most WAITING_MOST, oldest let go after WAIT_DAYS. Returns the queue and how many were added."""
    queue = load(world)
    cutoff = (now - dt.timedelta(days=WAIT_DAYS)).isoformat()
    queue["waiting"] = [r for r in queue.get("waiting", []) if r.get("time", "") >= cutoff]
    added = 0
    for e in events:
        picks = parse(e.get("item"), name_ok)
        if not picks or len(queue["waiting"]) >= WAITING_MOST:
            continue
        who = e.get("who") or ""
        if who and any(r.get("who") == who for r in queue["waiting"]):
            continue                                     # one waiting at a time each
        queue["waiting"].append({"item": e["item"], "who": who, "time": e["time"]})
        added += 1
    save(world, queue)
    return queue, added


def finish(world, request, outcome, file=None, title=None, when=None):
    """Take a request off the queue: outcome 'drawn' (file, title), 'smeared' or 'held'."""
    queue = load(world)
    queue["waiting"] = [r for r in queue.get("waiting", []) if r != request]
    queue["done"] = (queue.get("done", []) + [{**request, "outcome": outcome, "time_done": when,
                                                **({"file": file, "title": title} if file else {})}])[-60:]
    save(world, queue)
