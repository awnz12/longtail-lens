import unittest
from datetime import datetime, timezone
from pathlib import Path

from longtail_lens.pipeline import FixtureDataSource, build_report

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
NOW = datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc)


class TestPipelineFixtures(unittest.TestCase):
    def test_bluechip_report(self):
        src = FixtureDataSource.from_file(FIXTURES / "bundle_bluechip.json")
        report = build_report(src, "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", now=NOW)
        t = report.token
        self.assertEqual(t.symbol, "JUP")
        self.assertEqual(t.holder_count, 812450)
        self.assertAlmostEqual(t.top10_holder_pct, 18.5)
        # All pools are kept on the snapshot (the inconsistency checks
        # scan every pool, not just the top one).
        self.assertGreaterEqual(len(t.pools), 2)
        self.assertIn(t.top_pool, t.pools)
        # Top pool = the deeper JUP/USDC pool, not JUP/SOL.
        self.assertIsNotNone(t.top_pool)
        self.assertEqual(t.top_pool.reserve_usd, 12_500_000)
        self.assertGreater(t.top_pool.age_days, 600)
        self.assertEqual(report.verdict.band, "LOW")
        self.assertGreaterEqual(report.verdict.total_score, 75)
        self.assertEqual(len(report.peers), 5)
        self.assertTrue(all(p.symbol != "JUP" for p in report.peers))
        self.assertIn("LOW risk profile", report.narrative)

    def test_newpool_report(self):
        src = FixtureDataSource.from_file(FIXTURES / "bundle_newpool.json")
        report = build_report(src, "PupM1111111111111111111111111111111111111111", now=NOW)
        v = report.verdict
        self.assertEqual(v.band, "EXTREME")
        joined = " ".join(v.red_flags)
        self.assertIn("Thin liquidity", joined)
        self.assertIn("Severe holder concentration", joined)
        self.assertAlmostEqual(report.token.top_pool.age_days, 1.58, places=1)


if __name__ == "__main__":
    unittest.main()
