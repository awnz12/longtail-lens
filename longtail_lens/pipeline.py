"""Data pipeline: fetch CoinGecko payloads -> normalize -> score -> report.

A DataSource supplies raw API-shaped payloads. LiveDataSource talks to the
CoinGecko REST API through CoinGeckoClient; FixtureDataSource reads saved
payloads from a JSON bundle so the whole pipeline runs (and is tested)
offline, with zero API calls.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Protocol

from .client import CoinGeckoClient
from .models import CategoryPeer, DDReport, PoolInfo, TokenSnapshot
from .narrative import build_narrative
from .scoring import score_token

NETWORK = "solana"


class DataSource(Protocol):
    def get_token(self, address: str) -> dict: ...
    def get_info(self, address: str) -> dict: ...
    def get_pools(self, address: str) -> dict: ...
    def get_peers(self, category_slug: str) -> list: ...
    def megafilter(self, params: dict) -> dict: ...


class LiveDataSource:
    def __init__(self, client: CoinGeckoClient, network: str = NETWORK):
        self.client = client
        self.network = network

    def get_token(self, address: str) -> dict:
        return self.client.get(f"/onchain/networks/{self.network}/tokens/{address}")

    def get_info(self, address: str) -> dict:
        return self.client.get(f"/onchain/networks/{self.network}/tokens/{address}/info")

    def get_pools(self, address: str) -> dict:
        return self.client.get(
            f"/onchain/networks/{self.network}/tokens/{address}/pools",
            params={"page": 1},
        )

    def get_peers(self, category_slug: str) -> list:
        data = self.client.get(
            "/coins/markets",
            params={
                "vs_currency": "usd",
                "category": category_slug,
                "per_page": 5,
                "order": "market_cap_desc",
            },
        )
        return data if isinstance(data, list) else []

    def megafilter(self, params: dict) -> dict:
        return self.client.get("/onchain/pools/megafilter", params=params)


class FixtureDataSource:
    """Reads a bundle: {"token": ..., "info": ..., "pools": ..., "peers": [...],
    "megafilter": ...} — payloads in real CoinGecko API shape."""

    def __init__(self, bundle: dict):
        self.bundle = bundle

    @classmethod
    def from_file(cls, path: Path) -> "FixtureDataSource":
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    def get_token(self, address: str) -> dict:
        return self.bundle.get("token") or {}

    def get_info(self, address: str) -> dict:
        return self.bundle.get("info") or {}

    def get_pools(self, address: str) -> dict:
        return self.bundle.get("pools") or {}

    def get_peers(self, category_slug: str) -> list:
        return self.bundle.get("peers") or []

    def megafilter(self, params: dict) -> dict:
        return self.bundle.get("megafilter") or {}


# -- normalization helpers ---------------------------------------------------

def _f(value: Any) -> Optional[float]:
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_pool(item: dict, now: datetime) -> PoolInfo:
    attrs = item.get("attributes") or {}
    created = attrs.get("pool_created_at")
    age_days: Optional[float] = None
    if created:
        try:
            dt = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            age_days = max(0.0, (now - dt).total_seconds() / 86400.0)
        except ValueError:
            age_days = None
    pool_id = str(item.get("id") or "")
    address = pool_id.split("_", 1)[1] if "_" in pool_id else pool_id
    return PoolInfo(
        address=address,
        name=str(attrs.get("name") or ""),
        reserve_usd=_f(attrs.get("reserve_in_usd")),
        volume_h24_usd=_f((attrs.get("volume_usd") or {}).get("h24")),
        created_at=created,
        age_days=age_days,
        price_change_h24_pct=_f((attrs.get("price_change_percentage") or {}).get("h24")),
    )


def normalize_token(
    address: str,
    token_payload: dict,
    info_payload: dict,
    pools_payload: dict,
    now: Optional[datetime] = None,
) -> TokenSnapshot:
    now = now or datetime.now(timezone.utc)
    data = token_payload.get("data") or {}
    attrs = data.get("attributes") or {}
    holders = attrs.get("holders") or {}
    distribution = holders.get("distribution_percentage") or {}

    pools = [_parse_pool(item, now) for item in (pools_payload.get("data") or [])]
    top_pool = None
    if pools:
        top_pool = max(pools, key=lambda p: p.reserve_usd or 0.0)

    info_attrs = (info_payload.get("data") or {}).get("attributes") or {}

    return TokenSnapshot(
        address=str(attrs.get("address") or address),
        name=str(attrs.get("name") or "Unknown"),
        symbol=str(attrs.get("symbol") or "?"),
        coingecko_coin_id=attrs.get("coingecko_coin_id"),
        price_usd=_f(attrs.get("price_usd")),
        fdv_usd=_f(attrs.get("fdv_usd")),
        market_cap_usd=_f(attrs.get("market_cap_usd")),
        volume_h24_usd=_f((attrs.get("volume_usd") or {}).get("h24")),
        price_change_h24_pct=_f((attrs.get("price_change_percentage") or {}).get("h24")),
        total_supply=_f(attrs.get("total_supply")),
        holder_count=holders.get("count"),
        top10_holder_pct=_f(distribution.get("top_10")),
        gt_score=_f(info_attrs.get("gt_score")),
        description=(info_attrs.get("description") or None),
        categories=list(info_attrs.get("categories") or []),
        top_pool=top_pool,
        pools=pools,
        sources={
            "identity_market": f"GET /onchain/networks/{NETWORK}/tokens/{{address}}",
            "trust": f"GET /onchain/networks/{NETWORK}/tokens/{{address}}/info",
            "liquidity": f"GET /onchain/networks/{NETWORK}/tokens/{{address}}/pools",
            "holders": f"GET /onchain/networks/{NETWORK}/tokens/{{address}} (holders distribution)",
            "peers": "GET /coins/markets?category={category}",
        },
    )


def normalize_peers(raw: list) -> list[CategoryPeer]:
    peers = []
    for item in raw or []:
        peers.append(
            CategoryPeer(
                name=str(item.get("name") or ""),
                symbol=str(item.get("symbol") or "").upper(),
                market_cap_usd=_f(item.get("market_cap")),
                price_change_h24_pct=_f(item.get("price_change_percentage_24h")),
            )
        )
    return peers


def build_report(
    source: DataSource,
    address: str,
    now: Optional[datetime] = None,
) -> DDReport:
    now = now or datetime.now(timezone.utc)
    token_payload = source.get_token(address)
    info_payload: dict = {}
    pools_payload: dict = {}
    try:
        info_payload = source.get_info(address)
    except Exception:
        info_payload = {}
    try:
        pools_payload = source.get_pools(address)
    except Exception:
        pools_payload = {}

    snapshot = normalize_token(address, token_payload, info_payload, pools_payload, now=now)

    peers: list[CategoryPeer] = []
    if snapshot.categories:
        try:
            peers = normalize_peers(source.get_peers(snapshot.categories[0]))
        except Exception:
            peers = []
    # Never compare the token against itself in the peer table.
    peers = [p for p in peers if p.symbol != snapshot.symbol][:5]

    verdict = score_token(snapshot)
    report = DDReport(
        token=snapshot,
        peers=peers,
        verdict=verdict,
        generated_at=now.strftime("%Y-%m-%d %H:%M UTC"),
    )
    report.narrative = build_narrative(report)
    return report
