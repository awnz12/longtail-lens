"""Deterministic narrative writer.

Turns the structured report into plain-language prose. It only restates
numbers that are already in the report — it never invents data. (In the
original design an LLM may optionally rephrase this text; the verdict and
every figure always come from the rule engine, never from a model.)
"""

from __future__ import annotations

from .models import DDReport


def _usd(v: float | None) -> str:
    if v is None:
        return "not reported by the API"
    if v >= 1_000_000:
        return f"${v / 1_000_000:.2f}M"
    if v >= 1_000:
        return f"${v / 1_000:.1f}K"
    return f"${v:,.2f}"


def build_narrative(report: DDReport) -> str:
    t = report.token
    v = report.verdict
    pool = t.top_pool
    parts: list[str] = []

    parts.append(
        f"{t.name} ({t.symbol}) screens as a {v.band} risk profile with a "
        f"composite score of {v.total_score:.0f}/100 under the Long-Tail Lens "
        f"rule set."
    )
    if pool is not None:
        age = f"{pool.age_days:.0f} days old" if pool.age_days is not None else "of unknown age"
        parts.append(
            f"Its main pool ({pool.name}) holds {_usd(pool.reserve_usd)} in "
            f"reserves and is {age}, so exit liquidity is "
            f"{'meaningful' if (pool.reserve_usd or 0) >= 250_000 else 'limited'} "
            f"at current size."
        )
    if t.top10_holder_pct is not None:
        parts.append(
            f"Ownership is {'broadly spread' if t.top10_holder_pct < 20 else 'concentrated'}: "
            f"the top 10 holders control {t.top10_holder_pct:.1f}% of supply"
            + (f" across {t.holder_count:,} holders." if t.holder_count else ".")
        )
    if t.volume_h24_usd is not None and t.market_cap_usd:
        parts.append(
            f"Trading activity is {_usd(t.volume_h24_usd)} over the last 24h "
            f"against a {_usd(t.market_cap_usd)} market cap."
        )
    if v.red_flags:
        parts.append("Key concerns: " + "; ".join(v.red_flags))
    if v.positives:
        parts.append("On the positive side: " + "; ".join(v.positives))
    parts.append(
        "This memo is a rule-based screen of CoinGecko data, not financial advice."
    )
    return " ".join(parts)
