"""`datapost build` fetches this week's issue and rebuilds the site; `datapost render` only rebuilds."""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from .core import FEEDS, collect, save
from .site import build_site, read_weights

USER_AGENT = "DataPost/1.0 (+https://github.com)"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="datapost")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="fetch feeds, archive this week's issue, rebuild the site")
    b.add_argument("--days", type=int, default=7)
    sub.add_parser("render", help="rebuild the site from issues/*.json without fetching")
    ap.add_argument("--root", type=Path, default=Path.cwd())
    args = ap.parse_args(argv)
    root = args.root

    if args.cmd == "build":
        now = datetime.now(UTC)
        headers = {"User-Agent": USER_AGENT}
        with httpx.Client(headers=headers, timeout=20, follow_redirects=True) as client:
            items, failures = collect(client, read_weights(root), days=args.days, now=now)
        for f in failures:
            print(f"feed failed: {f}", file=sys.stderr)
        if len(failures) == len(FEEDS):
            print("every feed failed; not publishing an empty issue", file=sys.stderr)
            return 1
        path = save(items, failures, now.date().isoformat(), args.days, root / "issues")
        print(f"wrote {path} ({len(items)} items, {len(failures)} feeds failed)")
    out = build_site(root)
    print(f"site built in {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
