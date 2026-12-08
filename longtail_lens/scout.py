"""Scout mode: screen new Solana pools through an explicit gate, then run
the survivors through the same DD pipeline as check mode.

Live mode queries the CoinGecko Onchain Megafilter endpoint (Analyst plan).
Fixture mode feeds the same gate from a saved Megafilter-shaped payload, so
the full flow is testable offline.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from .models import ScoutBrief, ScoutCandidate
from .pipeline import DataSource, _parse_pool, build_report

# Gate rules — explicit and conservative.
MIN_RESERVE_USD = 25_000
MIN_VOLUME_H24_USD = 10_000
MIN_AGE_DAYS = 1.0
MAX_AGE_DAYS = 30.0
MAX_ABS_PRICE_CHANGE_H24 = 80.0  # % — skip pools that already went parabolic

FILTER_SUMMARY = (
    f"pool age {MIN_AGE_DAYS:.0f}-{MAX_AGE_DAYS:.0f} days, reserve >= "
    f"${MIN_RESERVE_USD:,}, 24h volume >= ${MIN_VOLUME_H24_USD:,}, "
    f"|24h price change| <= {MAX_ABS_PRICE_CHANGE_H24:.0f}%"
)


def megafilter_params() -> dict:
    """Query params for GET /onchain/pools/megafilter (Analyst plan).

    Schema verified against the live API on 2026-12-08: the endpoint is a
    GET with query parameters — an earlier POST /onchain/megafilter
    JSON-body shape returns 404. Pool age is expressed in hours
    (pool_created_hour_min/max). The gate below re-applies every rule
    locally regardless of what the endpoint returns, so results stay
    trustworthy.
    """
    return {
        "networks": "solana",
        "reserve_in_usd_min": MIN_RESERVE_USD,
        "h24_volume_usd_min": MIN_VOLUME_H24_USD,
        "pool_created_hour_min": int(MIN_AGE_DAYS * 24),
        "pool_created_hour_max": int(MAX_AGE_DAYS * 24),
        "sort": "reserve_in_usd_desc",
        "include": "base_token",
        "page": 1,
    }


def gate(pool, token_address: str, symbol: str) -> ScoutCandidate:
    reasons: list[str] = []
    ok = True
    if pool.age_days is None:
        ok = False
        reasons.append("pool creation date unknown")
    elif pool.age_days < MIN_AGE_DAYS:
        ok = False
        reasons.append(f"pool too new ({pool.age_days:.1f}d < {MIN_AGE_DAYS:.0f}d)")
    elif pool.age_days > MAX_AGE_DAYS:
        ok = False
        reasons.append(f"pool older than the scout window ({pool.age_days:.0f}d)")
    else:
        reasons.append(f"pool age {pool.age_days:.1f}d inside the scout window")
    if pool.reserve_usd is None or pool.reserve_usd < MIN_RESERVE_USD:
        ok = False
        reasons.append(f"reserve below ${MIN_RESERVE_USD:,} ({pool.reserve_usd})")
    else:
        reasons.append(f"reserve ${pool.reserve_usd:,.0f} passes")
    if pool.volume_h24_usd is None or pool.volume_h24_usd < MIN_VOLUME_H24_USD:
        ok = False
        reasons.append(f"24h volume below ${MIN_VOLUME_H24_USD:,} ({pool.volume_h24_usd})")
    else:
        reasons.append(f"24h volume ${pool.volume_h24_usd:,.0f} passes")
    if pool.price_change_h24_pct is not None and abs(pool.price_change_h24_pct) > MAX_ABS_PRICE_CHANGE_H24:
        ok = False
        reasons.append(f"24h move {pool.price_change_h24_pct:+.0f}% already extreme")
    return ScoutCandidate(
        pool=pool, token_address=token_address, token_symbol=symbol,
        accepted=ok, reasons=reasons,
    )


def _token_of_pool(item: dict) -> tuple[str, str]:
    rel = ((item.get("relationships") or {}).get("base_token") or {}).get("data") or {}
    token_id = str(rel.get("id") or "")
    address = token_id.split("_", 1)[1] if "_" in token_id else token_id
    name = str((item.get("attributes") or {}).get("name") or "")
    symbol = name.split("/")[0].strip() if name else "?"
    return address, symbol


def run_scout(
    source: DataSource,
    now: Optional[datetime] = None,
    deep_check_limit: int = 3,
) -> ScoutBrief:
    now = now or datetime.now(timezone.utc)
    payload = source.megafilter(megafilter_params())
    candidates: list[ScoutCandidate] = []
    deep_checked = 0
    for item in payload.get("data") or []:
        pool = _parse_pool(item, now)
        token_address, symbol = _token_of_pool(item)
        cand = gate(pool, token_address, symbol)
        if cand.accepted and deep_checked < deep_check_limit:
            try:
                cand.report = build_report(source, token_address, now=now)
                deep_checked += 1
            except Exception:
                cand.reasons.append("deep DD check failed (data unavailable)")
        candidates.append(cand)
    return ScoutBrief(
        generated_at=now.strftime("%Y-%m-%d %H:%M UTC"),
        candidates=candidates,
        filter_summary=FILTER_SUMMARY,
    )
