import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from datapost import cli
from datapost.core import Feed, Item, collect, md_to_html, parse_feed, save
from datapost.site import build_site
from datapost.view import (
    clean_summary,
    clean_title,
    date_label,
    group_releases,
    issue_label,
    pick_top,
    render,
    safe_href,
    short_source,
    version_of,
)

NOW = datetime(2026, 12, 5, 9, tzinfo=UTC)
RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
<item><title>Snowflake Dynamic Tables with dbt</title><link>https://ex.com/a</link>
<pubDate>Thu, 03 Dec 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;Airflow too &lt;script&gt;x&lt;/script&gt;&lt;/p&gt;</description></item>
<item><title>Old post</title><link>https://ex.com/old</link><pubDate>Mon, 02 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Evil</title><link>https://ex.com/e</link><pubDate>Fri, 04 Dec 2026 10:00:00 GMT</pubDate></item>
</channel></rss>"""
ATOM = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>R</title>
<entry><title>3.2.0</title><link rel="alternate" href="https://gh.com/airflow/3.2.0"/>
<updated>2026-12-02T12:00:00Z</updated><content type="html">Task SDK</content></entry>
<entry><title>3.2.0rc1</title><link rel="alternate" href="https://gh.com/airflow/rc"/>
<updated>2026-12-01T12:00:00Z</updated></entry></feed>"""
WEIGHTS = {"snowflake": 3.0, "dbt": 3.0, "airflow": 3.0}


def _client() -> httpx.Client:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "blog.test":
            return httpx.Response(200, content=RSS)
        if req.url.host == "gh.test":
            return httpx.Response(200, content=ATOM)
        return httpx.Response(503)

    return httpx.Client(transport=httpx.MockTransport(handler))


FEEDS = (
    Feed("Blog", "https://blog.test/feed", "voice"),
    Feed("Apache Airflow", "https://gh.test/r.atom", "release", ("airflow",)),
    Feed("Broken", "https://down.test/feed", "platform"),
)


def test_parse_refuses_entities():
    with pytest.raises(ValueError):
        parse_feed(b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "a">]><rss/>')


def test_collect_scores_with_topic_weights():
    items, failures = collect(_client(), WEIGHTS, feeds=FEEDS, now=NOW)
    assert failures == ["Broken: HTTP 503"]
    links = [i.link for i in items]
    assert "https://ex.com/old" not in links and "https://gh.com/airflow/rc" not in links
    post = next(i for i in items if i.link == "https://ex.com/a")
    assert {"snowflake", "dbt", "airflow"} <= set(post.tags)
    assert items[0] is post
    assert any(i.title == "Apache Airflow 3.2.0" for i in items)


def test_render_escapes_and_blocks_bad_links():
    bad = Item("<script>alert(1)</script>", "javascript:alert(1)", "S", "voice", "2026-12-04", "<b>x</b>", ["dbt"])
    rel = Item("Snowflake CLI v3.35.0", "https://gh.com/x", "Snowflake CLI", "release", "2026-12-03", "", [])
    out = render([rel, bad], [], "2026-12-05", 7, top_n=0, byline="By Someone")
    assert "<script>alert" not in out and "javascript:" not in out and "&lt;b&gt;x" in out
    assert "<span class=ver>v3.35.0</span>" in out and "By Someone" in out
    assert "Week 49 · 28 Nov – 5 Dec 2026" in out


def test_helpers():
    assert safe_href(" JAVASCRIPT:x") == "" and safe_href("https://a.b") == "https://a.b"
    assert version_of("uv 0.13.11") == "v0.13.11" and version_of("no version") == ""
    assert issue_label("2027-01-02", 7) == "Week 53 · 26 Dec 2026 – 2 Jan 2027"
    items = [Item(str(i), f"https://e/{i}", "same", "voice", "2026-12-04") for i in range(4)]
    assert len(pick_top(items, 3)) == 2 and pick_top(items, 0) == []
    assert "<code>--x</code>" in md_to_html("use `--x`")


