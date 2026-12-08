import unittest

from longtail_lens.models import PoolInfo, TokenSnapshot
from longtail_lens.scoring import score_token


def make_token(**overrides) -> TokenSnapshot:
    base = dict(
        address="Addr111",
        name="Test",
        symbol="TST",
        coingecko_coin_id=None,
        price_usd=1.0,
        fdv_usd=10_000_000,
        market_cap_usd=10_000_000,
        volume_h24_usd=1_000_000,
        price_change_h24_pct=1.0,
        total_supply=10_000_000,
        holder_count=5000,
        top10_holder_pct=15.0,
        gt_score=80.0,
        description=None,
        top_pool=PoolInfo(
            address="Pool111", name="TST / SOL", reserve_usd=2_000_000,
            volume_h24_usd=500_000, created_at="2025-01-01T00:00:00Z",
            age_days=300.0, price_change_h24_pct=1.0,
        ),
    )
    base.update(overrides)
    return TokenSnapshot(**base)


class TestScoring(unittest.TestCase):
    def test_healthy_token_scores_low_risk(self):
        v = score_token(make_token())
        self.assertGreaterEqual(v.total_score, 75)
        self.assertEqual(v.band, "LOW")
        self.assertEqual(v.red_flags, [])

    def test_thin_liquidity_flagged(self):
        pool = PoolInfo("P", "TST / SOL", 18_400, 900, "2026-12-06T10:00:00Z", 1.6, 5.0)
        v = score_token(make_token(top_pool=pool))
        self.assertTrue(any("Thin liquidity" in f for f in v.red_flags))

    def test_brand_new_pool_flagged(self):
        pool = PoolInfo("P", "TST / SOL", 500_000, 900, "2026-12-07T12:00:00Z", 0.5, 5.0)
        v = score_token(make_token(top_pool=pool))
        self.assertTrue(any("less than 24 hours" in f for f in v.red_flags))

    def test_severe_concentration_flagged(self):
        v = score_token(make_token(top10_holder_pct=78.4, holder_count=143))
        self.assertTrue(any("Severe holder concentration" in f for f in v.red_flags))
        self.assertTrue(any("small holder base" in f for f in v.red_flags))

    def test_missing_data_is_penalized_not_invented(self):
        pool = PoolInfo("P", "TST / SOL", None, None, None, None, None)
        v = score_token(make_token(top_pool=pool, top10_holder_pct=None, gt_score=None,
                                   volume_h24_usd=None, market_cap_usd=None))
        self.assertLess(v.total_score, 55)
        dims = {d.name: d for d in v.dimensions}
        self.assertIn("No pool liquidity data", dims["liquidity"].notes[0])

    def test_worst_case_is_extreme(self):
        pool = PoolInfo("P", "TST / SOL", 5_000, 100, "2026-12-07T12:00:00Z", 0.5, 5.0)
        v = score_token(make_token(
            top_pool=pool, top10_holder_pct=90.0, holder_count=50,
            volume_h24_usd=100, gt_score=5.0))
        self.assertEqual(v.band, "EXTREME")


