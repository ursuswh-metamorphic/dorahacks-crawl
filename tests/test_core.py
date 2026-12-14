import asyncio
import csv
import io
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from studio.app import Job, app, jobs
from studio.model import Config, export, matches
from studio.worker import public_url

URL = "https://example.org/"
ROW = {
    "title": "Hà Nội",
    "text": "Python, dữ liệu",
    "url": URL + "item/2",
    "source": URL,
}


@pytest.mark.parametrize(
    ("settings", "expected"),
    [
        ({}, True),
        ({"keywords": ["HÀ", "AI"]}, True),
        ({"keywords": ["HÀ", "AI"], "match": "all"}, False),
        ({"keywords": ["hà", "python"], "match": "all"}, True),
        ({"keywords": ["Hà"], "scope": "text"}, False),
        ({"exclude": ["DỮ   LIỆU"]}, False),
        ({"url_contains": "/item/"}, True),
        ({"url_contains": "github.com"}, False),
    ],
)
def test_filter(settings, expected):
    assert matches(ROW, Config(url=URL, **settings)) == expected


@pytest.mark.parametrize(
    "url", ["file:///foo", "https://user:pass@example.org", "https://example.org:8080"]
)
def test_validation(url):
    with pytest.raises(ValidationError):
        Config(url=url)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1",
        "http://[::1]/",
        "http://169.254.169.254/",
        "http://10.0.0.1/",
    ],
)
def test_private_hosts(url):
    assert not asyncio.run(public_url(url))


def test_export_unicode_and_formula():
    items = [ROW, {**ROW, "title": "=SUM(1,2)"}]
    data = list(csv.DictReader(io.StringIO(export(items, "csv").decode("utf-8-sig"))))
    assert data[0] == ROW
    assert data[1]["title"] == "'=SUM(1,2)"
    assert json.loads(export(items, "json")) == items


def test_api(monkeypatch):
    async def fake(self, cfg):
        self.rows.append(ROW)
        await asyncio.sleep(20)

    monkeypatch.setattr(Job, "run", fake)
    with TestClient(app, base_url="http://localhost") as client:
        assert "CrawlKit" in client.get("/").text
        assert client.post("/api/jobs", json={"url": URL}).status_code == 403
        client.headers.update({"X-Studio": "1"})
        for cfg in [{"pages": 21}, {"mode": "custom"}, {"delay": 0}]:
            assert client.post("/api/jobs", json={"url": URL, **cfg}).status_code == 422
        key = client.post("/api/jobs", json={"url": URL}).json()["id"]
        assert client.post("/api/jobs", json={"url": URL}).status_code == 409
        path = "/api/jobs/" + key
        assert client.get(path).json()["rows"] == [ROW]
        assert not client.get(path + "?offset=1").json()["rows"]
        assert client.delete(path).json()["status"] == "stopped"
        assert client.get(path + "/export/json").json() == [ROW]
        assert client.get(path + "/export/csv").content == export([ROW], "csv")
        jobs.clear()
