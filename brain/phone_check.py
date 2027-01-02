"""Opens the home page in a real browser at phone sizes, and once at desktop size, and uses the menu with
a finger: every tab must open and put the menu away, and nothing may lie over the Menu button. apptest.py
can't see any of this, because it never draws the page. Streamlit's own update once broke the menu while every other
check passed (January 2027).

    py brain/phone_check.py                 on a throwaway copy, with the Streamlit installed here
    py brain/phone_check.py --url <site>    on a site that is already running; only looks, sends nothing

Needs: pip install playwright, and Chrome or Edge on the computer (no browser is downloaded)."""

import argparse
import asyncio
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

REPO = Path(__file__).resolve().parent.parent
SIZES = [(320, 640), (375, 812), (430, 932), (1280, 800)]   # (the last is the wide page, with no menu)
WAKE = "Yes, get this app back up!"     # Streamlit's button when nobody has come for a few days

# Which points of the Menu button a finger can't reach, and what is in the way there.
COVERED = """() => {
  const m = document.querySelector('.rail .menu'), r = m.getBoundingClientRect(), bad = new Set();
  for (let y = r.top + 1; y < r.bottom; y += 4) for (let x = r.left + 1; x < r.right; x += 4) {
    const e = document.elementFromPoint(x, y);
    if (e !== m && !m.contains(e)) bad.add(e?.closest('[data-testid]')?.dataset.testid || e?.tagName || 'off the screen');
  }
  return [...bad];
}"""
STATE = """() => {
  const q = s => document.querySelector(s), list = q('.stTabs [role=tablist]');
  const panel = [...document.querySelectorAll('.stTabs [role=tabpanel]')].find(p => p.offsetParent && p.innerText.trim());
  return {open: q('.rail .menu').getAttribute('aria-expanded') === 'true', list: getComputedStyle(list).display !== 'none',
          tab: [...list.querySelectorAll('[role=tab]')].findIndex(t => t.getAttribute('aria-selected') === 'true'),
          top: q('[data-testid=stMain]').scrollTop, reading: !!document.activeElement?.matches('.destination, .mast h1'), words: panel ? panel.innerText.trim().length : 0};
}"""


async def page_frame(page, patience):
    """The frame that holds the home page: on Streamlit's hosting it sits inside another page."""
    until = time.monotonic() + patience
    while time.monotonic() < until:
        for frame in page.frames:
            try:
                # (the dock names its frame once its script is running, so the menu works from then on)
                if await frame.evaluate("""() => !!document.querySelector('.rail .menu') &&
                        document.querySelectorAll('.stTabs [role=tab]').length > 5 &&
                        !!document.querySelector('iframe[title="The live keep and camera controls"]')"""):
                    return frame
                wake = frame.get_by_role("button", name=WAKE)
                if await wake.count():
                    await wake.first.click(timeout=2000)
            except Exception:   # (a frame that went away while the page was loading)
                pass
        await asyncio.sleep(.5)
    raise RuntimeError("the home page did not appear")


async def settle(frame, wanted, patience=5):
    """The page's state once it is as wanted, or as it is when patience runs out."""
    until = time.monotonic() + patience
    while True:
        now = await frame.evaluate(STATE)
        if wanted(now) or time.monotonic() > until:
            return now
        await asyncio.sleep(.05)


async def look(browser, url, size, patience, ours):
    width, height = size
    phone, wrong = width < 900, []
    context = await browser.new_context(viewport=dict(width=width, height=height), has_touch=phone, is_mobile=phone,
                                        device_scale_factor=1)
    try:
        page = await context.new_page()
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        frame = await page_frame(page, patience)
        if ours:   # the hosting adds its own buttons to this bar, so here it is made as wide as it could ever be
            await frame.add_style_tag(content="[data-testid=stToolbar]{width:100vw!important;max-width:none!important}")
        await asyncio.sleep(1)
        menu, tabs = frame.locator(".rail .menu"), frame.locator(".stTabs [role=tab]")
        names = [" ".join(n.split()) for n in await tabs.all_inner_texts()] if not phone else \
            await frame.evaluate("() => [...document.querySelectorAll('.stTabs [role=tab]')].map(t => t.textContent.trim())")

        async def press(where):
            await (where.tap(timeout=4000) if phone else where.click(timeout=4000))

        async def press_menu(share=.5):
            box = await menu.bounding_box()
            await page.touchscreen.tap(box["x"] + box["width"] / 2, box["y"] + box["height"] * share)

        if phone:
            covered = await frame.evaluate(COVERED)
            if covered:
                wrong.append(f"something lies over the Menu button: {', '.join(covered)}")
            # Its top edge, middle and bottom edge, each to open and then to close. (When covered, only the bottom:
            # a press that lands on the hosting's own buttons can leave for another site.)
            for share in (.94,) if covered else (.06, .5, .94):
                for opening in (True, False):
                    await press_menu(share)
                    if (await settle(frame, lambda s: s["open"] == s["list"] == opening, 2))["list"] != opening:
                        wrong.append(f"Menu pressed {share:.0%} of the way down did not {'open' if opening else 'close'} it")
                        await frame.evaluate("() => document.querySelector('.rail .menu').setAttribute('aria-expanded','false')")
        for i in [*range(1, len(names)), 0]:
            await frame.evaluate("() => { document.querySelector('[data-testid=stMain]').scrollTop = 400 }")
            try:
                if phone:
                    if not (await frame.evaluate(STATE))["open"]:
                        await press_menu(.94)
                        await settle(frame, lambda s: s["list"])
                await press(tabs.nth(i))
            except Exception as problem:
                wrong.append(f"{names[i]}: could not be pressed ({str(problem).splitlines()[0]})")
                continue
            now = await settle(frame, lambda s: s["tab"] == i and s["list"] != phone and s["words"] and s["top"] == 0 and s["reading"], 2)
            if now["tab"] != i:
                wrong.append(f"{names[i]}: did not open")
            if phone and now["list"]:
                wrong.append(f"{names[i]}: the menu stayed in the way")
            if not now["words"]:
                wrong.append(f"{names[i]}: nothing on the page")
            if now["top"]:
                wrong.append(f"{names[i]}: did not start at the top of the page")
            elif not now["reading"]:
                wrong.append(f"{names[i]}: a screen reader was not taken to its heading")
        # By keyboard: to the next tab and in.
        if phone:
            await menu.focus()
            await page.keyboard.press("Enter")
            await settle(frame, lambda s: s["list"])
        else:
            await tabs.nth(0).focus()
        await page.keyboard.press("ArrowDown")
        await page.keyboard.press("Enter")
        now = await settle(frame, lambda s: s["tab"] == 1 and s["list"] != phone and s["reading"], 2)
        if now["tab"] != 1 or now["list"] == phone:
            wrong.append("by keyboard: the next tab did not open" + (" and put the menu away" if phone else ""))
        # The page's own ways to a tab: the name at the top, and the buttons under the keep (the ones there today).
        for way, to in ((".brand", 0), (".read-diary", 2), (".brand", 0), (".read-field", 4), (".brand", 0)):
            button = frame.locator(way).first
            if await button.count():
                await press(button)
                if (await settle(frame, lambda s: s["tab"] == to and s["list"] != phone, 2))["tab"] != to:
                    wrong.append(f"the {way} button did not open {names[to]}")
        return wrong, len(names)
    finally:
        await context.close()


