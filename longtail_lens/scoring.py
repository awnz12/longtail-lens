"""Rule-based risk scoring engine.

Pure functions, no I/O: the same snapshot always produces the same verdict.
Every rule is explicit here — no score is invented by an LLM. Thresholds are
deliberately conservative: thin liquidity, brand-new pools and concentrated
holders are the classic long-tail failure modes this tool exists to surface.

This is a screening aid, not financial advice.
"""

from __future__ import annotations

from .models import DimensionScore, PoolInfo, TokenSnapshot, Verdict

# Dimension weights (sum = 1.0)
WEIGHTS = {
    "liquidity": 0.30,
    "pool_age": 0.20,
    "holder_concentration": 0.25,
    "market_activity": 0.15,
    "trust_signals": 0.10,
}

# -- data-inconsistency checks ----------------------------------------------
# Applied on top of the weighted dimension total. The dimension rules score
# each field at face value, so a manipulated payload (huge fake reserve,
# impossible price move) can look healthy dimension-by-dimension. These
# checks catch numbers that contradict each other or describe moves no
# real market makes — the signature of manipulated long-tail listings.
#
# EXTREME_POOL_MOVE threshold: 500%. The scout gate skips pools beyond
# +/-80%, but that is a cheap screening heuristic over hundreds of pools;
# check mode is a deep-dive on one token, and legitimate volatile
# long-tail tokens can move a few hundred percent in a day. Only moves
# beyond 500% in 24h are treated as not credible for any real market.
# When it fires the total score is capped at 34 (the top of EXTREME):
# a token whose market data is fabricated does not get to keep points
# earned from that same fabricated data.
#
# FDV_RESERVE_MISMATCH deliberately does NOT use an FDV/reserve ratio:
# JUP's FDV is ~996x its top-pool reserve and PYTH's ~1,647x, because
# both trade mostly on centralized exchanges and their on-chain pool
# reserve is a small fraction of claimed value. Any ratio threshold low
# enough to catch fakes would false-positive on exactly the established
# tokens this tool must clear. The flag therefore fires only when the
# token claims >= $10M of value while observable pool liquidity is
# ENTIRELY absent (no pools returned, or every reserve is None/0) — a
# large claimed value with literally no visible market behind it.
EXTREME_POOL_MOVE_PCT = 500.0
EXTREME_POOL_MOVE_CAP = 34.0
FDV_RESERVE_MISMATCH_PENALTY = 15.0
MISSING_MARKET_DATA_PENALTY = 10.0
CLAIMED_VALUE_FLOOR_USD = 10_000_000.0


def _all_pools(t: TokenSnapshot) -> list[PoolInfo]:
    if t.pools:
        return t.pools
    return [t.top_pool] if t.top_pool else []


def _claimed_value(t: TokenSnapshot) -> float | None:
    vals = [v for v in (t.fdv_usd, t.market_cap_usd) if v is not None]
    return max(vals) if vals else None


def _apply_inconsistency_checks(
    t: TokenSnapshot, total: float, flags: list[str]
) -> float:
    pools = _all_pools(t)
    claimed = _claimed_value(t)
    cap: float | None = None

    # EXTREME_POOL_MOVE — check every pool, not just the top one: a
    # manipulated side pool is exactly what a face-value top-pool read
    # would miss.
    worst: PoolInfo | None = None
    for p in pools:
        move = p.price_change_h24_pct
        if move is not None and abs(move) > EXTREME_POOL_MOVE_PCT:
            if worst is None or abs(move) > abs(worst.price_change_h24_pct or 0.0):
                worst = p
    if worst is not None:
        flags.append(
            f"EXTREME_POOL_MOVE: pool {worst.name or worst.address} shows a "
            f"{worst.price_change_h24_pct:+,.0f}% move in 24h — beyond any "
            "credible market move; the pool data is treated as manipulated "
            "and the total score is capped."
        )
        cap = EXTREME_POOL_MOVE_CAP

    if claimed is not None and claimed >= CLAIMED_VALUE_FLOOR_USD:
        reserves = [p.reserve_usd for p in pools]
        if not pools or all(r is None or r <= 0 for r in reserves):
            flags.append(
                "FDV_RESERVE_MISMATCH: token claims "
                f"${claimed:,.0f} in FDV/market cap but no pool liquidity "
                "is observable at all (no pools returned, or every pool "
                "reserve is zero/missing)."
            )
            total -= FDV_RESERVE_MISMATCH_PENALTY
        if (t.volume_h24_usd is None or t.volume_h24_usd <= 0) and (
            t.price_change_h24_pct is None
        ):
            flags.append(
                "MISSING_MARKET_DATA: token claims "
                f"${claimed:,.0f} in FDV/market cap but reports zero "
                "24h volume and no 24h price change — no observable "
                "trading activity backs the claimed value."
            )
            total -= MISSING_MARKET_DATA_PENALTY

    if cap is not None:
        total = min(total, cap)
    return max(0.0, total)


