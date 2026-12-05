# The Data Post

A weekly digest for data engineers: tool releases (Airflow, dbt, Spark, Snowflake, Postgres, DuckDB, Iceberg…),
platform news (AWS, dbt, Databricks, MotherDuck…), practitioner writing and applied-AI engineering.

**Read it:** https://cloudcruncher.github.io/data-post/ · **Subscribe:** [RSS](https://cloudcruncher.github.io/data-post/feed.xml)

## How it works

Every Monday at 06:30 UTC a GitHub Action:

1. fetches about 37 public RSS/Atom feeds (no scraping, no logins),
2. keeps the last 7 days, drops pre-releases, tags each item by topic and ranks it with the weights in `topics.yaml`,
3. archives the issue as `issues/<date>.json`,
4. rebuilds the static site (`index.html`, one page per issue, `archive.html`, `feed.xml`) and deploys it to GitHub Pages.

The page is a single self-contained HTML file per issue: no trackers, no external fonts or scripts. Topic
filters, search (`/`), keyboard navigation (`j`/`k`/`o`/`m`), read marks and light/dark theme work offline.

## Adding a note to an issue

Commit `notes/<issue-date>.md` (headings `#`, bullets `- `, `**bold**`, `` `code` ``, `[text](https://…)`).
Pushing a note rebuilds the site without refetching.

## Run locally

```sh
uv run datapost build    # fetch + archive + build site/
uv run datapost render   # rebuild site/ from issues/
open site/index.html
uv run pytest && uv run ruff check . && uv run ruff format --check .
```

Edit the feed list in `src/datapost/core.py` (`FEEDS`) and the ranking in `topics.yaml`.