async def try_look(*what):
    """Once more if the page reloaded itself under the check, as the hosting's sometimes does while it starts."""
    try:
        return await look(*what)
    except Exception:
        await asyncio.sleep(3)
        return await look(*what)


async def run(url, patience, ours):
    async with async_playwright() as p:
        for channel in ("chrome", "msedge"):
            try:
                browser = await p.chromium.launch(channel=channel, args=["--disable-3d-apis"])   # (the 3D view has its own checks, and is slow here)
                break
            except Exception as problem:
                missing = problem
        else:
            raise missing
        results = await asyncio.gather(*(try_look(browser, url, s, patience, ours) for s in SIZES), return_exceptions=True)
        version = browser.version
        await browser.close()
    failed = False
    for (width, height), result in zip(SIZES, results):
        wrong, count = ([f"could not be checked: {result}"], 0) if isinstance(result, BaseException) else result
        failed = failed or bool(wrong)
        print(f"{width} x {height}: " + ("FAILED" if wrong else f"ok, {count} tabs"))
        for line in wrong:
            print("   " + line)
    print(f"(browser {version})")
    return failed


def serve(python):
    """The home page on a throwaway copy of the world, with no keys, so it can spend and send nothing."""
    home = Path(tempfile.mkdtemp(prefix="keep-phone-"))
    for part in ("world", "docs", "brain", ".streamlit"):
        shutil.copytree(REPO / part, home / part, ignore=shutil.ignore_patterns("__pycache__", "secrets.toml", "dev"))
    shutil.copy(REPO / "streamlit_app.py", home / "streamlit_app.py")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if not any(w in k.upper() for w in ("KEY", "TOKEN", "SECRET"))}
    env.update(KNIGHT_ROOT=str(home))
    log = open(home / "server.log", "w", encoding="utf-8")
    server = subprocess.Popen([python, "-m", "streamlit", "run", "streamlit_app.py", "--server.port", str(port),
                               "--server.address", "127.0.0.1", "--server.headless", "true", "--browser.gatherUsageStats", "false"],
                              cwd=home, env=env, stdout=log, stderr=subprocess.STDOUT)
    url = f"http://127.0.0.1:{port}/"
    for _ in range(120):
        try:
            urllib.request.urlopen(url + "_stcore/health", timeout=2)
            return server, url, home, log
        except OSError:
            if server.poll() is not None:
                break
            time.sleep(.25)
    server.kill()
    log.close()
    raise SystemExit("the page did not start:\n" + (home / "server.log").read_text(encoding="utf-8")[-2000:])


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ask = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ask.add_argument("--url", help="a site that is already running")
    ask.add_argument("--python", default=sys.executable, help="another Python, to try the page on its Streamlit")
    args = ask.parse_args()
    if args.url:
        failed = asyncio.run(run(args.url, 150, False))
    else:
        version = subprocess.run([args.python, "-c", "import streamlit; print(streamlit.__version__)"], capture_output=True, text=True).stdout.strip()
        print(f"Streamlit {version}")
        server, url, home, log = serve(args.python)
        try:
            failed = asyncio.run(run(url, 60, True))
        finally:
            server.terminate()
            server.wait(10)
            log.close()
            shutil.rmtree(home, ignore_errors=True)
    if failed:
        raise SystemExit("the phone check found something wrong")
    print("all fine")


if __name__ == "__main__":
    main()
