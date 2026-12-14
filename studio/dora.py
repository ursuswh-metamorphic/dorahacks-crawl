"""DoraHacks All Builds. Read public cards in batches and retain a local checkpoint."""

import asyncio
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError

from .model import export, norm

SOURCE = "https://dorahacks.io/build"
CARDS = r"""() => {
const links = [...document.querySelectorAll('a[href*="/build/"], a[href*="/buidl/"]')];
return links.flatMap(a=>{
 const u=new URL(a.href,document.baseURI);
 const m=u.pathname.match(/^\/(?:build|buidl)\/(\d+)\/?$/);
 if(!m||u.origin!=='https://dorahacks.io'||!a.getClientRects().length||a.closest('nav,footer,header'))return [];
 const text=a.innerText.trim();
 const heading=a.querySelector('h1,h2,h3,h4,h5,[class*="title"],[class*="name"]');
 return text ? [{id:m[1],title:heading?.innerText?.trim()||text.split('\n')[0],text,url:u.origin+u.pathname}] : [];
});
}"""
AGENT = r"\b(?:ai[- ]?agents?|agents?|agentic|autonomous (?:ai|bots?)|machine.to.machine|a2a|mcp|llms?)\b|智能体|tác nhân"
PAY = r"\b(?:pay(?:s|ing|ments?)?|micropayments?|nanopayments?|spend(?:s|ing)?|payouts?|checkout|invoic(?:es?|ing)|escrow|remittance|money transfer|settle(?:s|ment|ments)?|x402|ap2|mpp)\b|支付|thanh toán"
IDENTITY = r"\b(?:identit(?:y|ies)|identifiers?|identification|credentials?|attestations?|passports?|authentication|authenticates?|kya|dids|erc[- ]?8004|proof of personhood|agent id|agent registry|verifiable reputation)\b|身份|định danh"


def classify(text):
    s = norm(text)
    agent = re.search(AGENT, s)
    payment = bool(
        re.search(r"\bx402\b|agentpay|agent payments?|agentic commerce", s)
        or (agent and re.search(PAY, s))
    )
    identity = bool(
        re.search(r"\berc[- ]?8004\b|agentid|agent identity", s)
        or (agent and re.search(IDENTITY, s))
    )
    if agent and re.search(r"\bDID(?:s)?\b", text):
        identity = True
    return payment, identity


def candidate(text):
    return any(classify(text)) or bool(
        re.search(AGENT, norm(text))
        and re.search(
            r"wallet|commerce|reputation|trust|delegat|authoriz|verif|transaction",
            norm(text),
        )
    )


def github(values):
    urls = set()
    for v in values:
        try:
            u = urlsplit(v.rstrip(".,;)"))
        except ValueError:
            continue
        if u.hostname not in {"github.com", "www.github.com"} or u.scheme not in {
            "http",
            "https",
        }:
            continue
        parts = u.path.strip("/").split("/")
        if len(parts) < 2 or parts[0].lower() in {
            "orgs",
            "users",
            "topics",
            "settings",
            "features",
            "marketplace",
            "collections",
            "sponsors",
            "search",
            "login",
            "apps",
            "about",
            "enterprise",
            "security",
            "site",
            "resources",
        }:
            continue
        owner, repo = parts[:2]
        repo = repo.removesuffix(".git")
        if re.fullmatch(r"[a-zA-Z0-9-]+", owner) and re.fullmatch(
            r"[a-zA-Z0-9_.-]+", repo
        ):
            urls.add(f"https://github.com/{owner}/{repo}")
    return " | ".join(sorted(urls))


def database(folder):
    folder.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "builds.sqlite")
    db.execute(
        "CREATE TABLE IF NOT EXISTS builds(id TEXT PRIMARY KEY,card TEXT,detail TEXT)"
    )
    return db


async def read_detail(page, card, verify):
    result = {"github": "", "detail_status": "unavailable", "description": ""}
    try:
        res = await page.goto(card["url"], wait_until="domcontentloaded", timeout=45000)
        await page.wait_for_timeout(1200)
        if res and res.status in (404, 410):
            return result
        await verify(page, res.status if res else 200)
        if urlsplit(page.url).hostname != "dorahacks.io":
            return result
        try:
            await page.wait_for_load_state("networkidle", timeout=4000)
        except BrowserError:
            pass
        data = await page.evaluate("""() => {
        const root=document.querySelector('main')||document.body;
        const links=[...root.querySelectorAll('a[href]')].filter(a=>!a.closest('footer,nav,header')).map(a=>a.href);
        return {links,body:root.innerText};
        }""")
        body = re.split(
            r"\n(?:Similar Builds|Related Builds|Other Builds|Recommended Builds|FOLLOW US)\b",
            data["body"],
            flags=re.IGNORECASE,
        )[0]
        if len(body.strip()) < 50:
            return result
        repos = github(
            data["links"] + re.findall(r"https?://github\.com/[\w.-]+/[\w.-]+", body)
        )
        result.update(
            github=repos,
            detail_status="found" if repos else "not_listed",
            description=body[:18000],
        )
    except BrowserError:
        pass
    return result


