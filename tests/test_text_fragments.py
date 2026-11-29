"""Live page links (#34): the text fragment the citation panel builds from our saved page must match on the
page itself. Each saved fixture page is opened in Chromium at the link, and Chromium's own text fragment
support must scroll to the quote, not to an earlier look-alike and not to nowhere.

The fragment code is the frontend's (`web/src/citation.ts`), run in the browser as it is in the panel."""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest
from playwright.sync_api import Page, Route
from playwright.sync_api import TimeoutError as PlaywrightTimeout

from pricing_agent.pages import html_to_markdown
from tests.conftest import PRICING_HTML, PRICING_QUOTE, PRICING_URL

WEB = Path(__file__).resolve().parents[1] / "web"

# Every block, table cells too, is put far below the one before, so a match in the wrong block leaves the
# quote's block out of view. Chromium scrolls the start of the match to the middle of the window.
SPREAD = (
    "<style>h1,h2,h3,p,li,td,th{padding-bottom:1600px!important}table,tbody,tr,td,th{display:block}"
    "body{padding-top:2400px}</style>"
)

# (saved page, with id="quote" on the block where the quote starts; the quote as the model wrote it)
CASES = [
    (PRICING_HTML.replace("<p>", '<p id="quote">'), PRICING_QUOTE),
    (
        "<p>Compare Basic and Pro</p><h2>Basic</h2><p>$49 per seat</p>"
        '<h2 id="quote">Pro</h2><p>$49 per seat</p>',
        "Pro $49 per seat",
    ),
    (
        '<h2>Basic</h2><ul><li>$19 per seat</li></ul><h2>Pro</h2><ul><li id="quote">$49 per seat</li></ul>',
        "$49 per seat",
    ),
    (
        "<table><tr><th>Plan</th><th>Monthly</th><th>Yearly</th></tr>"
        "<tr><td>Team plans</td><td>from $99</td><td>from $950</td></tr>"
        '<tr><td id="quote">Team</td><td>$99</td><td>$950</td></tr></table>',
        "Team | $99 | $950",
    ),
    (
        '<p id="quote">Teams &amp; agencies — <strong>$29/mo</strong>, billed annually</p>',
        "Teams & agencies - $29/mo, billed annually",
    ),
    (
        '<h3>Growth</h3><p id="quote">“Unlimited” conversations, then $0.99 per resolution</p>',
        '"Unlimited" conversations, then $0.99 per resolution',
    ),
    (
        '<p id="quote">Pro is billed per seat. Every Pro seat includes 250 conversations a month, '
        + "with fair use. " * 30
        + "Extra conversations cost $0.10 each.</p>",
        "Every Pro seat includes 250 conversations a month, " + "with fair use. " * 30 + "Extra",
    ),
]


@pytest.fixture(scope="module")
def fragment_code() -> str:
    """`web/src/citation.ts` as plain JavaScript, compiled with the frontend's own TypeScript."""
    node = shutil.which("node")
    if node is None or not (WEB / "node_modules" / "typescript").exists():
        pytest.fail("Install the frontend first (npm ci in web/); the check command needs it.")
    compile_ts = (
        "const ts = require('typescript'); const fs = require('fs');"
        "const out = ts.transpileModule(fs.readFileSync('src/citation.ts', 'utf8'),"
        " {compilerOptions: {target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext}});"
        "process.stdout.write(out.outputText)"
    )
    js = subprocess.run(
        [node, "--input-type=commonjs", "-e", compile_ts], cwd=WEB, capture_output=True, check=True
    ).stdout.decode("utf-8")
    # A classic script, so its top-level functions are globals the test can call.
    return re.sub(r"^export (?:\{\};)?", "", js, flags=re.MULTILINE)


@pytest.mark.parametrize(("html", "quote"), CASES, ids=range(len(CASES)))
def test_each_fragment_built_from_the_saved_page_matches_on_the_page_in_chromium(
    page: Page, fragment_code: str, html: str, quote: str
) -> None:
    def serve(route: Route) -> None:
        route.fulfill(status=200, content_type="text/html; charset=utf-8", body=f"{SPREAD}{html}")

    page.route(f"{PRICING_URL}*", serve)
    page.goto(PRICING_URL)
    page.add_script_tag(content=fragment_code)
    saved = html_to_markdown(html)
    link = page.evaluate("([q, saved]) => liveQuoteUrl(location.href, q, saved)", [quote, saved])
    assert ":~:text=" in link

    page.goto("about:blank")
    page.goto(link)
    try:
        page.wait_for_function("scrollY > 0", timeout=5_000)  # Chromium found the fragment and scrolled
    except PlaywrightTimeout:
        pytest.fail(f"{link} matched nothing on the page")
    in_view = page.evaluate(
        """() => {
            const r = document.getElementById("quote").getClientRects()[0];
            return r.top >= 0 && r.top < innerHeight;
        }"""
    )
    assert in_view, f"{link} scrolled somewhere else on the page"
