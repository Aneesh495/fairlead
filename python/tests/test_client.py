from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from fairlead.client import FairleadClient
from fairlead.models import Order, Quote, NBBO
from fairlead.scenarios import MarketScenarios
from fairlead import tui

class TestFairleadClientSDK(unittest.TestCase):
    def test_health_url_supports_ipv6_literals_and_other_hosts(self):
        for host, expected in (
            ("::1", "[::1]"),
            ("[::1]", "[::1]"),
            ("127.0.0.1", "127.0.0.1"),
            ("localhost", "localhost"),
        ):
            with self.subTest(host=host):
                client = FairleadClient(host, 8081)
                with patch("fairlead.client.urllib.request.urlopen") as request:
                    request.return_value.__enter__.return_value.read.return_value = b'{"ok": true}'
                    self.assertEqual(client.get_health(), {"ok": True})
                    self.assertEqual(
                        request.call_args.args[0].full_url,
                        f"http://{expected}:8081/api/v1/health",
                    )

    def test_sample_dashboard_does_not_present_live_or_certified_metrics(self):
        output = StringIO()
        with redirect_stdout(output):
            tui.render_dashboard("AAPL", 0)
        report = output.getvalue()
        self.assertIn("SIMULATED DATA", report)
        self.assertIn("ILLUSTRATIVE METRICS", report)
        self.assertIn("NBBO:", report)
        self.assertNotIn("SEC 15c3-5: 100% PASS", report)
        self.assertNotIn("Reg NMS: SYNCHRONIZED", report)

    def test_order_creation_and_defaults(self):
        o = Order(
            order_id="ORD-001",
            client_order_id="CL-001",
            symbol="NVDA",
            side="BUY",
            order_type="LIMIT",
            quantity=1500,
            limit_price=125.50
        )
        self.assertEqual(o.leaves_quantity, 1500)
        self.assertEqual(o.cum_quantity, 0)
        self.assertEqual(o.status, "NEW")

    def test_quote_spread_and_midpoint(self):
        q = Quote(
            venue="NASDAQ",
            symbol="MSFT",
            bid_price=410.10,
            bid_size=500,
            ask_price=410.12,
            ask_size=600
        )
        self.assertAlmostEqual(q.spread, 0.02, places=4)
        self.assertAlmostEqual(q.midpoint, 410.11, places=4)

    def test_scenario_synthesis_rejects_mixed_symbols(self):
        aapl, *_ = MarketScenarios.create_liquid_equities_quote_set("AAPL", 180.00)
        msft, *_ = MarketScenarios.create_liquid_equities_quote_set("MSFT", 410.00)
        with self.assertRaisesRegex(ValueError, "same symbol"):
            MarketScenarios.synthesize_nbbo([aapl, msft])

    def test_scenario_rejects_duplicate_venues_and_invalid_quote_values(self):
        from dataclasses import replace
        a, b, *_ = MarketScenarios.create_liquid_equities_quote_set()
        for quote, reason in ((replace(b, venue=a.venue), "unique venue"),
                              (replace(b, bid_price=float("nan")), "price"),
                              (replace(b, ask_price=float("inf")), "price"),
                              (replace(b, bid_size=-1), "size"),
                              (replace(b, ask_size=True), "size"),
                              (replace(b, ask_size=2.5), "size")):
            with self.subTest(quote=quote), self.assertRaisesRegex(ValueError, reason):
                MarketScenarios.synthesize_nbbo([a, quote])
        result = MarketScenarios.synthesize_nbbo([a,b])
        self.assertEqual(result.best_bid_size, a.bid_size + b.bid_size)

    def test_scenario_synthesis(self):
        quotes = MarketScenarios.create_liquid_equities_quote_set("AAPL", 180.00)
        nbbo = MarketScenarios.synthesize_nbbo(quotes)

        self.assertAlmostEqual(nbbo.best_bid_price, 179.99, places=2)
        self.assertAlmostEqual(nbbo.best_ask_price, 180.01, places=2)
        self.assertFalse(nbbo.is_locked)
        self.assertFalse(nbbo.is_crossed)
        self.assertIn("NASDAQ", nbbo.best_bid_venues)
        self.assertIn("BATS", nbbo.best_bid_venues)
        self.assertIn("EDGA", nbbo.best_bid_venues)

if __name__ == "__main__":
    unittest.main()