class TestInconsistencyChecks(unittest.TestCase):
    def test_extreme_pool_move_in_side_pool_caps_score(self):
        # Fake-USDT pattern: healthy-looking top pool, but a side pool
        # shows a +95 billion % 24h move — fabricated market data.
        top = PoolInfo("P1", "TST / SOL", 2_000_000, 500_000,
                       "2025-01-01T00:00:00Z", 300.0, 1.0)
        side = PoolInfo("P2", "TST / USDC", 1_668_558_742, 628_506_557,
                        "2026-11-30T16:46:49Z", 7.1, 95_325_377_213.0)
        v = score_token(make_token(top_pool=top, pools=[top, side]))
        self.assertTrue(any("EXTREME_POOL_MOVE" in f for f in v.red_flags))
        self.assertLessEqual(v.total_score, 34)
        self.assertEqual(v.band, "EXTREME")

    def test_large_but_credible_pool_move_not_flagged(self):
        pool = PoolInfo("P", "TST / SOL", 2_000_000, 500_000,
                        "2025-01-01T00:00:00Z", 300.0, 400.0)
        v = score_token(make_token(top_pool=pool, pools=[pool]))
        self.assertFalse(any("EXTREME_POOL_MOVE" in f for f in v.red_flags))
        self.assertEqual(v.band, "LOW")

    def test_fdv_reserve_mismatch_flagged_when_no_pools(self):
        # ETH-clone pattern: $28B claimed FDV, zero pools returned.
        v = score_token(make_token(
            fdv_usd=28_263_579_855, market_cap_usd=None,
            volume_h24_usd=0.0, price_change_h24_pct=None,
            top_pool=None, pools=[]))
        self.assertTrue(any("FDV_RESERVE_MISMATCH" in f for f in v.red_flags))
        self.assertEqual(v.band, "EXTREME")

    def test_high_fdv_reserve_ratio_alone_not_flagged(self):
        # JUP-like: FDV ~996x the top-pool reserve because most trading
        # is on CEXes. A ratio rule would false-positive here; the
        # absence-only mismatch rule must not fire.
        pool = PoolInfo("P", "JUP / USDC", 674_000, 9_800_000,
                        "2024-02-01T00:00:00Z", 994.0, 2.0)
        v = score_token(make_token(
            fdv_usd=671_600_000, market_cap_usd=671_600_000,
            volume_h24_usd=25_000_000, price_change_h24_pct=1.5,
            top10_holder_pct=None, gt_score=90.0,
            top_pool=pool, pools=[pool]))
        self.assertFalse(any("FDV_RESERVE_MISMATCH" in f for f in v.red_flags))
        self.assertFalse(any("MISSING_MARKET_DATA" in f for f in v.red_flags))
        self.assertFalse(any("EXTREME_POOL_MOVE" in f for f in v.red_flags))

    def test_missing_market_data_flagged(self):
        # Claims $50M, has a real pool, but zero volume and no token
        # price change at all.
        pool = PoolInfo("P", "TST / SOL", 500_000, 0, "2025-06-01T00:00:00Z", 190.0, None)
        v = score_token(make_token(
            fdv_usd=50_000_000, market_cap_usd=50_000_000,
            volume_h24_usd=0.0, price_change_h24_pct=None,
            top_pool=pool, pools=[pool]))
        self.assertTrue(any("MISSING_MARKET_DATA" in f for f in v.red_flags))
        self.assertFalse(any("FDV_RESERVE_MISMATCH" in f for f in v.red_flags))

    def test_missing_market_data_not_flagged_pyth_like(self):
        # PYTH-like: real (if modest) volume present; price change
        # missing alone must not fire the flag.
        pool = PoolInfo("P", "PYTH / SOL", 300_000, 120_000,
                        "2024-05-01T00:00:00Z", 580.0, -1.2)
        v = score_token(make_token(
            fdv_usd=900_000_000, market_cap_usd=612_000_000,
            volume_h24_usd=3_400_000, price_change_h24_pct=None,
            top_pool=pool, pools=[pool]))
        self.assertFalse(any("MISSING_MARKET_DATA" in f for f in v.red_flags))

    def test_small_claim_below_floor_not_penalized(self):
        # Below the $10M claimed-value floor the inconsistency penalties
        # do not apply even with no pools and no volume.
        v = score_token(make_token(
            fdv_usd=5_000_000, market_cap_usd=5_000_000,
            volume_h24_usd=0.0, price_change_h24_pct=None,
            top_pool=None, pools=[]))
        self.assertFalse(any("FDV_RESERVE_MISMATCH" in f for f in v.red_flags))
        self.assertFalse(any("MISSING_MARKET_DATA" in f for f in v.red_flags))


if __name__ == "__main__":
    unittest.main()
