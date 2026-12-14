"""Offline browser checks. Install Chromium with playwright install chromium first."""

import os

import pytest
from playwright.sync_api import sync_playwright

from studio.worker import EXTRACT

HTML = """
<base href="https://example.org/">
<main>
<article><h2>Title</h2><p>Content</p><a href="/first">X</a></article>
<article><h2>Second</h2><p>Other</p><a href="/next">Y</a></article>
<article hidden><p>Invisible</p></article>
<a href="javascript:void(0)">Ignored</a>
</main>
"""


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        tab = b.new_page()
        tab.set_content(HTML)
        yield tab
        b.close()


def test_auto(page):
    rows = page.evaluate(EXTRACT, {"mode": "auto"})
    assert [row["title"] for row in rows] == ["Title", "Second"]


def test_links(page):
    rows = page.evaluate(EXTRACT, {"mode": "links"})
    assert [row["url"] for row in rows] == [
        "https://example.org/first",
        "https://example.org/next",
    ]


def test_selectors(page):
    rows = page.evaluate(
        EXTRACT,
        {"mode": "custom", "item": "article", "title": "h2", "text": "p", "link": "a"},
    )
    assert len(rows) == 2
    assert rows[0] == {
        "title": "Title",
        "text": "Content",
        "url": "https://example.org/first",
        "source": "about:blank",
    }
