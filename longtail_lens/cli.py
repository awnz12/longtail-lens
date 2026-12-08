"""Command line interface.

  python -m longtail_lens check <solana-token-address> [--out DIR]
  python -m longtail_lens check --fixture fixtures/bundle_bluechip.json
  python -m longtail_lens scout [--fixture fixtures/bundle_scout.json]

Live mode needs CG_API_KEY (see .env.example). Fixture mode runs fully
offline on saved CoinGecko-shaped payloads.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .client import CoinGeckoClient
from .config import load_config
from .pipeline import FixtureDataSource, LiveDataSource, build_report
from .render import render_html, render_markdown, render_scout_markdown
from .scout import run_scout


def _source(args) -> FixtureDataSource | LiveDataSource:
    if args.fixture:
        return FixtureDataSource.from_file(Path(args.fixture))
    config = load_config()
    return LiveDataSource(CoinGeckoClient(config))


def _write(out_dir: Path, stem: str, content: str, suffix: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{stem}{suffix}"
    path.write_text(content, encoding="utf-8")
    return path


def cmd_check(args) -> int:
    source = _source(args)
    address = args.address or "fixture-token"
    report = build_report(source, address)
    out = Path(args.out)
    stem = f"memo-{report.token.symbol.lower()}"
    md_path = _write(out, stem, render_markdown(report), ".md")
    html_path = _write(out, stem, render_html(report), ".html")
    print(f"Verdict: {report.verdict.band} — {report.verdict.total_score:.0f}/100 "
          f"for {report.token.name} ({report.token.symbol})")
    if report.verdict.red_flags:
        print("Red flags:")
        for f in report.verdict.red_flags:
            print(f"  - {f}")
    print(f"Memo: {md_path}\nHTML: {html_path}")
    return 0


def cmd_scout(args) -> int:
    source = _source(args)
    brief = run_scout(source)
    out = Path(args.out)
    path = _write(out, "scout-brief", render_scout_markdown(brief), ".md")
    accepted = sum(1 for c in brief.candidates if c.accepted)
    print(f"Scout: {len(brief.candidates)} pools screened, {accepted} passed the gate.")
    print(f"Brief: {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="longtail-lens", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Due-diligence memo for one Solana token")
    p_check.add_argument("address", nargs="?", help="Solana token address")
    p_check.add_argument("--fixture", help="Offline fixture bundle JSON")
    p_check.add_argument("--out", default="out", help="Output directory")
    p_check.set_defaults(fn=cmd_check)

    p_scout = sub.add_parser("scout", help="Screen new Solana pools (Megafilter)")
    p_scout.add_argument("--fixture", help="Offline fixture bundle JSON")
    p_scout.add_argument("--out", default="out", help="Output directory")
    p_scout.set_defaults(fn=cmd_scout)

    args = parser.parse_args(argv)
    try:
        return args.fn(args)
    except RuntimeError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
