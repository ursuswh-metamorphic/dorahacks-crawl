import csv
import io
import json
import unicodedata
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

Term = Annotated[str, Field(min_length=1, max_length=150)]
Selector = Annotated[str, Field(max_length=300)]


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    url: HttpUrl
    browser: Literal["hidden", "chromium", "chrome"] = "hidden"
    all_builds: bool = False
    github_builds: bool = False
    cache_only: bool = False
    goal: str = Field("", max_length=500)
    keywords: list[Term] = Field(default_factory=list, max_length=30)
    match: Literal["any", "all"] = "any"
    scope: Literal["title", "text", "url", "all"] = "all"
    exclude: list[Term] = Field(default_factory=list, max_length=30)
    url_contains: Selector = ""
    pages: int = Field(1, ge=1, le=20)
    delay: float = Field(1.5, ge=1, le=10)
    mode: Literal["auto", "links", "custom"] = "auto"
    item: Selector = ""
    title: Selector = ""
    text: Selector = ""
    link: Selector = ""
    pagination: Literal["next", "scroll"] = "next"
    next_selector: Selector = ""

    @field_validator("url")
    @classmethod
    def public_web(cls, url):
        if url.username or url.password or url.port not in (80, 443):
            raise ValueError(
                "Chỉ hỗ trợ URL công khai cổng 80/443, không kèm tài khoản."
            )
        return url

    @model_validator(mode="after")
    def require_item(self):
        if self.github_builds and (
            self.all_builds or self.cache_only or str(self.url) != "https://github.com/"
        ):
            raise ValueError("Nguồn README chỉ hỗ trợ GitHub công khai.")
        if self.cache_only and not self.all_builds:
            raise ValueError("Dữ liệu đã lưu chỉ áp dụng cho All Builds.")
        if self.all_builds and str(self.url) != "https://dorahacks.io/build":
            raise ValueError("All Builds chỉ hỗ trợ https://dorahacks.io/build")
        if self.mode == "custom" and not self.item:
            raise ValueError("Hãy nhập CSS selector của từng mục.")
        return self


def norm(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def matches(row, cfg):
    fields = ("title", "text", "url") if cfg.scope == "all" else (cfg.scope,)
    content = norm(" ".join(row[name] for name in fields))
    test = all if cfg.match == "all" else any
    return (
        (not cfg.keywords or test(norm(k) in content for k in cfg.keywords))
        and not any(norm(k) in content for k in cfg.exclude)
        and norm(cfg.url_contains) in norm(row["url"])
    )


def export(rows, fmt):
    if fmt == "json":
        return json.dumps(rows, ensure_ascii=False, indent=2).encode()
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    fields = ("title", "text", "url", "source")
    if rows and "github" in rows[0]:
        fields += (
            "agent_payment",
            "agent_identity",
            "github",
            "github_status",
            "evidence",
        )
    writer.writerow(fields)
    for row in rows:
        writer.writerow(
            "'" + v if v.lstrip().startswith(("=", "+", "-", "@")) else v
            for v in (row[k] for k in fields)
        )
    return buffer.getvalue().encode("utf-8-sig")
