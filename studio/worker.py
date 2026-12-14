"""Run one isolated Crawlee job. Emit progress as newline-delimited JSON."""

import asyncio
import ipaddress
import json
import os
import socket
import sys
from datetime import timedelta
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from crawlee import ConcurrencySettings
from crawlee.crawlers import PlaywrightCrawler
from crawlee.storage_clients import MemoryStorageClient
from playwright.async_api import Error as BrowserError

from .model import Config, matches
from .optimizer import SAMPLE, optimize
from .setup_ai import ROOT

EXTRACT = Path(__file__).with_name("extract.js").read_text(encoding="utf-8")
NEXT = 'a[rel~="next"], li.next a, a.next, button.next, [aria-label="Next"], [aria-label="Next page"]'
LIMIT = 2000


def emit(**data):
    print(json.dumps(data, ensure_ascii=False), flush=True)


async def public_url(url):
    try:
        u = urlsplit(url)
        if (
            u.scheme not in {"http", "https"}
            or not u.hostname
            or u.username
            or u.password
            or u.port not in {80, 443, None}
            or "%" in u.hostname
        ):
            return False
        addresses = await asyncio.get_running_loop().getaddrinfo(
            u.hostname, u.port, type=socket.SOCK_STREAM
        )
        ips = [ipaddress.ip_address(addr[4][0]) for addr in addresses]
        return bool(ips) and all(ip.is_global and not ip.is_multicast for ip in ips)
    except (OSError, ValueError):
        return False


async def verification(page, cfg, notify, status=200):
    """Observe page state only. Never interact with a human verification widget."""

    async def challenge():
        title = (await page.title()).casefold()
        if "access denied" in title:
            raise ValueError("Trang từ chối truy cập.")
        return (
            any(
                term in title
                for term in (
                    "human verification",
                    "confirm you are human",
                    "verify you are human",
                    "just a moment",
                    "captcha",
                    "security check",
                )
            )
            or await page.locator(
                'iframe[title*="captcha" i], #amzn-captcha-verify-button'
            ).first.is_visible()
        )

    if not await challenge():
        if status >= 400:
            raise ValueError(f"Trang trả về HTTP {status}. Đã dừng.")
        return
    if cfg.browser == "hidden":
        raise ValueError(
            "Trang cần xác minh. Chọn Chrome hoặc Chromium có cửa sổ trên máy của bạn."
        )
    host = urlsplit(page.url).hostname
    notify(
        phase="verification",
        note="Hãy tự xác minh trong cửa sổ trình duyệt đang mở. Giữ nguyên tab, CrawlKit sẽ tiếp tục khi danh sách hiện ra.",
    )
    minutes = 60 if cfg.all_builds else 5
    for _ in range(minutes * 60):
        await page.wait_for_timeout(1000)
        if page.is_closed():
            raise ValueError("Cửa sổ xác minh đã đóng.")
        try:
            if urlsplit(page.url).hostname != host:
                raise ValueError("Đã rời tên miền đang xác minh.")
            if not await challenge() and await page.title():
                await page.wait_for_timeout(900)
                if not await challenge() and urlsplit(page.url).hostname == host:
                    notify(phase="running", note="")
                    return
        except BrowserError:
            if page.is_closed():
                raise ValueError("Cửa sổ xác minh đã đóng.") from None
    raise ValueError(f"Hết {minutes} phút chờ xác minh. Chưa thể đọc trang.")


