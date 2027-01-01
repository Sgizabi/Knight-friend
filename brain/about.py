"""The About page: who lives here, and how it all works. Presentation only, inside st.html. Names come from the
residents' own records and are escaped; what a visitor can do is told only while it is open."""
from html import escape
from pathlib import Path

PICTURES = Path(__file__).parent.parent / "docs" / "about"   # (drawn by Codex; the website serves them)


def picture(base, name, alt, size, css=""):
    """One picture, opening on its own when clicked. Nothing at all where the website isn't known or hasn't got it."""
    if not base or not (PICTURES / f"{name}.webp").is_file():
        return ""
    address = escape(f"{base}about/{name}.webp")
    return (f'<a class="print {css}" href="{address}" target="_blank" rel="noopener"><img src="{address}" '
            f'width="{size[0]}" height="{size[1]}" loading="lazy" alt="{escape(alt)}"></a>')


def fold(title, *paragraphs):
    return f'<details><summary>{title}</summary>{"".join(f"<p>{p}</p>" for p in paragraphs if p)}</details>'


def first(who, otherwise):
    return escape((str(who.get("name") or "").split() or [otherwise])[0])


def page(identity, other, titles, base="", fire=True, games=True, drawings=False, site="", repo=""):
    """other: the second resident as the website tells of him, or nothing while he isn't shown.
    titles: what the tabs say. site, repo: the knight's website and the project, if there are any."""
    name, known = first(identity, "the knight"), bool(identity.get("name"))
    full = escape(f'{identity.get("name") or ""} {identity.get("epithet") or ""}'.strip())
    tab = {k: f"<em>{escape(v)}</em>" for k, v in titles.items()}
    both = bool(other and other.get("name"))
    he = first(other, "") if both else ""
    names = "He was born without a name."
    if known:
        names = (f"The knight named himself {full}. He chose his own values, quirks and fears. "
                 f"You can read them in {tab['Mind']}.")
    walls = "the drawings on the walls, the projects on his shelf" if drawings else "the projects on his shelf"
    people = (f'<article>{picture(base, "rooken", f"{name} in a closed steel helm, green tabard and faded red cape, carrying a journal under one arm.", (1122, 1402))}'
              f'<h3>{name if known else "The knight"}</h3><p>{names}</p>'
              f'<p>His work is all around the keep. Look for {walls} and the scrolls on his desk. '
              f'You can read them in the {tab["Workshop"]} and {tab["Writings"]}.</p></article>')
    if both:
        called = " ".join(str(other.get("epithet") or "").split())
        called = f", and calls himself {escape(called)}" if called else ""
        people += (f'<article>{picture(base, "orren", f"{he} floats over the stones in a dark hood and folded mantle. A pencil sketch shows his bony hand writing.", (1122, 1402))}'
                   f'<h3>{he}</h3><p>The reaper chose his own name too{called}. He camps beyond the walls, where you’ll find '
                   'a low shelter and a fire. You’ll know him by his long hook and the sliver of daylight beneath his robe.</p>'
                   f'<p>Follow him in the {tab["Keep"]} and open the notebook to see his plans and read the day in his own words.</p></article>')
    lead = ("Two AI residents share the land around a broken stone keep. Each decides how to spend his days, even when nobody is watching."
            if both else "An AI knight lives in a broken stone keep. He decides how to spend his days, even when nobody is watching.")
    lives = (f"Each wakes on a schedule, reads what he remembers and decides what to do next. A wall {name} mends this morning can "
             "still be standing a month later." if both else
             "He wakes on a schedule, reads what he remembers and decides what to do next. A wall he mends this morning can "
             "still be standing a month later.")
    company = [x for x in ("ask to sit by his fire, one visitor at a time" if fire else "",
                           f"challenge him to a game in {tab['Games']}" if games and "Games" in tab else "") if x]
    company = f"You can also {', or '.join(company)}. He answers then and there, and he may say no." if company else ""
    links = " · ".join(f'<a href="{escape(url)}" target="_blank" rel="noopener">{words}</a>' for url, words in (
        (f"{site}keep.html" if site else "", "Open the keep full screen"), (site, f"{name}’s own website"),
        (f"https://github.com/{repo}" if repo else "", "How it’s built, on GitHub")) if url)
    folds = [
        fold("What happens live?",
             f"When {name}’s fire flares and the badge says <em>awake, thinking</em>, he’s making decisions. Between those moments, "
             "the scene plays out his latest plan. Some gestures, like the wave when you click him, happen only on your screen. "
             "He won’t remember them.",
             f"{he} follows his latest plan between wake-ups too. A new one reaches the page a few minutes after he makes it." if both else ""),
        fold(f"Visiting {name}",
             f"At {tab['Visit']} you can knock, leave a small gift or a question, or light a candle in the evening. "
             f"If he answers, look in {tab['New']} when you next come by.",
             company,
             f"To {tab['Letters']} you’ll need the keeper’s passcode. Letters are checked before he reads them, and his replies are "
             "checked before publication. Both are public. Use a first name or nickname and leave out personal details.",
             f"{he} can’t receive visitors yet." if both else ""),
        fold("What the site remembers",
             f"Small cookies in your browser remember your last visit, how far you’ve read in {tab['New']}"
             f"{' and your view by the fire' if fire else ''}. They aren’t saved anywhere else, and {name} doesn’t see when you last looked in.",
             f"If you knock{', leave something or sit by the fire' if fire else ' or leave something'}, your browser also keeps a random code so "
             f"{name} can recognise a returning visitor. Others using this browser may see the same updates."
             f"{' Games use the name you give.' if games else ''}"),
        fold("About the project",
             (f"Each resident thinks with a free AI model. {name}’s comes from Groq, and {he}’s is Google’s Gemini. " if both else
              f"{name} thinks with a free AI model from Groq. ")
             + f"{name}’s memory and wake-up schedule run through GitHub. Streamlit brings his diary, projects and visitor pages "
             "together, and GitHub Pages hosts the keep.", links)]
    dusk = ""
    if both:    # the wide scene, and its two halves where a phone would make him a speck
        dusk = (picture(base, "dusk", f"At dusk {name} rests on a broken stone wall. Across the misty valley, {he} is a small silhouette on the distant ridge.", (2021, 778), "wide")
                + picture(base, "dusk-rooken", f"At dusk {name} rests on a broken stone wall, looking out over a misty valley.", (929, 637), "far")
                + picture(base, "dusk-orren", f"Far across the valley, {he} stands alone on a ridge with his scythe.", (576, 262), "far"))
    return (f'<div class="about"><h2>{"Meet the residents" if both else f"Meet {name}"}</h2><p class="lead">{lead}</p>'
            f'<div class="pair{"" if both else " alone"}">{people}</div>'
            f'<section><div class="divider" aria-hidden="true">✦</div><h3>How {"they live" if both else "he lives"}</h3><p>{lives} '
            'A passing interest might fill a notebook or quietly fade.</p>'
            f'<p>Between wake-ups, the scene follows the plan{"s they" if both else " he"} made. Everyone sees the same hour in the same world. '
            f'The camera is yours to move.</p>{"".join(folds)}</section>{dusk}'
            '<p class="credit">Inspired in part by <a href="https://pinos.world" target="_blank" rel="noopener">Pino</a> by 3eyes.</p></div>')
