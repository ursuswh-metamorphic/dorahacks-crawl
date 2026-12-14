"""Supplementary public GitHub discovery. Never contacts DoraHacks."""

import asyncio
import base64
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .dora import PAY, candidate
from .model import norm

LINK = re.compile(
    r"""(?<![\w./])https://(?:www\.)?dorahacks\.io/(?:build|buidl)/([1-9]\d{0,11})/?(?=$|[\s?#)`>"'\],]|\.(?:\s|$))""",
    re.IGNORECASE,
)
LIMIT = 50


def get_json(path):
    req = Request(
        "https://api.github.com/" + path,
        headers={
            "User-Agent": "CrawlKit-public-projects",
            "Accept": "application/vnd.github+json",
        },
    )
    try:
        with urlopen(req, timeout=18) as response:
            return json.loads(response.read(4_000_000))
    except HTTPError as exc:
        if exc.code == 404 and path.endswith("/readme"):
            return None
        if exc.code in (403, 429):
            raise ValueError(
                "GitHub giới hạn truy cập. Hãy giữ kết quả hiện có và thử lại sau."
            ) from exc
        raise ValueError(f"GitHub trả về HTTP {exc.code}.") from exc
    except (OSError, ValueError) as exc:
        raise ValueError("Không đọc được phản hồi từ GitHub.") from exc


def parse_project(repo, text):
    ids = set(LINK.findall(text))
    if len(ids) != 1:
        return None
    name = repo["full_name"]
    repo_url = "https://github.com/" + name
    card = {
        "title": name,
        "text": repo.get("description") or text[:280],
        "url": "https://dorahacks.io/build/" + ids.pop(),
    }
    # Keep the evidence for each topic within one short passage.
    signals = {}
    for line in [repo.get("description") or "", *text[:60000].splitlines()]:
        if line.count("|") >= 3 or "github.com/" in line:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", norm(line)):
            for hit in re.finditer(
                r"\b(?:agents?|agentic|agentpay|agentidentity)\b", sentence
            ):
                excerpt = sentence[max(0, hit.start() - 95) : hit.end() + 95]
                if re.search(
                    r"spending gas|payout desk|no (?:x402|payment)|not supported",
                    excerpt,
                ):
                    continue
                if re.search(
                    PAY + r"|\bagentpay\b|\bescrowed\b|\bgets? paid\b", excerpt
                ):
                    signals.setdefault("payment", excerpt)
                if re.search(
                    r"agent(?:s|ic)?[ -]?(?:identity|identities|passport|registry|did\b)|identity (?:for|of) (?:ai )?agents?|did:t3n:.*agent|erc[- ]?8004",
                    excerpt,
                ) and not re.search(
                    r"\b(?:no|not|once|future|planned|roadmap|pending|unavailable|testing)\b",
                    excerpt,
                ):
                    signals.setdefault("identity", excerpt)
    if not signals:
        return None
    return {
        **card,
        "source": repo_url + "#readme",
        "github": repo_url,
        "github_status": "readme_link",
        "agent_payment": str(int("payment" in signals)),
        "agent_identity": str(int("identity" in signals)),
        "evidence": " | ".join(dict.fromkeys(signals.values())),
    }


async def discover(notify):
    repos = {}
    for path in ("build", "buidl"):
        query = urlencode(
            {
                "q": f'"dorahacks.io/{path}" agent in:readme fork:false is:public',
                "per_page": 100,
            }
        )
        data = await asyncio.to_thread(get_json, "search/repositories?" + query)
        for repo in data["items"]:
            name = repo["full_name"]
            if (
                not repo.get("private")
                and re.fullmatch(r"[\w-]+/[\w.-]+", name, re.ASCII)
                and name.split("/")[1] not in (".", "..")
            ):
                repos[name] = repo
        await asyncio.sleep(1)
    ranked = sorted(
        repos.values(),
        key=lambda r: (
            not candidate(r["full_name"] + " " + (r.get("description") or ""))
        ),
    )[:LIMIT]
    count = 0
    for index, repo in enumerate(ranked, 1):
        data = await asyncio.to_thread(
            get_json, "repos/" + repo["full_name"] + "/readme"
        )
        row = None
        if data and data.get("encoding") == "base64":
            text = base64.b64decode(data["content"]).decode("utf-8", "replace")
            row = parse_project(repo, text)
        count += bool(row)
        notify(
            pages=index + 2,
            scanned=index,
            rows=[row] if row else [],
            note=f"GitHub · {index}/{len(ranked)} repo · {count} kết quả từ README. Nguồn bổ sung, chưa xác minh trên DoraHacks.",
        )
        if index < len(ranked):
            await asyncio.sleep(1)
    if not ranked:
        notify(
            pages=2,
            scanned=0,
            rows=[],
            note="GitHub không trả về repo công khai phù hợp.",
        )
