"""CoinGecko REST client: auth header, retry/backoff, local JSON cache.

Transport is injectable so tests and fixture mode never touch the network.
Only HTTP 200 responses are cached. The API key is sent as a header and is
never included in cache keys, logs, or error messages.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

from .config import Config

# transport(method, url, headers, params, json_body) -> (status, parsed_json)
Transport = Callable[
    [str, str, dict, Optional[dict], Optional[dict]], Tuple[int, Any]
]


class ApiError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"CoinGecko API error {status}: {message}")
        self.status = status


def _urllib_transport(method, url, headers, params, json_body):
    if params:
        from urllib.parse import urlencode

        url = f"{url}?{urlencode(params)}"
    data = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        headers = {**headers, "Content-Type": "application/json"}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read().decode("utf-8"))
        except Exception:
            body = {}
        return e.code, body


class CoinGeckoClient:
    def __init__(
        self,
        config: Config,
        transport: Optional[Transport] = None,
        sleep: Callable[[float], None] = time.sleep,
        max_retries: int = 4,
    ):
        self.config = config
        self.transport = transport or _urllib_transport
        self.sleep = sleep
        self.max_retries = max_retries

    # -- cache ---------------------------------------------------------
    def _cache_path(self, method: str, path: str, params, json_body) -> Path:
        raw = json.dumps(
            {"m": method, "p": path, "q": params or {}, "b": json_body or {}},
            sort_keys=True,
        )
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]
        return self.config.cache_dir / f"{digest}.json"

    def _cache_read(self, cache_file: Path) -> Any | None:
        try:
            if not cache_file.exists():
                return None
            age = time.time() - cache_file.stat().st_mtime
            if age > self.config.cache_ttl:
                return None
            return json.loads(cache_file.read_text(encoding="utf-8"))
        except Exception:
            return None

    def _cache_write(self, cache_file: Path, payload: Any) -> None:
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(payload), encoding="utf-8")
        except Exception:
            pass  # cache is best-effort only

    # -- requests --------------------------------------------------------
    def request(
        self,
        method: str,
        path: str,
        params: Optional[dict] = None,
        json_body: Optional[dict] = None,
        use_cache: bool = True,
    ) -> Any:
        cache_file = self._cache_path(method, path, params, json_body)
        if use_cache and method == "GET":
            cached = self._cache_read(cache_file)
            if cached is not None:
                return cached

        key = self.config.require_key()
        headers = {self.config.key_header: key, "Accept": "application/json"}
        url = f"{self.config.base_url}{path}"

        delay = 1.0
        last_status, last_body = 0, {}
        for attempt in range(self.max_retries + 1):
            try:
                status, body = self.transport(method, url, headers, params, json_body)
            except OSError as e:
                # Transport-level failure (timeout, connection reset, DNS):
                # no HTTP status was received. These are transient in
                # practice, so they get the same backoff/retry treatment as
                # 429/5xx instead of crashing the caller. The exception text
                # never contains the API key (it travels in a header).
                if attempt < self.max_retries:
                    self.sleep(delay)
                    delay *= 2
                    continue
                raise ApiError(0, f"transport error: {type(e).__name__}") from e
            if status == 200:
                if method == "GET":
                    self._cache_write(cache_file, body)
                return body
            last_status, last_body = status, body
            if status in (429, 500, 502, 503, 504) and attempt < self.max_retries:
                self.sleep(delay)
                delay *= 2
                continue
            break
        msg = ""
        if isinstance(last_body, dict):
            msg = str(last_body.get("error") or last_body.get("status") or "")[:200]
        raise ApiError(last_status, msg or "request failed")

    def get(self, path: str, params: Optional[dict] = None) -> Any:
        return self.request("GET", path, params=params)

    def post(self, path: str, json_body: dict) -> Any:
        return self.request("POST", path, json_body=json_body, use_cache=False)
