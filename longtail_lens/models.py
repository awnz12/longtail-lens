"""Structured data model for a due-diligence report.

Every field traces back to a specific CoinGecko API response. Missing data
is represented as None and surfaced explicitly in the memo — never guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class PoolInfo:
    address: str
    name: str
    reserve_usd: Optional[float]
    volume_h24_usd: Optional[float]
    created_at: Optional[str]  # ISO timestamp from the API
    age_days: Optional[float]
    price_change_h24_pct: Optional[float]


@dataclass
class TokenSnapshot:
    address: str
    name: str
    symbol: str
    coingecko_coin_id: Optional[str]
    price_usd: Optional[float]
    fdv_usd: Optional[float]
    market_cap_usd: Optional[float]
    volume_h24_usd: Optional[float]
    price_change_h24_pct: Optional[float]
    total_supply: Optional[float]
    holder_count: Optional[int]
    top10_holder_pct: Optional[float]  # % of supply held by top 10 holders
    gt_score: Optional[float]
    description: Optional[str]
    categories: list[str] = field(default_factory=list)
    top_pool: Optional[PoolInfo] = None
    pools: list[PoolInfo] = field(default_factory=list)  # all pools, top_pool is the largest
    sources: dict[str, str] = field(default_factory=dict)  # section -> endpoint


@dataclass
class CategoryPeer:
    name: str
    symbol: str
    market_cap_usd: Optional[float]
    price_change_h24_pct: Optional[float]


@dataclass
class DimensionScore:
    name: str
    score: float  # 0..100
    max_score: float = 100.0
    notes: list[str] = field(default_factory=list)


@dataclass
class Verdict:
    total_score: float  # 0..100
    band: str  # LOW / MODERATE / HIGH / EXTREME (risk profile)
    dimensions: list[DimensionScore] = field(default_factory=list)
    red_flags: list[str] = field(default_factory=list)
    positives: list[str] = field(default_factory=list)


@dataclass
class DDReport:
    token: TokenSnapshot
    peers: list[CategoryPeer]
    verdict: Verdict
    narrative: str = ""
    generated_at: str = ""
    network: str = "solana"


@dataclass
class ScoutCandidate:
    pool: PoolInfo
    token_address: str
    token_symbol: str
    accepted: bool
    reasons: list[str] = field(default_factory=list)
    report: Optional[DDReport] = None


@dataclass
class ScoutBrief:
    generated_at: str
    candidates: list[ScoutCandidate]
    filter_summary: str = ""
