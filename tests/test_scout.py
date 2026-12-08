import unittest
from datetime import datetime, timezone
from pathlib import Path

from longtail_lens.pipeline import FixtureDataSource
from longtail_lens.render import render_scout_markdown
from longtail_lens.scout import run_scout

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
NOW = datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc)


class TestScout(unittest.TestCase):
    def setUp(self):
        src = FixtureDataSource.from_file(FIXTURES / "bundle_scout.json")
        self.brief = run_scout(src, now=NOW)

    def test_gate_outcomes(self):
        by_symbol = {c.token_symbol: c for c in self.brief.candidates}
        self.assertEqual(len(by_symbol), 4)
        self.assertTrue(by_symbol["NEWGEM"].accepted)
        self.assertFalse(by_symbol["FRESH"].accepted)
        self.assertTrue(any("too new" in r for r in by_symbol["FRESH"].reasons))
        self.assertFalse(by_symbol["DUST"].accepted)
        self.assertTrue(any("reserve below" in r for r in by_symbol["DUST"].reasons))
        self.assertFalse(by_symbol["QUIET"].accepted)
        self.assertTrue(any("volume below" in r for r in by_symbol["QUIET"].reasons))

    def test_accepted_candidate_gets_deep_check(self):
        accepted = [c for c in self.brief.candidates if c.accepted]
        self.assertEqual(len(accepted), 1)
        self.assertIsNotNone(accepted[0].report)
        self.assertEqual(accepted[0].report.token.symbol, "NEWGEM")

    def test_brief_renders(self):
        md = render_scout_markdown(self.brief)
        self.assertIn("# Scout Brief", md)
        self.assertIn("NEWGEM", md)
        self.assertIn("Data provided by [CoinGecko]", md)


if __name__ == "__main__":
    unittest.main()
