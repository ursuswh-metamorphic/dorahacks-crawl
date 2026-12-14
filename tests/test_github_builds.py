import asyncio
import base64

import pytest

from studio import github_builds, worker
from studio.model import Config

REPO = {"full_name": "acme/guard", "description": "Payment limits for AI agents"}
URL = "https://dorahacks.io/build/42"


@pytest.mark.parametrize(
    "link",
    [
        "https://dorahacks.io.evil.org/build/42",
        "https://dorahacks.io/build/42extra",
        URL + " https://dorahacks.io/buidl/24",
        "https://dorahacks.io/hackathon/xyz",
    ],
)
def test_ambiguous_or_invalid_link(link):
    assert github_builds.parse_project(REPO, link) is None


def test_legacy_project():
    row = github_builds.parse_project(
        REPO, "[Demo](https://dorahacks.io/buidl/42/) Agent identity " + URL
    )
    assert row["url"] == URL
    assert row["agent_identity"] == row["agent_payment"] == "1"
    assert row["github_status"] == "readme_link"
    assert (
        github_builds.parse_project({**REPO, "description": "Travel guide"}, URL)
        is None
    )


def test_github_source(monkeypatch):
    requests = []
    events = []

    def fetch(path):
        requests.append(path)
        if path.startswith("search/repositories?"):
            return {
                "items": [REPO, {**REPO, "full_name": "acme/private", "private": True}]
            }
        assert path == "repos/acme/guard/readme"
        return {"encoding": "base64", "content": base64.b64encode(URL.encode())}

    async def skip_delay(_):
        pass

    monkeypatch.setattr(github_builds, "get_json", fetch)
    monkeypatch.setattr(github_builds.asyncio, "sleep", skip_delay)
    cfg = Config(url="https://github.com", github_builds=True)
    asyncio.run(worker.crawl(cfg, lambda **msg: events.append(msg)))
    assert len(requests) == 3
    assert events[-1]["scanned"] == 1
    assert events[-1]["rows"][0]["github"] == "https://github.com/acme/guard"
    with pytest.raises(ValueError):
        Config(url=URL, github_builds=True, all_builds=True)


def test_readme_unrelated_or_planned():
    row = github_builds.parse_project(
        REPO, URL + "\nNo ERC-8004 integration for agents."
    )
    assert row["agent_identity"] == "0"
    assert (
        github_builds.parse_project(
            {**REPO, "description": "Test runner"},
            URL
            + "\nMCP credentials scrubbed. AI agents execute tests.\nPayment by sponsor.",
        )
        is None
    )
