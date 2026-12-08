"""Configuration for Long-Tail Lens.

Values come from environment variables (optionally via a local .env file).
The API key is only ever read from the environment — never hard-coded,
never logged, never written to disk by this package.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader (KEY=VALUE lines). Existing env vars win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip())


@dataclass(frozen=True)
class Config:
    api_key: str | None
    plan: str  # "pro" | "demo"
    cache_dir: Path
    cache_ttl: int  # seconds

    @property
    def base_url(self) -> str:
        if self.plan == "demo":
            return "https://api.coingecko.com/api/v3"
        return "https://pro-api.coingecko.com/api/v3"

    @property
    def key_header(self) -> str:
        if self.plan == "demo":
            return "x-cg-demo-api-key"
        return "x-cg-pro-api-key"

    def require_key(self) -> str:
        if not self.api_key:
            raise RuntimeError(
                "CG_API_KEY is not set. Copy .env.example to .env and add your "
                "CoinGecko API key, or run in offline fixture mode (--fixture)."
            )
        return self.api_key


def load_config(env: dict | None = None) -> Config:
    if env is None:
        _load_dotenv(Path.cwd() / ".env")
        env = os.environ
    plan = (env.get("CG_API_PLAN") or "pro").strip().lower()
    if plan not in ("pro", "demo"):
        raise ValueError(f"CG_API_PLAN must be 'pro' or 'demo', got {plan!r}")
    return Config(
        api_key=(env.get("CG_API_KEY") or "").strip() or None,
        plan=plan,
        cache_dir=Path(env.get("CG_CACHE_DIR") or ".cache"),
        cache_ttl=int(env.get("CG_CACHE_TTL") or "300"),
    )
