"""Build the static site: one page per issue, an index (latest issue), an archive and an RSS feed."""

from __future__ import annotations

import html
import json
from datetime import UTC, date, datetime, time
from email.utils import format_datetime
from pathlib import Path

import yaml

from .core import Item, load
from .view import clean_title, footer, issue_label, masthead, page, pick_top, render, safe_href


def read_config(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yaml").read_text()) or {}
    cfg.setdefault("title", "The Data Post")
    cfg.setdefault("site_url", "")
    if cfg["site_url"] and not cfg["site_url"].endswith("/"):
        cfg["site_url"] += "/"
    return cfg


def read_weights(root: Path) -> dict[str, float]:
    raw = yaml.safe_load((root / "topics.yaml").read_text()) or {}
    return {str(k): float(v) for k, v in raw.items()}


def issues(root: Path) -> list[tuple[list[Item], list[str], str, int]]:
    """Every archived issue, newest first."""
    paths = sorted((root / "issues").glob("????-??-??.json"), reverse=True)
    return [load(p) for p in paths]


def _note(root: Path, day: str) -> str:
    path = root / "notes" / f"{day}.md"
    return path.read_text() if path.exists() else ""


def rss(cfg: dict, all_issues: list[tuple[list[Item], list[str], str, int]]) -> str:
    """RSS 2.0, one entry per issue. ElementTree is not used so the output stays predictable and escaped."""
    e, base = html.escape, cfg["site_url"]
    entries = []
    for items, _, day, days in all_issues[:20]:
        link = f"{base}issues/{day}.html"
        lis = "".join(
            f'<li><a href="{e(safe_href(i.link))}">{e(i.title)}</a> ({e(i.source)})</li>' for i in pick_top(items, 8)
        )
        when = format_datetime(datetime.combine(datetime.fromisoformat(day).date(), time(7), tzinfo=UTC))
        entries.append(
            f"<item><title>{e(cfg['title'])}: {e(issue_label(day, days))}</title><link>{e(link)}</link>"
            f'<guid isPermaLink="true">{e(link)}</guid><pubDate>{when}</pubDate>'
            f"<description>{e('<ul>' + lis + '</ul>')}</description></item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
        f"<title>{e(cfg['title'])}</title><link>{e(base)}</link>"
        "<description>Weekly releases, platform news and practitioner writing for data engineers.</description>"
        f"<language>en-gb</language>{''.join(entries)}</channel></rss>"
    )


def archive(cfg: dict, all_issues: list[tuple[list[Item], list[str], str, int]]) -> str:
    e = html.escape
    rows = []
    for items, _, day, days in all_issues:
        end = date.fromisoformat(day)
        heads = " · ".join(
            e(clean_title(i.title, i.source)) for i in pick_top([i for i in items if i.kind != "release"], 3)
        )
        rows.append(
            f'<li><div class="d"><b>Week {end.isocalendar().week}</b>{e(end.strftime("%-d %b %Y"))}</div>'
            f'<div><h2><a class="t" href="issues/{e(day)}.html">{e(issue_label(day, days).split(" · ", 1)[1])}</a></h2>'
            f"<p>{len(items)} links. {heads}</p></div></li>"
        )
    author, url = cfg.get("author", ""), cfg.get("author_url", "")
    body = (
        masthead(("Archive", "London · weekly"), "Every issue so far, newest first", author, url, cfg["title"])
        + '<p class="about">Each issue is a snapshot of one week. New issues also arrive by <a href="feed.xml">RSS</a>.</p>'
        + f'<ol class="arch">{"".join(rows) or "<li>No issues yet.</li>"}</ol>'
        + footer((("Latest issue", "index.html"), ("RSS", "feed.xml")), author, url, keys=False)
    )
    return page(
        f"{cfg['title']} · Archive", "Every issue of The Data Post", body, interactive=False, feed_url="feed.xml"
    )


def build_site(root: Path, out: Path | None = None) -> Path:
    cfg = read_config(root)
    out = out or root / "site"
    (out / "issues").mkdir(parents=True, exist_ok=True)
    all_issues = issues(root)
    common = {"title": cfg["title"], "byline": cfg.get("author", ""), "author_url": cfg.get("author_url", "")}
    for n, (items, failures, day, days) in enumerate(all_issues):
        note = _note(root, day)
        prev = (("Previous issue", f"{all_issues[n + 1][2]}.html"),) if n + 1 < len(all_issues) else ()
        sub = render(
            items,
            failures,
            day,
            days,
            note,
            links=(("Latest issue", "../index.html"), *prev, ("Archive", "../archive.html"), ("RSS", "../feed.xml")),
            feed_url="../feed.xml",
            **common,
        )
        (out / "issues" / f"{day}.html").write_text(sub)
        if n == 0:
            idx = render(
                items,
                failures,
                day,
                days,
                note,
                links=(*((t, f"issues/{u}") for t, u in prev), ("Archive", "archive.html"), ("RSS", "feed.xml")),
                feed_url="feed.xml",
                **common,
            )
            (out / "index.html").write_text(idx)
    if not all_issues:
        (out / "index.html").write_text(page(cfg["title"], "", "<p>No issues yet.</p>", interactive=False))
    (out / "archive.html").write_text(archive(cfg, all_issues))
    (out / "feed.xml").write_text(rss(cfg, all_issues))
    (out / ".nojekyll").write_text("")
    (out / "issues.json").write_text(json.dumps([d for _, _, d, _ in all_issues]))
    return out
