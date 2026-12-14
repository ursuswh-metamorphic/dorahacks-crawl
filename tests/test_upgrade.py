import asyncio
import os

import pytest
from playwright.async_api import async_playwright

from studio.model import Config
from studio.optimizer import optimize
from studio.setup_ai import ROOT
from studio.worker import verification

URL = "https://example.org/"


def record(name):
    return {"title": name, "text": name, "url": URL, "source": URL}


def test_trials():
    cfg = Config(url=URL, goal="agent payment", exclude=["forbidden"])
    rows = [
        record(name)
        for name in ["agent payment", "agent wallet", "recipe", "forbidden agent"]
    ]
    results, report = optimize(cfg, rows, lambda goal, items: [0.8, 0.6, 0.1])
    assert results == rows[:2]
    assert report["size"] == 3 and report["tested"] >= 1
    assert report["trials"][0]["score"] == 100
    assert optimize(cfg, [], None)[0] == []
    assert optimize(cfg, rows, lambda g, r: [0.1] * 3)[0] == []


@pytest.mark.skipif(
    not (ROOT / "model_quantized.onnx").exists(), reason="Optional AI model"
)
def test_multilingual():
    pytest.importorskip("onnxruntime")
    cfg = Config(url=URL, goal="Dự án giúp AI agent thanh toán hoặc xác minh danh tính")
    results, _report = optimize(
        cfg,
        [
            record(t)
            for t in [
                "Agent identity for AI agents",
                "AI agent payment system",
                "Cooking recipes",
            ]
        ],
    )
    assert len(results) == 2 and all("Cooking" not in row["title"] for row in results)


def test_wait_for_human():
    async def run():
        async with async_playwright() as p:
            b = await p.chromium.launch(
                headless=not bool(os.getenv("TEST_HEADED")),
                executable_path=os.getenv("CHROMIUM_PATH"),
            )
            page = await b.new_page()
            await page.set_content("<title>Human verification</title><p>Local test</p>")
            with pytest.raises(ValueError, match="xác minh"):
                await verification(page, Config(url=URL), print, 405)
            events = []

            async def simulate_user():
                await asyncio.sleep(0.5)
                await page.set_content(
                    "<title>Results</title><article>Page loaded</article>"
                )

            await asyncio.gather(
                verification(
                    page,
                    Config(url=URL, browser="chromium"),
                    lambda **e: events.append(e),
                    405,
                ),
                simulate_user(),
            )
            assert [e["phase"] for e in events] == ["verification", "running"]
            assert await page.inner_text("article") == "Page loaded"
            with pytest.raises(ValueError, match="HTTP 403"):
                await verification(page, Config(url=URL), print, 403)
            await b.close()

    asyncio.run(run())