def test_build_site_writes_archive_and_valid_rss(tmp_path: Path):
    (tmp_path / "config.yaml").write_text("title: The Data Post\nauthor: By Someone\nsite_url: https://x.test/dp\n")
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "2026-12-05.md").write_text("# This week\n- **Hi** [link](https://ex.com)\n")
    it = Item("A & B <i>", "https://ex.com/a", "Blog", "voice", "2026-12-04", "s", ["dbt"])
    save([it], [], "2026-11-28", 7, tmp_path / "issues")
    save([it], ["Broken: HTTP 503"], "2026-12-05", 7, tmp_path / "issues")
    out = build_site(tmp_path)
    idx = (out / "index.html").read_text()
    assert "<b>Hi</b>" in idx and 'href="archive.html"' in idx and "Week 49" in idx
    assert (out / "issues" / "2026-11-28.html").exists()
    arch = (out / "archive.html").read_text()
    assert arch.index("2026-12-05") < arch.index("2026-11-28")
    rss = ET.fromstring((out / "feed.xml").read_text())
    links = [i.findtext("link") for i in rss.iter("item")]
    assert links == ["https://x.test/dp/issues/2026-12-05.html", "https://x.test/dp/issues/2026-11-28.html"]
    assert 'href="issues/2026-11-28.html">Previous issue' in idx
    assert "Previous issue" not in (out / "issues" / "2026-11-28.html").read_text()


def test_editorial_cleanup_helpers():
    assert date_label("2026-12-03") == "Thu 3 Dec"
    assert short_source("Daniel Beach (Confessions of a Data Guy)") == "Confessions of a Data Guy"
    assert short_source("AWS") == "AWS"
    assert clean_title("dbt Core dbt v1.12.8", "dbt Core") == "dbt Core v1.12.8"
    assert clean_title("langgraph==1.2.25", "LangGraph") == "langgraph 1.2.25"
    boiler = "Great read. The post Foo appeared first on Bar Blog."
    assert clean_summary(boiler, "Foo") == "Great read."
    assert clean_summary("Snowflake CLI 3.35", "Snowflake CLI 3.35") == ""


def test_releases_group_and_top_skips_changelogs():
    def rel(v: str, d: str) -> Item:
        return Item(f"Airflow {v}", f"https://gh.com/{v}", "Apache Airflow", "release", d, "", ["airflow"])

    post = Item("A post", "https://ex.com/p", "Blog", "voice", "2026-12-03", "Body", ["dbt"])
    rows = group_releases([rel("3.2.0", "2026-12-04"), rel("3.1.9", "2026-12-01")])
    assert len(rows) == 1 and rows[0][0].title == "Airflow 3.2.0" and len(rows[0][1]) == 1
    out = render([rel("3.2.0", "2026-12-04"), rel("3.1.9", "2026-12-01"), post], [], "2026-12-05", 7)
    top = out.split("Top stories", 1)[1].split("</section>", 1)[0]
    assert "A post" in top and "Airflow 3.2.0" not in top
    assert "also" in out and "v3.1.9" in out


def test_cli_refuses_when_every_feed_fails(tmp_path: Path, monkeypatch):
    (tmp_path / "topics.yaml").write_text("dbt: 3\n")
    (tmp_path / "config.yaml").write_text("title: T\n")
    monkeypatch.setattr(cli, "collect", lambda *a, **k: ([], [f"f{i}" for i in range(len(cli.FEEDS))]))
    assert cli.main(["--root", str(tmp_path), "build"]) == 1
    assert not (tmp_path / "issues").exists()


def test_no_personal_data_in_repo():
    root = Path(__file__).resolve().parents[1]
    banned = ("facts.yaml", "your cv", "gap: ", '"gap:', "preferences.yaml", "not on your")
    for p in [*root.glob("src/**/*.py"), root / "README.md", root / "config.yaml", *root.glob("notes/*.md")]:
        text = p.read_text().lower()
        assert not [b for b in banned if b in text], p


def test_prerelease_filter_drops_test_builds():
    from datapost.core import PRERELEASE

    assert PRERELEASE.search("dbt Core v2.0.15-test-pypi") and not PRERELEASE.search("dbt Core v2.0.15")
