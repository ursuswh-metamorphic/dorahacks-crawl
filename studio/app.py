"""Local single-user HTTP API. Jobs live in RAM for this process only."""

import asyncio
import json
import os
import secrets
import sys
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .model import Config, export


@dataclass
class Job:
    status: str = "running"
    pages: int = 0
    scanned: int = 0
    rows: list[dict] = field(default_factory=list)
    note: str = ""
    report: dict | None = None
    phase: str = "running"
    task: asyncio.Task | None = None

    async def run(self, cfg):
        proc = None
        try:
            async with asyncio.timeout(None if cfg.all_builds else 900):
                proc = await asyncio.create_subprocess_exec(
                    sys.executable,
                    "-X",
                    "utf8",
                    "-m",
                    "studio.worker",
                    env={
                        k: v
                        for k, v in os.environ.items()
                        if k.upper()
                        in {
                            "PATH",
                            "DISPLAY",
                            "XAUTHORITY",
                            "WAYLAND_DISPLAY",
                            "XDG_RUNTIME_DIR",
                            "PROGRAMFILES",
                            "PROGRAMFILES(X86)",
                            "SYSTEMDRIVE",
                            "HOME",
                            "USER",
                            "LANG",
                            "SYSTEMROOT",
                            "TEMP",
                            "TMP",
                            "TMPDIR",
                            "LOCALAPPDATA",
                            "APPDATA",
                            "USERPROFILE",
                            "CHROMIUM_PATH",
                            "HTTP_PROXY",
                            "HTTPS_PROXY",
                            "NO_PROXY",
                            "SSL_CERT_FILE",
                            "REQUESTS_CA_BUNDLE",
                            "NODE_EXTRA_CA_CERTS",
                            "CRAWLEE_DISABLE_BROWSER_SANDBOX",
                            "PLAYWRIGHT_BROWSERS_PATH",
                            "XDG_CACHE_HOME",
                            "LD_LIBRARY_PATH",
                        }
                    },
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    limit=80 * 1024 * 1024,
                )
                proc.stdin.write(cfg.model_dump_json().encode() + b"\n")
                await proc.stdin.drain()
                proc.stdin.close()
                async for line in proc.stdout:
                    msg = json.loads(line)
                    if "phase" in msg:
                        self.phase = msg["phase"]
                    if "report" in msg:
                        self.report = msg["report"]
                    if "error" in msg:
                        self.status = "error"
                        self.note = msg["error"]
                    if "pages" in msg:
                        self.scanned = msg["scanned"]
                        self.pages = msg["pages"]
                        self.rows.extend(msg["rows"])
                    if "note" in msg:
                        self.note = msg["note"]
                code = await proc.wait()
                if self.status == "running":
                    if code or (not self.pages and not cfg.cache_only):
                        raise RuntimeError
                    self.status = "done"
        except asyncio.CancelledError:
            self.status = "stopped"
        except TimeoutError:
            self.status, self.note = "error", "Đã đạt giới hạn 15 phút."
        except (OSError, RuntimeError, ValueError, KeyError):
            self.status, self.note = (
                "error",
                "Tiến trình thu thập gặp lỗi. Hãy kiểm tra cài đặt.",
            )
        finally:
            if proc and proc.returncode is None:
                with suppress(ProcessLookupError):
                    proc.kill()
                await proc.communicate()


jobs: dict[str, Job] = {}


@asynccontextmanager
async def lifespan(app):
    yield
    for job in jobs.values():
        if job.task and not job.task.done():
            job.task.cancel()
            with suppress(asyncio.CancelledError):
                await job.task


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
hosts = ["localhost", "127.0.0.1"]
if os.getenv("STUDIO_HOST"):
    hosts.append(os.environ["STUDIO_HOST"])
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method not in {"GET", "HEAD"} and request.headers.get("X-Studio") != "1":
        return Response(status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    )
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def get_job(key):
    if key not in jobs:
        raise HTTPException(404, "Phiên thu thập đã hết hạn.")
    return jobs[key]


@app.post("/api/jobs", status_code=202)
async def start(cfg: Config):
    if any(job.task and not job.task.done() for job in jobs.values()):
        raise HTTPException(409, "Có tác vụ đang chạy. Hãy đợi hoặc dừng tác vụ trước.")
    if len(jobs) >= 3:
        jobs.pop(next(iter(jobs)))
    key = secrets.token_urlsafe(18)
    job = jobs[key] = Job()
    job.task = asyncio.create_task(job.run(cfg))
    return {"id": key}


@app.get("/api/jobs/{key}")
async def progress(key: str, offset: int = Query(0, ge=0)):
    job = get_job(key)
    return {
        "status": job.phase if job.status == "running" else job.status,
        "report": job.report,
        "pages": job.pages,
        "scanned": job.scanned,
        "count": len(job.rows),
        "rows": job.rows[offset:],
        "note": job.note,
    }


@app.delete("/api/jobs/{key}")
async def cancel(key: str):
    job = get_job(key)
    if job.status == "running":
        job.status = "stopped"
        job.task.cancel()
    return {"status": job.status}


@app.get("/api/jobs/{key}/export/{fmt}")
async def download(key: str, fmt: Literal["csv", "json"]):
    rows = get_job(key).rows
    if not rows:
        raise HTTPException(404, "Chưa có dữ liệu.")
    return Response(
        export(rows, fmt),
        media_type="text/csv" if fmt == "csv" else "application/json",
        headers={
            "Content-Disposition": f'attachment; filename="crawl-{key[:8]}.{fmt}"'
        },
    )


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True))
