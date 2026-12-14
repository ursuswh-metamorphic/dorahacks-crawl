"""DoraHacks All Builds. Read public cards in batches and retain a local checkpoint."""

import asyncio
import json
import re
import sqlite3
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import Error as BrowserError

from .model import export, matches, norm

SOURCE = "https://dorahacks.io/build"
CARDS = r"""(tab) => {
const links = document.querySelectorAll('a[href*="/build/"],a[href*="/buidl/"]');
const cards=[];
for(const a of links) {
 if(!(tab.compareDocumentPosition(a) & Node.DOCUMENT_POSITION_FOLLOWING)) continue;
 const u=new URL(a.href,document.baseURI);
 const m=u.pathname.match(/^\/(?:build|buidl)\/(\d+)\/?$/);
 if(!m||u.origin!=='https://dorahacks.io'||!a.getClientRects().length||a.closest('nav,footer,header'))continue;
 const text=a.innerText.trim();
 const heading=a.querySelector('h1,h2,h3,h4,h5,[class*="title"],[class*="name"]');
 const lines=text.split('\n');
 if(text) cards.push({id:m[1], title:heading?.innerText?.trim()||(lines[0].length===1&&lines.length>1?lines[1]:lines[0]),text,url:u.origin+u.pathname});
}
return cards;
}"""


async def select_all(page, verify):
    tab = page.get_by_text(
        re.compile(r"^All Builds(?:\s*[\d,]+)?$", re.IGNORECASE)
    ).first
    await tab.wait_for(state="visible", timeout=45000)
    # The tab is visible in the server-rendered page before the click listener exists.
    await page.wait_for_load_state("load", timeout=60000)
    await page.wait_for_timeout(1200)

    async def selected():
        if not await tab.is_visible():
            return False
        return await tab.evaluate(r"""e=>{
          for(let i=0;i<4 && e;i++,e=e.parentElement){
            const m=e.innerText.trim().match(/^All Builds\s*([\d,]+)$/i);
            if(m)return Number(m[1].replaceAll(',',''));
          }
          return 0;
        }""")

    for attempt in range(3):
        if not await selected():
            await tab.click(timeout=15000)
        for _ in range(15):
            await page.wait_for_timeout(1000)
            await verify(page)
            if urlsplit(page.url).hostname != "dorahacks.io":
                raise ValueError("Sai miền All Builds.")
            total = await selected()
            if total and await tab.evaluate(CARDS):
                return tab, total
    raise ValueError(
        "Không xác nhận được số lượng trên tab All Builds. Đã dừng trước khi ghi dữ liệu."
    )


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
        if len(body.strip()) < 50 or not any(
            word.lower() in body.lower() for word in card["title"].split()[:3]
        ):
            return result
        summary = body.split("\nDetails\n")[0]
        repos = github(
            [
                "https://" + v
                for v in re.findall(r"(?i)\bgithub\.com/[\w.-]+/[\w.-]+", summary)
            ]
        )
        if not repos:
            repos = github(
                data["links"]
                + re.findall(r"https?://github\.com/[\w.-]+/[\w.-]+", body)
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


def read_cache(cfg, notify, folder=Path("storage/dorahacks")):
    """Reclassify stored cards locally, without launching a browser."""
    path = folder / "builds.sqlite"
    if not path.is_file():
        raise ValueError("Chưa có dữ liệu All Builds trên máy này.")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    scanned = missing = 0
    batch = []
    try:
        for raw, detail in db.execute("SELECT card, detail FROM builds"):
            scanned += 1
            card = json.loads(raw)
            if not detail and not candidate(card["text"]):
                continue
            if not detail:
                missing += 1
            extra = (
                json.loads(detail)
                if detail
                else {"description": "", "github": "", "detail_status": "not_cached"}
            )
            row = record(card, extra)
            if "1" in (row["agent_payment"], row["agent_identity"]) and matches(
                row, cfg
            ):
                batch.append(row)
            if len(batch) >= 100:
                notify(pages=0, scanned=scanned, rows=batch)
                batch = []
    except sqlite3.Error as exc:
        raise ValueError("Không đọc được dữ liệu đã lưu.") from exc
    finally:
        db.close()
    notify(
        pages=0,
        scanned=scanned,
        rows=batch,
        note=f"Ngoại tuyến · {scanned} dự án từ các lượt trước · {missing} ứng viên thiếu trang chi tiết.",
    )


async def scan(page, cfg, notify, verify, folder=Path("storage/dorahacks")):
    db = database(folder)
    rounds = 0
    seen = set()
    found = []
    detail = None
    try:
        tab, expected = await select_all(page, verify)

        # Use rendered text: icons and hidden labels can change textContent.
        async def load_more():
            target = await tab.evaluate_handle(r"""tab => {
              const nodes = [...document.querySelectorAll('button,[role=button],a,span,div')];
              for(const el of nodes.reverse()){
                if(!(tab.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)
                  || el.closest('a[href*="/build/"],header,nav,footer')
                  || el.textContent.length > 150 || !el.getClientRects().length) continue;
                if(/^\s*(View|Load|Show)\s+More\b[^\w]*$/i.test(el.innerText)){
                  return el.closest('button,[role=button]') || el;
                }
              }
              return null;
            }""")
            try:
                button = target.as_element()
                if button and await button.is_visible() and await button.is_enabled():
                    await button.click(timeout=10000)
                    return True
                return False
            finally:
                await target.dispose()

        unchanged = 0
        while True:
            await verify(page)
            if not await tab.is_visible():
                raise ValueError("Tab All Builds bị đóng.")

            cards = await tab.evaluate(CARDS)
            batch = {}
            for card in cards:
                key = card["id"]
                if key in seen:
                    continue
                if key not in batch or len(card["text"]) > len(batch[key]["text"]):
                    batch[key] = card
            if not batch:
                unchanged += 1
                if unchanged in (4, 9):
                    await load_more()
                if unchanged >= 15:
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
            if expected and len(seen) == expected:
                break
            await page.bring_to_front()
            await asyncio.sleep(cfg.delay)
            await page.evaluate("window.scrollTo(0,document.body.scrollHeight)")
            await page.wait_for_timeout(1500)
            if (
                not await load_more()
                and await page.get_by_text(
                    re.compile(
                        r"^(No more (builds|data|results)|End of results|All builds loaded)\.?$",
                        re.IGNORECASE,
                    )
                ).count()
            ):
                if expected and len(seen) < expected:
                    raise ValueError("Số dự án chưa khớp tổng All Builds.")
                break
            await page.wait_for_timeout(2000)
        notify(note=f"Đã đến cuối All Builds · {len(seen)} dự án.")
        return rounds
    finally:
        db.close()
