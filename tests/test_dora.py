import asyncio
import csv
import io
import os

from playwright.async_api import async_playwright

from studio.dora import SOURCE, classify, github, scan
from studio.model import Config, export


def test_filter():
    assert classify("AI trading agent did three swaps") == (False, False)
    assert classify("AI agent wallet with on-chain spending limits") == (True, False)
    assert classify("Agent payments checked against agent identity") == (True, True)
    assert classify("DID for autonomous AI agents") == (False, True)
    assert classify("Identity verification for human voters") == (False, False)
    assert (
        github(
            [
                "https://github.com/acme/repo/tree/main",
                "https://github.com/acme/repo.git",
                "https://github.com/acme",
                "https://github.com.evil.com/foo/bar",
            ]
        )
        == "https://github.com/acme/repo"
    )


def test_all_builds(tmp_path):
    async def test():
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                executable_path=os.environ.get("CHROMIUM_PATH")
            )
            context = await browser.new_context()
            page = await context.new_page()
            cards = "".join(
                f'<a href="/build/{i}">Travel guide {i}</a>' for i in range(1, 162)
            )
            html = (
                """<section><a href='/build/123456'>Live Activity</a></section><button onclick="this.innerText='All Builds 162';document.querySelector('main').hidden=false;document.querySelector('aside').remove()">All Builds</button>
            <aside><a href="/build/999">Winning only</a></aside>
            <main hidden>"""
                + cards
                + """<button onclick="this.nextElementSibling.hidden=false;this.remove()"> View More ⬇ <span hidden>extra accessibility text</span></button><div hidden><a href="/build/162">AI Agent Payment</a><a href="/build/162">duplicate</a></div><button hidden>View More</button></main>"""
            )

            async def serve(route):
                await route.fulfill(
                    content_type="text/html",
                    body=html
                    if route.request.url == SOURCE
                    else '<main>Agent payment for autonomous agents with spending limits and verified identity<a href="https://github.com/demo/pay">GitHub</a></main>',
                )

            await page.context.route("**/*", serve)
            await page.goto(SOURCE)
            events = []

            async def verify(*args):
                pass

            await scan(
                page,
                Config(url=SOURCE, all_builds=True),
                lambda **x: events.append(x),
                verify,
                tmp_path,
            )
            assert events[0]["scanned"] == 161
            assert events[1]["scanned"] == 162
            rows = [r for event in events for r in event.get("rows", [])]
            assert len(rows) == 1
            assert rows[0]["github"] == "https://github.com/demo/pay"
            assert (
                list(
                    csv.DictReader(io.StringIO(export(rows, "csv").decode("utf-8-sig")))
                )
                == rows
            )
            await browser.close()

    asyncio.run(test())


def test_cache_only(tmp_path, monkeypatch):
    import json

    import pytest

    from studio.dora import database
    from studio.worker import crawl

    monkeypatch.chdir(tmp_path)
    cfg = Config(url=SOURCE, all_builds=True, cache_only=True, browser="chrome")
    events = []

    def run():
        asyncio.run(crawl(cfg, lambda **msg: events.append(msg)))

    with pytest.raises(ValueError, match="Chưa có dữ liệu"):
        run()
    folder = tmp_path / "storage/dorahacks"
    assert not folder.exists()
    db = database(folder)
    extra = json.dumps(
        {
            "description": "",
            "github": "https://github.com/foo/bar",
            "detail_status": "found",
        }
    )
    for i, title in enumerate(["Agent identity", "Agent payment", "Travel"]):
        card = {"id": str(i), "title": title, "text": title, "url": f"{SOURCE}/{i}"}
        db.execute(
            "insert into builds values (?,?,?)",
            (str(i), json.dumps(card), extra if not i else None),
        )
    db.commit()
    db.close()
    run()
    assert events[-1]["scanned"] == 3 and events[-1]["pages"] == 0
    assert {r["github_status"] for r in events[-1]["rows"]} == {"found", "not_cached"}
    cfg.keywords = ["identity"]
    run()
    assert [r["github"] for r in events[-1]["rows"]] == ["https://github.com/foo/bar"]
