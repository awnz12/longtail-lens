"""Memo renderers: Markdown and a single static HTML file.

Every memo carries the CoinGecko attribution and lists, per section, the
API endpoint the numbers came from — traceability is the product.
"""

from __future__ import annotations

import html

from .models import DDReport, ScoutBrief

ATTRIBUTION = "Data provided by [CoinGecko](https://www.coingecko.com) (CoinGecko API)."
ATTRIBUTION_HTML = 'Data provided by <a href="https://www.coingecko.com">CoinGecko</a> (CoinGecko API).'
DISCLAIMER = (
    "Long-Tail Lens is a rule-based screening tool. Scores are computed from "
    "the explicit rules in scoring.py over CoinGecko data. This is not "
    "financial advice and not a guarantee of safety."
)


def _usd(v: float | None) -> str:
    if v is None:
        return "—"
    return f"${v:,.2f}" if v < 1000 else f"${v:,.0f}"


def _pct(v: float | None) -> str:
    if v is None:
        return "—"
    return f"{v:+.2f}%"


def render_markdown(report: DDReport) -> str:
    t = report.token
    v = report.verdict
    pool = t.top_pool
    lines: list[str] = []
    lines.append(f"# DD Memo — {t.name} ({t.symbol})")
    lines.append("")
    lines.append(f"- **Network:** Solana (`{t.address}`)")
    lines.append(f"- **Generated:** {report.generated_at}")
    lines.append(f"- **Verdict:** {v.band} risk profile — **{v.total_score:.0f}/100**")
    lines.append("")
    lines.append("## Narrative")
    lines.append("")
    lines.append(report.narrative)
    lines.append("")
    lines.append("## Score breakdown")
    lines.append("")
    lines.append("| Dimension | Score | Notes |")
    lines.append("|---|---|---|")
    for d in v.dimensions:
        notes = " ".join(d.notes)
        lines.append(f"| {d.name} | {d.score:.0f}/100 | {notes} |")
    lines.append("")
    if v.red_flags:
        lines.append("## Red flags")
        lines.append("")
        for f in v.red_flags:
            lines.append(f"- 🚩 {f}")
        lines.append("")
    if v.positives:
        lines.append("## Positive signals")
        lines.append("")
        for p in v.positives:
            lines.append(f"- ✅ {p}")
        lines.append("")
    lines.append("## Identity & market")
    lines.append("")
    lines.append(f"- Price: {_usd(t.price_usd)} ({_pct(t.price_change_h24_pct)} / 24h)")
    lines.append(f"- Market cap: {_usd(t.market_cap_usd)} · FDV: {_usd(t.fdv_usd)}")
    lines.append(f"- 24h volume: {_usd(t.volume_h24_usd)}")
    lines.append(f"- Source: `{t.sources.get('identity_market', '')}`")
    lines.append("")
    lines.append("## Liquidity & top pool")
    lines.append("")
    if pool:
        lines.append(f"- Pool: {pool.name} (`{pool.address}`)")
        lines.append(f"- Reserve: {_usd(pool.reserve_usd)} · 24h volume: {_usd(pool.volume_h24_usd)}")
        age = f"{pool.age_days:.1f} days" if pool.age_days is not None else "unknown"
        lines.append(f"- Pool age: {age} (created {pool.created_at or 'unknown'})")
    else:
        lines.append("- No pool data returned by the API.")
    lines.append(f"- Source: `{t.sources.get('liquidity', '')}`")
    lines.append("")
    lines.append("## Holders")
    lines.append("")
    holder_count = f"{t.holder_count:,}" if t.holder_count is not None else "—"
    lines.append(f"- Holder count: {holder_count}")
    top10 = f"{t.top10_holder_pct:.1f}%" if t.top10_holder_pct is not None else "—"
    lines.append(f"- Top 10 holders: {top10} of supply")
    lines.append(f"- Source: `{t.sources.get('holders', '')}`")
    lines.append("")
    if report.peers:
        lines.append("## Category peers")
        lines.append("")
        lines.append("| Token | Market cap | 24h |")
        lines.append("|---|---|---|")
        for p in report.peers:
            lines.append(f"| {p.name} ({p.symbol}) | {_usd(p.market_cap_usd)} | {_pct(p.price_change_h24_pct)} |")
        lines.append(f"\n- Source: `{t.sources.get('peers', '')}`")
        lines.append("")
    lines.append("---")
    lines.append(ATTRIBUTION)
    lines.append("")
    lines.append(f"*{DISCLAIMER}*")
    return "\n".join(lines) + "\n"


def render_html(report: DDReport) -> str:
    md = render_markdown(report)
    # Minimal, safe static rendering: escape everything, keep line structure.
    body = html.escape(md)
    return (
        "<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>DD Memo — {html.escape(report.token.name)} ({html.escape(report.token.symbol)})</title>"
        "<style>body{font-family:system-ui,sans-serif;max-width:820px;margin:2rem auto;"
        "padding:0 1rem;line-height:1.5;color:#16213a}pre{white-space:pre-wrap}</style>"
        "</head><body><pre>" + body + "</pre></body></html>\n"
    )


def render_scout_markdown(brief: ScoutBrief) -> str:
    lines: list[str] = []
    lines.append("# Scout Brief — new Solana pools")
    lines.append("")
    lines.append(f"- **Generated:** {brief.generated_at}")
    lines.append(f"- **Filter:** {brief.filter_summary}")
    lines.append("")
    accepted = [c for c in brief.candidates if c.accepted]
    rejected = [c for c in brief.candidates if not c.accepted]
    lines.append(f"## Passed the gate ({len(accepted)})")
    lines.append("")
    if not accepted:
        lines.append("No pool passed the gate in this run.")
        lines.append("")
    for c in accepted:
        pool = c.pool
        lines.append(f"### {c.token_symbol} — pool {pool.name}")
        lines.append(f"- Token: `{c.token_address}` · Pool: `{pool.address}`")
        lines.append(f"- Reserve: {_usd(pool.reserve_usd)} · 24h volume: {_usd(pool.volume_h24_usd)}")
        age = f"{pool.age_days:.1f} days" if pool.age_days is not None else "unknown"
        lines.append(f"- Pool age: {age}")
        for r in c.reasons:
            lines.append(f"- {r}")
        if c.report is not None:
            lines.append(f"- DD verdict: **{c.report.verdict.band}** — {c.report.verdict.total_score:.0f}/100")
        lines.append("")
    lines.append(f"## Rejected ({len(rejected)})")
    lines.append("")
    for c in rejected:
        why = "; ".join(c.reasons) if c.reasons else "did not meet the gate"
        lines.append(f"- {c.token_symbol} (`{c.token_address}`): {why}")
    lines.append("")
    lines.append("---")
    lines.append(ATTRIBUTION)
    lines.append("")
    lines.append(f"*{DISCLAIMER}*")
    return "\n".join(lines) + "\n"
