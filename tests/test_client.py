import tempfile
import unittest
from pathlib import Path

from longtail_lens.client import ApiError, CoinGeckoClient
from longtail_lens.config import Config


def make_client(transport, cache_dir):
    cfg = Config(api_key="TESTKEY", plan="pro", cache_dir=Path(cache_dir), cache_ttl=300)
    return CoinGeckoClient(cfg, transport=transport, sleep=lambda s: None)


class TestClient(unittest.TestCase):
    def test_get_caches_and_sends_key_header(self):
        calls = []

        def transport(method, url, headers, params, body):
            calls.append((method, url, headers))
            return 200, {"data": {"ok": True}}

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            a = client.get("/onchain/networks/solana/tokens/X")
            b = client.get("/onchain/networks/solana/tokens/X")
            self.assertEqual(a, b)
            self.assertEqual(len(calls), 1)  # second call served from cache
            self.assertEqual(calls[0][2]["x-cg-pro-api-key"], "TESTKEY")
            self.assertNotIn("TESTKEY", calls[0][1])  # key never in URL

    def test_retries_on_429_then_succeeds(self):
        attempts = {"n": 0}

        def transport(method, url, headers, params, body):
            attempts["n"] += 1
            if attempts["n"] < 3:
                return 429, {"error": "rate limited"}
            return 200, {"data": 1}

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            self.assertEqual(client.get("/ping"), {"data": 1})
            self.assertEqual(attempts["n"], 3)

    def test_hard_error_raises_without_leaking_key(self):
        def transport(method, url, headers, params, body):
            return 400, {"error": "bad request"}

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            with self.assertRaises(ApiError) as ctx:
                client.get("/nope")
            self.assertNotIn("TESTKEY", str(ctx.exception))

    def test_retries_on_transport_timeout_then_succeeds(self):
        attempts = {"n": 0}

        def transport(method, url, headers, params, body):
            attempts["n"] += 1
            if attempts["n"] < 3:
                raise TimeoutError("The read operation timed out")
            return 200, {"data": 1}

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            self.assertEqual(client.get("/ping"), {"data": 1})
            self.assertEqual(attempts["n"], 3)

    def test_persistent_transport_failure_raises_without_leaking_key(self):
        def transport(method, url, headers, params, body):
            raise ConnectionError("connection reset by peer")

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            with self.assertRaises(ApiError) as ctx:
                client.get("/ping")
            self.assertNotIn("TESTKEY", str(ctx.exception))

    def test_post_is_not_cached(self):
        calls = {"n": 0}

        def transport(method, url, headers, params, body):
            calls["n"] += 1
            return 200, {"data": []}

        with tempfile.TemporaryDirectory() as td:
            client = make_client(transport, td)
            client.post("/onchain/megafilter", json_body={"filters": {}})
            client.post("/onchain/megafilter", json_body={"filters": {}})
            self.assertEqual(calls["n"], 2)


if __name__ == "__main__":
    unittest.main()
