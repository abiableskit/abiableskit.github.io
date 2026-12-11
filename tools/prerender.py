"""Write the numbers that pages fill in with JavaScript straight into their HTML.

Project pages hold their figures in data.json and fill <span data-fig="..."> elements when the page loads. Anything
that reads the page without running JavaScript (search engines, link previews, AI screening tools, some screen
readers) would see "–". This script opens each page in a headless browser, reads every filled figure, and writes it
into the HTML source, so the page reads correctly with or without JavaScript. The scripts still run and refresh them.

    python tools/prerender.py            # all pages
    python tools/prerender.py --check    # fail if any page's HTML is out of date (for CI)
"""
from __future__ import annotations

import asyncio
import functools
import http.server
import re
import sys
import threading
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["", "work", "economy-monitor", "botswana-food-imports", "botswana-open-stats", "bw-sa-corridor", "botswana-unemployment", "loan-book", "fleet-dashboard", "route-optimiser"]
TAG = re.compile(r'(<(\w+)\b[^>]*\bdata-fig="[^"]*"[^>]*>)([^<]*)(</\2>)')
# Outputs of the interactive controls, filled for their default setting: any element with an id that is a bare dash.
# Once written, they carry data-pre so later runs can find and refresh them.
IDTAG = re.compile(r'(<(\w+)\b[^>]*\bid="([^"]+)"[^>]*>)–(</\2>)|(<(\w+)\b[^>]*\bid="([^"]+)"[^>]*\bdata-pre\b[^>]*>)[^<]*(</\6>)')


def serve() -> int:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


async def rendered_values(port: int) -> dict[str, tuple[list[str], dict[str, str], dict[str, str]]]:
    out = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page()
        for name in PAGES:
            ids = IDTAG_IDS(name)
            await page.goto(f"http://127.0.0.1:{port}/{name}/" if name else f"http://127.0.0.1:{port}/")
            await page.wait_for_function(
                "[...document.querySelectorAll('[data-fig]')].every(n => n.textContent.trim() !== '–')", timeout=15000)
            await page.wait_for_timeout(1500)  # let the interactive controls draw their default state
            figs = await page.eval_on_selector_all("[data-fig]", "ns => ns.map(n => n.textContent)")
            byid = await page.evaluate(
                "ids => Object.fromEntries(ids.map(i => [i, document.getElementById(i)])"
                ".filter(([i, n]) => n && n.textContent.trim() !== '–').map(([i, n]) => [i, n.textContent]))", ids)
            blocks = await page.evaluate(
                "() => Object.fromEntries([...document.querySelectorAll('[data-prerender]')].map(n => [n.id, n.innerHTML]))")
            out[name] = (figs, byid, blocks)
        await browser.close()
    return out


def page_path(name: str) -> Path:
    return ROOT / name / "index.html" if name else ROOT / "index.html"


def IDTAG_IDS(name: str) -> list[str]:
    return [m.group(3) or m.group(7) for m in IDTAG.finditer(page_path(name).read_text())]


def rewrite(html: str, values: list[str], byid: dict[str, str] | None = None) -> str:
    matches = list(TAG.finditer(html))
    if len(matches) != len(values):
        raise SystemExit(f"{len(matches)} data-fig elements in the source but {len(values)} in the page")
    it = iter(values)
    html = TAG.sub(lambda m: m.group(1) + next(it).replace("<", "&lt;") + m.group(4), html)
    for i, text in (byid or {}).items():
        esc = text.replace("<", "&lt;")
        pat = re.compile(r'<(\w+)\b([^>]*\bid="' + re.escape(i) + r'"[^>]*)>([^<]*)</\1>')
        def fix(m):
            attrs = m.group(2) if "data-pre" in m.group(2) else m.group(2) + " data-pre"
            return f"<{m.group(1)}{attrs}>{esc}</{m.group(1)}>"
        html = pat.sub(fix, html, count=1)
    return html


def main() -> None:
    check = "--check" in sys.argv
    values = asyncio.run(rendered_values(serve()))
    stale = []
    for name, (vals, byid, blocks) in values.items():
        path = page_path(name)
        old = path.read_text()
        new = rewrite(old, vals, byid)
        for i, inner in blocks.items():
            # Whole blocks the scripts build (lists, tiles), kept between <!--pre:id--> markers.
            new = re.sub(r"<!--pre:" + re.escape(i) + r"-->.*?<!--/pre:" + re.escape(i) + r"-->",
                         lambda m: f"<!--pre:{i}-->{inner}<!--/pre:{i}-->", new, flags=re.S)
        if new != old:
            stale.append(name)
            if not check:
                path.write_text(new)
        print(f"{name or 'home'}: {len(vals)} figures, {len(byid)} control outputs, {len(blocks)} blocks{' (updated)' if new != old and not check else ''}")
    if check and stale:
        raise SystemExit(f"out of date: {', '.join(stale)}")


if __name__ == "__main__":
    main()
