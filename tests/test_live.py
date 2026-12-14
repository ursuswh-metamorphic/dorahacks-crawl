"""Optional end-to-end test against a running server and public practice site."""

import csv
import json
import os

import pytest
from playwright.sync_api import sync_playwright


@pytest.mark.skipif(
    not os.getenv("CRAWLKIT_LIVE"), reason="Set CRAWLKIT_LIVE=1 to use the public demo."
)
def test_sample_and_downloads(tmp_path):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        page = browser.new_page()
        page.goto("http://127.0.0.1:3000/")
        page.click("#sample")
        page.click("#run")
        page.wait_for_selector(".status.done,.status.error", timeout=90000)
        assert page.locator(".status.done").count(), page.inner_text("#message")
        assert page.inner_text("#scannedPages") == "2"
        for fmt in ("csv", "json"):
            with page.expect_download() as event:
                page.click("#" + fmt)
            event.value.save_as(tmp_path / fmt)
        data = json.loads((tmp_path / "json").read_text(encoding="utf-8"))
        with (tmp_path / "csv").open(encoding="utf-8-sig", newline="") as f:
            assert list(csv.DictReader(f)) == data
        assert data and all("life" in item["text"].lower() for item in data)
        page.click("tbody button")
        assert page.locator("#detail").is_visible()
        page.reload()
        page.wait_for_selector("tbody button")
        assert int(page.inner_text("#matched")) == len(data)
        browser.close()
