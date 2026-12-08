import unittest
from datetime import datetime, timezone
from pathlib import Path

from longtail_lens.pipeline import FixtureDataSource, build_report
from longtail_lens.render import render_html, render_markdown

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
NOW = datetime(2026, 12, 8, 0, 0, tzinfo=timezone.utc)


class TestRender(unittest.TestCase):
    def setUp(self):
        src = FixtureDataSource.from_file(FIXTURES / "bundle_bluechip.json")
        self.report = build_report(src, "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN", now=NOW)

    def test_markdown_structure_and_attribution(self):
        md = render_markdown(self.report)
        self.assertIn("# DD Memo — Jupiter (JUP)", md)
        self.assertIn("## Score breakdown", md)
        self.assertIn("## Category peers", md)
        self.assertIn("Data provided by [CoinGecko]", md)
        self.assertIn("not financial advice", md)
        # Endpoint traceability is present.
        self.assertIn("/onchain/networks/solana/tokens/", md)

    def test_html_is_standalone(self):
        page = render_html(self.report)
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertIn("CoinGecko", page)


if __name__ == "__main__":
    unittest.main()
