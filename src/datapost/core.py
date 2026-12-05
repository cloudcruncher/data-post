"""Fetch public RSS/Atom feeds, tag items by topic, score them with the weights in topics.yaml."""

from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx

_TAG = re.compile(r"<[^>]+>")
_BLOCK = re.compile(r"</?(p|br|li|ul|ol|div|h[1-6]|tr)[^>]*>", re.I)


def html_to_text(raw: str) -> str:
    if not raw:
        return ""
    text = html.unescape(raw)  # some feeds HTML-escape their HTML
    text = _BLOCK.sub("\n", text)
    text = _TAG.sub("", text)
    text = html.unescape(text)
    text = re.sub(r"[ \t\xa0]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


MAX_FEED_BYTES = 5_000_000


@dataclass(frozen=True)
class Feed:
    name: str
    url: str
    kind: str  # release | platform | voice | ai
    tags: tuple[str, ...] = ()
    require: str = ""  # firehose feeds: keep only items matching this regex
    cap: int = 4  # max items kept from this feed per brief


GH = "https://github.com/{}/releases.atom"
AWS_SERVICES = (
    r"\b(glue|emr|athena|amazon s3|s3 tables|sagemaker|redshift|lake formation|msk|bedrock|"
    r"step functions|mwaa|managed workflows|datazone|iceberg|data firehose)\b"
)

FEEDS: tuple[Feed, ...] = (
    # Releases
    Feed("Apache Airflow", GH.format("apache/airflow"), "release", ("airflow",), cap=2),
    Feed("Apache Spark", "https://github.com/apache/spark/tags.atom", "release", ("spark",), cap=2),
    Feed("dbt Core", GH.format("dbt-labs/dbt-core"), "release", ("dbt",), cap=2),
    Feed("dbt-snowflake", GH.format("dbt-labs/dbt-snowflake"), "release", ("dbt", "snowflake"), cap=1),
    Feed("Snowflake CLI", GH.format("Snowflake-Labs/snowflake-cli"), "release", ("snowflake",), cap=1),
    Feed(
        "Snowflake Python connector",
        GH.format("snowflakedb/snowflake-connector-python"),
        "release",
        ("snowflake", "python"),
        cap=1,
    ),
    Feed("Pydantic", GH.format("pydantic/pydantic"), "release", ("pydantic",), cap=1),
    Feed(
        "PostgreSQL",
        "https://www.postgresql.org/news.rss",
        "release",
        ("postgres",),
        require=r"\breleas",
        cap=2,
    ),
    Feed("Apache Iceberg", GH.format("apache/iceberg"), "release", ("lakehouse",), cap=1),
    Feed("DuckDB", GH.format("duckdb/duckdb"), "release", ("lakehouse",), cap=1),
    Feed("uv", GH.format("astral-sh/uv"), "release", ("python",), cap=1),
    Feed("Claude Code", GH.format("anthropics/claude-code"), "release", ("agents",), cap=2),
    Feed("LangGraph", GH.format("langchain-ai/langgraph"), "release", ("agents",), cap=1),
    Feed("OpenAI Agents SDK", GH.format("openai/openai-agents-python"), "release", ("agents",), cap=1),
    Feed("MCP spec", GH.format("modelcontextprotocol/specification"), "release", ("mcp",), cap=1),
    # Vendor and platform news
    Feed(
        "AWS What's New",
        "https://aws.amazon.com/about-aws/whats-new/recent/feed/",
        "platform",
        ("aws",),
        require=AWS_SERVICES,
        cap=5,
    ),
    Feed("AWS Big Data Blog", "https://aws.amazon.com/blogs/big-data/feed/", "platform", ("aws",), cap=4),
    Feed("Airflow blog", "https://airflow.apache.org/blog/index.xml", "platform", ("airflow",), cap=2),
    Feed("dbt blog", "https://www.getdbt.com/blog/rss.xml", "platform", ("dbt",), cap=3),
    Feed("dbt developer blog", "https://docs.getdbt.com/blog/rss.xml", "platform", ("dbt",), cap=2),
    Feed("Databricks blog", "https://www.databricks.com/feed", "platform", (), cap=3),
    Feed("MotherDuck", "https://motherduck.com/rss.xml", "platform", ("lakehouse",), cap=2),
    Feed("Netflix Tech Blog", "https://netflixtechblog.com/feed", "platform", (), cap=2),
    # Practitioners
    Feed("Seattle Data Guy (Ben Rogojan)", "https://seattledataguy.substack.com/feed", "voice"),
    Feed("Simon Späti (ssp.sh)", "https://www.ssp.sh/index.xml", "voice"),
    Feed("Joe Reis", "https://joereis.substack.com/feed", "voice"),
    Feed("Data Engineering Weekly", "https://www.dataengineeringweekly.com/feed", "voice"),
    Feed("Zach Wilson (DataExpert.io)", "https://blog.dataexpert.io/feed", "voice"),
    Feed("Chad Sanderson (Data Products)", "https://dataproducts.substack.com/feed", "voice"),
    Feed("Daniel Beach (Confessions of a Data Guy)", "https://www.confessionsofadataguy.com/feed/", "voice"),
    Feed("Chris Riccomini (Materialized View)", "https://materializedview.io/feed", "voice"),
    Feed("Tristan Handy (Analytics Engineering Roundup)", "https://roundup.getdbt.com/feed", "voice"),
    Feed("Benn Stancil", "https://benn.substack.com/feed", "voice", cap=2),
    # Applied AI engineering
    Feed("Simon Willison", "https://simonwillison.net/atom/everything/", "ai", cap=4),
    Feed("Hamel Husain", "https://hamel.dev/index.xml", "ai", ("evals",)),
    Feed("Eugene Yan", "https://eugeneyan.com/rss/", "ai"),
    Feed("Latent Space", "https://www.latent.space/feed", "ai", cap=3),
)

# tag -> pattern in item text
TOPICS: dict[str, str] = {
    "snowflake": r"\b(snowflake|snowpark|snowpipe|cortex)\b",
    "spark": r"\b(py)?spark\b",
    "airflow": r"\bairflow\b",
    "dbt": r"\bdbt\b",
    "postgres": r"\bpostgres(ql)?\b",
    "aws": r"\b(aws|amazon web services)\b|" + AWS_SERVICES,
    "python": r"\b(python|pandas|polars|pyarrow)\b",
    "sql": r"\bsql\b",
    "mcp": r"\b(mcp|model context protocol)\b",
    "agents": r"\b(agents?|agentic|langgraph|llms?|claude|openai|anthropic)\b",
    "rag": r"\b(rag|retrieval|vector (search|store|database)|embeddings?)\b",
    "evals": r"\b(evals?|evaluations?|llm-as-a-judge|observability)\b",
    "contracts": r"\b(pydantic|data contracts?|data quality|schema validation)\b",
    "ci/cd": r"\b(ci/cd|github actions|gitlab|docker|containers?)\b",
    "streaming": r"\b(kafka|flink|streaming|real-time)\b",
    "terraform": r"\b(terraform|opentofu)\b",
    "pipelines": r"\b(data warehouses?|warehousing|pipelines?|etl|elt|orchestration|data platforms?)\b",
    "lakehouse": r"\b(iceberg|delta lake|lakehouse|duckdb|parquet|open table formats?)\b",
    "modelling": r"\b(data model(l)?ing|dimensional model|semantic layer|data vault)\b",
    "career": r"\b(career|interview|hiring|salary|job market|layoffs?|freelanc\w*|contracting)\b",
}
DEFAULT_WEIGHT = 1.0
KIND_BASE = {"release": 1.5, "platform": 1.0, "voice": 4.0, "ai": 2.0}
PRERELEASE = re.compile(r"(rc\d*|alpha|beta|[-.]test|\.dev\d*|nightly|preview|snapshot|-b\d+|\d(a|b)\d+$)", re.I)


@dataclass
class Item:
    title: str
    link: str
    source: str
    kind: str
    published: str  # ISO date
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    score: float = 0.0


# ---------- parsing ----------

_ATOM = "{http://www.w3.org/2005/Atom}"


def _text(el: ET.Element | None) -> str:
    return (el.text or "").strip() if el is not None else ""


def _date(raw: str) -> datetime | None:
    raw = raw.strip()
    if not raw:
        return None
    try:
        d = parsedate_to_datetime(raw)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=UTC)