async def crawl(cfg: Config, notify=emit):
    from importlib.util import find_spec

    if cfg.github_builds:
        from .github_builds import discover

        await discover(notify)
        return

    if cfg.cache_only:
        from .dora import read_cache

        read_cache(cfg, notify)
        return

    if (
        cfg.goal
        and not cfg.all_builds
        and (
            not all(find_spec(m) for m in ("numpy", "onnxruntime", "tokenizers"))
            or not all(
                (ROOT / f).is_file() for f in ("tokenizer.json", "model_quantized.onnx")
            )
        )
    ):
        raise ValueError(
            "Cần cài AI cục bộ theo hướng dẫn README trước khi nhập mục tiêu."
        )
    if (
        cfg.browser != "hidden"
        and sys.platform.startswith("linux")
        and not (os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY"))
    ):
        raise ValueError(
            "Máy chủ không có màn hình. Hãy chạy CrawlKit trên máy cá nhân để mở cửa sổ."
        )
    sample = []
    eligible = cfg.model_copy(update={"keywords": []})
    start = str(cfg.url)
    if not await public_url(start):
        raise ValueError(
            "Không xác định được địa chỉ web công khai. Kiểm tra tên miền và kết nối."
        )
    exe = os.getenv("CHROMIUM_PATH")
    crawler = PlaywrightCrawler(
        storage_client=MemoryStorageClient(),
        headless=cfg.browser == "hidden",
        browser_launch_options={"channel": "chrome"}
        if cfg.browser == "chrome"
        else ({"executable_path": exe} if exe else {}),
        ignore_http_error_status_codes=[403, 405, 503],
        browser_new_context_options={
            "service_workers": "block",
            "accept_downloads": False,
        },
        fingerprint_generator=None,
        use_session_pool=False,
        retry_on_blocked=False,
        use_incognito_pages=cfg.browser == "hidden",
        respect_robots_txt_file=True,
        max_request_retries=0,
        max_requests_per_crawl=cfg.pages,
        concurrency_settings=ConcurrencySettings(max_concurrency=1),
        navigation_timeout=timedelta(seconds=35),
        request_handler_timeout=timedelta(
            seconds=86400 * 7 if cfg.all_builds else cfg.pages * 22 + 350
        ),
        goto_options={"wait_until": "domcontentloaded"},
        configure_logging=False,
    )
    seen = set()
    visited = set()
    prepared = set()
    pages = 0
    kept = 0
    errors = []
    params = cfg.model_dump(include={"mode", "item", "title", "text", "link"})

    @crawler.pre_navigation_hook
    async def prepare(ctx):
        async def guard(route):
            req = route.request
            if req.resource_type in {"media", "font"} or not await public_url(req.url):
                return await route.abort()
            if req.is_navigation_request() and req.method != "GET":
                return await route.abort()
            await route.continue_()

        if ctx.page.context in prepared:
            return
        prepared.add(ctx.page.context)
        await ctx.page.context.route("**/*", guard)
        await ctx.page.context.route_web_socket("**/*", lambda ws: ws.close())

    @crawler.failed_request_handler
    async def failed(ctx, error):
        errors.append(
            "Không tải được trang. Kiểm tra URL, kết nối, quyền truy cập và Chromium."
        )

    @crawler.router.default_handler
    async def process(ctx):
        nonlocal pages, kept
        page = ctx.page
        domain = urlsplit(page.url).hostname
        visited.add(page.url)
        try:
            await page.wait_for_timeout(800)
            await verification(page, cfg, notify, ctx.response.status)
            if cfg.all_builds:
                from .dora import scan

                async def check(tab, status=200):
                    await verification(tab, cfg, notify, status)

                pages = await scan(page, cfg, notify, check)
                return
            if cfg.mode != "custom":
                try:
                    await page.wait_for_load_state("networkidle", timeout=2500)
                except BrowserError:
                    # Long polling can keep a fully rendered page busy.
                    pass
            if cfg.mode == "custom":
                await page.locator("css=" + cfg.item).first.wait_for(
                    state="attached", timeout=8000
                )
            while pages < cfg.pages:
                if urlsplit(page.url).hostname != domain:
                    raise ValueError(
                        "Đã dừng vì liên kết phân trang chuyển sang tên miền khác."
                    )
                await verification(page, cfg, notify)
                rows = await page.evaluate(EXTRACT, params)
                if not rows:
                    raise ValueError(
                        "Không tìm thấy mục nào. Kiểm tra chế độ và CSS selector."
                    )
                fresh = []
                for row in rows:
                    key = (
                        row["url"]
                        if cfg.mode == "links"
                        else (row["title"], row["text"], row["url"])
                    )
                    if key in seen:
                        continue
                    seen.add(key)
                    if cfg.goal:
                        if matches(row, eligible):
                            sample.append(row)
                        if len(sample) >= SAMPLE:
                            break
                    elif matches(row, cfg):
                        fresh.append(row)
                        kept += 1
                    if kept >= LIMIT:
                        break
                pages += 1
                notify(pages=pages, scanned=len(seen), rows=fresh)
                if len(sample) >= SAMPLE:
                    return
                if kept >= LIMIT:
                    notify(note="Đã đạt giới hạn 2.000 kết quả.")
                    return
                if pages >= cfg.pages:
                    return
                await asyncio.sleep(cfg.delay)
                if cfg.pagination == "scroll":
                    await page.evaluate(
                        "window.scrollTo(0, document.documentElement.scrollHeight)"
                    )
                else:
                    button = page.locator("css=" + (cfg.next_selector or NEXT)).first
                    if not await button.is_visible() or not await button.is_enabled():
                        if cfg.next_selector and pages == 1:
                            notify(
                                note="Không tìm thấy nút trang sau đang bật. Kiểm tra selector."
                            )
                        return
                    href = await button.get_attribute("href")
                    if href and not href.startswith(("#", "javascript:")):
                        target = urljoin(page.url, href)
                        if target in visited:
                            return
                        if urlsplit(target).hostname != domain or not await public_url(
                            target
                        ):
                            raise ValueError(
                                "Liên kết trang sau nằm ngoài phạm vi thu thập."
                            )
                        await ctx.add_requests([target])
                        return
                    await button.click(timeout=5000)
                for _ in range(12):
                    await page.wait_for_timeout(500)
                    await verification(page, cfg, notify)
                    changed = await page.evaluate(EXTRACT, params)
                    if changed and changed != rows:
                        await page.wait_for_timeout(400)
                        break
                else:
                    notify(note="Đã dừng vì danh sách không thay đổi.")
                    return
        except BrowserError:
            errors.append(
                "Không đọc được trang. Kiểm tra selector CSS và thời gian tải."
            )
        except ValueError as exc:
            errors.append(str(exc))

    await crawler.run([start])
    if errors:
        raise ValueError(errors[0])
    if not pages:
        raise ValueError("Trang bị bỏ qua. Kiểm tra robots.txt và quyền truy cập.")

    if cfg.goal and not cfg.all_builds:
        notify(phase="analyzing", note="Đang so sánh các bộ lọc trên mẫu đã đọc…")
        results, report = optimize(cfg, sample)
        notify(
            phase="running",
            pages=pages,
            scanned=len(seen),
            rows=results,
            report=report,
            note=report.get("reason", ""),
        )


if __name__ == "__main__":
    try:
        asyncio.run(crawl(Config.model_validate_json(sys.stdin.buffer.readline())))
    except ValueError as exc:
        emit(error=str(exc))
    except Exception:
        import logging

        logging.getLogger(__name__).exception("Crawl failed")
        emit(
            error="Không khởi động được crawler. Kiểm tra cài đặt Playwright và Chromium."
        )