def record(card, extra):
    text = card["text"]
    detail = extra["description"]
    # Require an agent context and a specific capability close to one another.
    parts = [text] + [
        detail[max(0, m.start() - 160) : m.end() + 160]
        for m in re.finditer(AGENT, detail, re.IGNORECASE)
    ]
    groups = [classify(piece) for piece in parts]
    pay, identity = map(any, zip(*groups))
    return {
        "title": card["title"],
        "text": text,
        "url": card["url"],
        "source": SOURCE,
        "agent_payment": str(int(pay)),
        "agent_identity": str(int(identity)),
        "github": extra["github"],
        "github_status": extra["detail_status"],
        "evidence": next((norm(t)[:550] for t, g in zip(parts, groups) if any(g)), ""),
    }


async def scan(page, cfg, notify, verify, folder=Path("storage/dorahacks")):
    db = database(folder)
    rounds = 0
    seen = set()
    found = []
    detail = None
    try:
        tab = page.get_by_text(
            re.compile(r"^All Builds(?:\s+[\d,]+)?$", re.IGNORECASE)
        ).first
        await tab.wait_for(state="visible", timeout=45000)
        prior = await page.evaluate(CARDS)
        await tab.click(timeout=15000)
        await page.wait_for_timeout(3000)
        await verify(page)
        if urlsplit(page.url).hostname != "dorahacks.io":
            raise ValueError("Sai miền All Builds.")
        await page.locator('a[href*="/build/"], a[href*="/buidl/"]').first.wait_for(
            state="attached", timeout=45000
        )
        await page.wait_for_timeout(1800)
        if prior and prior == await page.evaluate(CARDS):
            await page.wait_for_timeout(5000)
            if prior == await page.evaluate(CARDS):
                raise ValueError(
                    "Chưa xác nhận được chuyển từ Winning Builds sang All Builds."
                )
        label = await tab.inner_text()
        total = re.search(r"[\d,]+", label)
        expected = int(total[0].replace(",", "")) if total else None
        more = page.get_by_text(
            re.compile(r"^(View More|Load More|Show More)\s*[↓↧]?$", re.IGNORECASE)
        ).last
        unchanged = 0
        while True:
            await verify(page)
            cards = await page.evaluate(CARDS)
            batch = {}
            for card in cards:
                key = card["id"]
                if key in seen:
                    continue
                if key not in batch or len(card["text"]) > len(batch[key]["text"]):
                    batch[key] = card
            if not batch:
                unchanged += 1
                if unchanged >= 5:
                    raise ValueError(
                        "Danh sách không tăng. Chưa xác nhận hết All Builds."
                    )
                await page.wait_for_timeout(3000)
                continue
            unchanged = 0
            rounds += 1
            seen.update(batch)
            with db:
                for key, card in batch.items():
                    db.execute(
                        "INSERT INTO builds(id,card) VALUES (?,?) ON CONFLICT(id) DO UPDATE SET card=excluded.card",
                        (key, json.dumps(card, ensure_ascii=False)),
                    )
            pending = [c for c in batch.values() if candidate(c["text"])]
            note = f"All Builds · {len(seen)}/{expected or '?'} · {len(pending)} ứng viên mới"
            notify(pages=rounds, scanned=len(seen), rows=[], note=note)
            for card in pending:
                raw = db.execute(
                    "SELECT detail FROM builds WHERE id=?", (card["id"],)
                ).fetchone()[0]
                if raw:
                    extra = json.loads(raw)
                else:
                    if detail is None or detail.is_closed():
                        detail = await page.context.new_page()
                    await asyncio.sleep(cfg.delay)
                    extra = await read_detail(detail, card, verify)
                    if extra["detail_status"] != "unavailable":
                        with db:
                            db.execute(
                                "UPDATE builds SET detail=? WHERE id=?",
                                (json.dumps(extra, ensure_ascii=False), card["id"]),
                            )
                row = record(card, extra)
                if "1" in [row["agent_payment"], row["agent_identity"]]:
                    found.append(row)
                    notify(pages=rounds, scanned=len(seen), rows=[row], note=note)
            if found:
                tmp = folder / "matches.tmp"
                tmp.write_bytes(export(found, "csv"))
                tmp.replace(folder / "matches.csv")
            if expected and len(seen) >= expected:
                break
            await page.bring_to_front()
            await asyncio.sleep(cfg.delay)
            await page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
            await page.wait_for_timeout(1500)
            if await more.is_visible() and await more.is_enabled():
                await more.click(timeout=10000)
            elif await page.get_by_text(
                re.compile(
                    r"^(No more (builds|data|results)|End of results|All builds loaded)\.?$",
                    re.IGNORECASE,
                )
            ).count():
                if expected and len(seen) < expected:
                    raise ValueError("Số dự án chưa khớp tổng All Builds.")
                break
            await page.wait_for_timeout(2000)
        notify(note=f"Đã đến cuối All Builds · {len(seen)} dự án.")
        return rounds
    finally:
        db.close()