def parse_feed(data: bytes) -> list[tuple[str, str, datetime, str]]:
    """RSS 2.0 or Atom -> [(title, link, published, summary_text)]. Undated entries are dropped."""
    if b"<!ENTITY" in data[:4096]:  # refuse entity-expansion payloads outright
        raise ValueError("feed declares XML entities")
    root = ET.fromstring(data)
    out: list[tuple[str, str, datetime, str]] = []
    if root.tag == f"{_ATOM}feed":
        for e in root.iter(f"{_ATOM}entry"):
            link = ""
            for ln in e.findall(f"{_ATOM}link"):
                if ln.get("rel", "alternate") == "alternate":
                    link = ln.get("href", "")
                    break
            when = _date(_text(e.find(f"{_ATOM}published")) or _text(e.find(f"{_ATOM}updated")))
            body = _text(e.find(f"{_ATOM}summary")) or _text(e.find(f"{_ATOM}content"))
            if when and link:
                out.append((_text(e.find(f"{_ATOM}title")), link, when, body))
    else:
        for e in root.iter("item"):
            when = _date(_text(e.find("pubDate")) or _text(e.find("{http://purl.org/dc/elements/1.1/}date")))
            link = _text(e.find("link")) or _text(e.find("guid"))
            if when and link.startswith("http"):
                out.append((_text(e.find("title")), link, when, _text(e.find("description"))))
    return out