def _score_liquidity(t: TokenSnapshot, flags: list[str], pos: list[str]) -> DimensionScore:
    notes: list[str] = []
    reserve = t.top_pool.reserve_usd if t.top_pool else None
    if reserve is None:
        notes.append("No pool liquidity data returned by the API.")
        return DimensionScore("liquidity", 20.0, notes=notes)
    notes.append(f"Top pool reserve: ${reserve:,.0f}.")
    if reserve >= 1_000_000:
        score = 95.0
        pos.append("Deep top-pool liquidity (>$1M reserve).")
    elif reserve >= 250_000:
        score = 75.0
    elif reserve >= 50_000:
        score = 45.0
        notes.append("Liquidity is workable but not deep.")
    elif reserve >= 10_000:
        score = 25.0
        flags.append(f"Thin liquidity: top pool holds only ${reserve:,.0f}.")
    else:
        score = 10.0
        flags.append(f"Extremely thin liquidity: top pool holds only ${reserve:,.0f}.")
    return DimensionScore("liquidity", score, notes=notes)


def _score_pool_age(t: TokenSnapshot, flags: list[str], pos: list[str]) -> DimensionScore:
    notes: list[str] = []
    age = t.top_pool.age_days if t.top_pool else None
    if age is None:
        notes.append("Pool creation date not returned by the API.")
        return DimensionScore("pool_age", 30.0, notes=notes)
    notes.append(f"Top pool age: {age:.1f} days.")
    if age >= 180:
        score = 95.0
        pos.append("Pool has survived 6+ months.")
    elif age >= 30:
        score = 75.0
    elif age >= 7:
        score = 50.0
        notes.append("Pool is young (1-4 weeks).")
    elif age >= 1:
        score = 30.0
        flags.append(f"Pool is only {age:.1f} days old — no track record.")
    else:
        score = 10.0
        flags.append("Pool was created less than 24 hours ago.")
    return DimensionScore("pool_age", score, notes=notes)


def _score_holders(t: TokenSnapshot, flags: list[str], pos: list[str]) -> DimensionScore:
    notes: list[str] = []
    top10 = t.top10_holder_pct
    if top10 is None:
        notes.append("Holder distribution not returned by the API.")
        return DimensionScore("holder_concentration", 35.0, notes=notes)
    notes.append(f"Top 10 holders control {top10:.1f}% of supply.")
    if t.holder_count is not None:
        notes.append(f"Holder count: {t.holder_count:,}.")
    if top10 < 20:
        score = 95.0
        pos.append("Supply is widely distributed (top 10 < 20%).")
    elif top10 < 40:
        score = 70.0
    elif top10 < 60:
        score = 45.0
        flags.append(f"Holder concentration is elevated: top 10 hold {top10:.1f}%.")
    else:
        score = 15.0
        flags.append(
            f"Severe holder concentration: top 10 hold {top10:.1f}% of supply — "
            "a small group can move or exit the market at will."
        )
    if t.holder_count is not None and t.holder_count < 200:
        flags.append(f"Very small holder base ({t.holder_count} holders).")
    return DimensionScore("holder_concentration", score, notes=notes)


def _score_market_activity(t: TokenSnapshot, flags: list[str], pos: list[str]) -> DimensionScore:
    notes: list[str] = []
    vol, mcap = t.volume_h24_usd, t.market_cap_usd
    if vol is None or mcap is None or mcap <= 0:
        notes.append("Volume/market-cap data incomplete.")
        return DimensionScore("market_activity", 35.0, notes=notes)
    turnover = vol / mcap
    notes.append(f"24h volume ${vol:,.0f} vs market cap ${mcap:,.0f} (turnover {turnover:.2%}).")
    if turnover >= 0.10:
        score = 90.0
        pos.append("Healthy trading activity relative to market cap.")
    elif turnover >= 0.03:
        score = 65.0
    elif turnover >= 0.005:
        score = 40.0
        notes.append("Trading activity is low relative to market cap.")
    else:
        score = 15.0
        flags.append("Near-zero trading activity relative to market cap.")
    return DimensionScore("market_activity", score, notes=notes)


def _score_trust(t: TokenSnapshot, flags: list[str], pos: list[str]) -> DimensionScore:
    notes: list[str] = []
    gt = t.gt_score
    if gt is None:
        notes.append("No GeckoTerminal trust score returned by the API.")
        return DimensionScore("trust_signals", 40.0, notes=notes)
    notes.append(f"GeckoTerminal trust score: {gt:.0f}/100.")
    if gt >= 70:
        score = 90.0
        pos.append("Strong trust score on GeckoTerminal.")
    elif gt >= 40:
        score = 60.0
    else:
        score = 25.0
        flags.append(f"Low trust score ({gt:.0f}/100) on GeckoTerminal.")
    return DimensionScore("trust_signals", score, notes=notes)


def score_token(t: TokenSnapshot) -> Verdict:
    flags: list[str] = []
    pos: list[str] = []
    dims = [
        _score_liquidity(t, flags, pos),
        _score_pool_age(t, flags, pos),
        _score_holders(t, flags, pos),
        _score_market_activity(t, flags, pos),
        _score_trust(t, flags, pos),
    ]
    total = sum(d.score * WEIGHTS[d.name] for d in dims)
    total = _apply_inconsistency_checks(t, total, flags)
    if total >= 75:
        band = "LOW"
    elif total >= 55:
        band = "MODERATE"
    elif total >= 35:
        band = "HIGH"
    else:
        band = "EXTREME"
    return Verdict(
        total_score=round(total, 1),
        band=band,
        dimensions=dims,
        red_flags=flags,
        positives=pos,
    )