def _clip(text: str, n: int = 320) -> str:
    text = re.sub(r"\s+", " ", html_to_text(text)).strip()
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


# ---------- relevance ----------


def tag_item(text: str, feed_tags: tuple[str, ...]) -> list[str]:
    tags = list(feed_tags)
    for tag, rx in TOPICS.items():
        if tag not in tags and re.search(rx, text, re.I):
            tags.append(tag)
    return tags


def score_item(item: Item, weights: dict[str, float], now: datetime) -> float:
    tag_score = sorted((weights.get(t, DEFAULT_WEIGHT) for t in item.tags), reverse=True)
    rel = sum(tag_score[:3])  # the best three tags; long tag lists should not dominate
    age_days = (now.date() - date.fromisoformat(item.published)).days
    return round(KIND_BASE[item.kind] + rel + max(0, 7 - age_days) * 0.1, 2)


# ---------- fetch ----------


def _fetch_one(client: httpx.Client, feed: Feed) -> list[tuple[str, str, datetime, str]]:
    resp = client.get(feed.url)
    resp.raise_for_status()
    if len(resp.content) > MAX_FEED_BYTES:
        raise ValueError("feed too large")
    return parse_feed(resp.content)


def collect(
    client: httpx.Client,
    weights: dict[str, float],
    days: int = 7,
    feeds: tuple[Feed, ...] = FEEDS,
    now: datetime | None = None,
) -> tuple[list[Item], list[str]]:
    """Fetch every feed, keep the window, tag, score, cap per feed. Returns (items, failures)."""
    now = now or datetime.now(UTC)
    since = now - timedelta(days=days)
    items: list[Item] = []
    failures: list[str] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda f: (f, _safe(client, f)), feeds))

    seen: set[str] = set()
    for feed, (entries, err) in results:
        if err:
            failures.append(f"{feed.name}: {err}")
            continue
        kept: list[Item] = []
        for title, link, when, body in entries:
            if when < since or when > now + timedelta(days=1) or link in seen:
                continue
            title = html.unescape(title).strip() or "(untitled)"
            if feed.kind == "release" and PRERELEASE.search(title):
                continue
            text = f"{title} {html_to_text(body)[:4000]}"
            if feed.require and not re.search(feed.require, text, re.I):
                continue
            tags = tag_item(text, feed.tags)
            if feed.kind == "release" and not title.lower().startswith(feed.name.lower()):
                title = f"{feed.name} {title}"
            it = Item(title, link, feed.name, feed.kind, when.date().isoformat(), _clip(body), tags)
            it.score = score_item(it, weights, now)
            kept.append(it)
            seen.add(link)
        kept.sort(key=lambda i: (i.score, i.published), reverse=True)
        items.extend(kept[: feed.cap])

    items.sort(key=lambda i: (i.score, i.published), reverse=True)
    return items, failures


def _safe(client: httpx.Client, feed: Feed):
    try:
        return _fetch_one(client, feed), ""
    except httpx.HTTPStatusError as exc:
        return [], f"HTTP {exc.response.status_code}"
    except (httpx.HTTPError, ET.ParseError, ValueError) as exc:
        return [], type(exc).__name__


# ---------- output ----------


def save(items: list[Item], failures: list[str], day: str, days: int, out: Path) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{day}.json"
    payload = {"date": day, "days": days, "items": [asdict(i) for i in items], "failures": failures}
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False))
    return path


def load(path: Path) -> tuple[list[Item], list[str], str, int]:
    d = json.loads(path.read_text())
    keys = set(Item.__dataclass_fields__)
    items = [Item(**{k: v for k, v in i.items() if k in keys}) for i in d["items"]]
    return items, d["failures"], d["date"], d["days"]


def md_to_html(md: str) -> str:
    """Tiny Markdown subset for the editor's note: paragraphs, '- ' bullets, **bold**, [text](https://url)."""

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        return re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)

    out, bullets = [], []
    for line in md.splitlines() + [""]:
        if line.lstrip().startswith(("- ", "* ")):
            bullets.append(f"<li>{inline(line.lstrip()[2:])}</li>")
            continue
        if bullets:
            out.append("<ul>" + "".join(bullets) + "</ul>")
            bullets = []
        if line.startswith("#"):
            out.append(f"<h3>{inline(line.lstrip('#').strip())}</h3>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
    return "\n".join(out)
