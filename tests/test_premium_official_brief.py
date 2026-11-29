import tempfile
import unittest
from pathlib import Path
from PIL import Image
from agents.premium_brief_card import render_official_brief
from datetime import datetime, timezone, timedelta

from scripts.premium_official_brief import parse_feed, build_context, select_candidates, FEEDS
from urllib.parse import urlparse
from unittest.mock import patch


class PremiumOfficialBriefTests(unittest.TestCase):
    def test_parse_sebi_rss_item(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>SEBI issues market governance circular</title><link>https://www.sebi.gov.in/legal/circular.html</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        items = parse_feed(xml, "SEBI", {"sebi.gov.in", "www.sebi.gov.in"}, now)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "SEBI")

    def test_reject_untrusted_host(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>Market circular</title><link>https://example.com/fake</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        self.assertEqual(parse_feed(xml, "SEBI", {"sebi.gov.in", "www.sebi.gov.in"}, now), [])

    def test_reject_stale_item(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        old = now - timedelta(days=5)
        date = old.strftime("%a, %d %b %Y %H:%M:%S GMT")
        xml = f"""<rss><channel><item><title>Market circular</title><link>https://www.sebi.gov.in/legal/circular.html</link><pubDate>{date}</pubDate></item></channel></rss>""".encode()
        self.assertEqual(parse_feed(xml, "SEBI", {"sebi.gov.in"}, now), [])

    def test_rbi_irrelevant_item_filtered(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>RBI tender for office furniture</title><link>https://rbi.org.in/tender</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        self.assertEqual(parse_feed(xml, "RBI", {"rbi.org.in"}, now), [])

    def test_rbi_market_item_kept(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>RBI monetary policy notification</title><link>https://rbi.org.in/notification</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        items = parse_feed(xml, "RBI", {"rbi.org.in"}, now)
        self.assertEqual(len(items), 1)
        self.assertIn("central-bank", build_context(items[0]))

    def test_sebi_regulatory_context_is_cautious(self):
        item = {"source": "SEBI", "title": "New governance framework circular"}
        self.assertIn("effective dates", build_context(item))
        self.assertNotIn("buy", build_context(item).lower())

    def test_atom_feed_supported(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>SEBI circular on securities market</title><link href="https://www.sebi.gov.in/legal/circular.html"/><updated>2026-11-29T10:00:00Z</updated></entry></feed>"""
        items = parse_feed(xml, "SEBI", {"sebi.gov.in", "www.sebi.gov.in"}, now)
        self.assertEqual(len(items), 1)

    def test_original_card_dimensions(self):
        item = {
            "source": "SEBI", "title": "Official securities market update",
            "context": "Check the official source for scope and effective dates.",
            "published_label": "29 Nov 2026, 10:00 UTC",
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = render_official_brief(item, Path(tmp) / "brief.png")
            with Image.open(path) as image:
                self.assertEqual(image.size, (1080, 1350))

    def test_daily_cap_counts_ambiguous_delivery_and_limits_new_items(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        fresh = [{"id": str(i)} for i in range(5)]
        state = {"items": {
            "a": {"status": "published", "published_at_utc": now.isoformat()},
            "b": {"status": "unknown", "started_at": now.isoformat()},
            "c": {"status": "sending", "started_at": now.isoformat()},
            "d": {"status": "failed", "started_at": now.isoformat()},
        }}
        # Three successful/ambiguous sends count toward the seven-alert daily ceiling.
        self.assertEqual(len(select_candidates(fresh, state, now)), 2)

    def test_daily_cap_stops_after_seven_official_alerts(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        state = {"items": {
            str(i): {"status": "published", "published_at_utc": now.isoformat()}
            for i in range(7)
        }}
        self.assertEqual(select_candidates([{"id": "new"}], state, now), [])

    def test_nse_corporate_rss_item_is_accepted_from_official_archive_host(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>ABC Limited - Financial Results for quarter ended September 2026</title><link>https://nsearchives.nseindia.com/corporate/abc-results.pdf</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        items = parse_feed(xml, "NSE Financial Results", {"nsearchives.nseindia.com", "archives.nseindia.com"}, now)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "NSE Financial Results")

    def test_nse_financial_results_context_is_not_a_recommendation(self):
        context = build_context({"source": "NSE Financial Results", "title": "Quarterly results"})
        self.assertIn("revenue", context)
        self.assertIn("not a valuation", context)

    def test_nse_rss_registry_uses_official_archive_hosts(self):
        nse_feeds = [feed for feed in FEEDS if feed[0].startswith("NSE ")]
        self.assertGreaterEqual(len(nse_feeds), 7)
        for _, url, hosts in nse_feeds:
            self.assertIn(urlparse(url).hostname, hosts)
            self.assertTrue(url.startswith("https://"))

    def test_nse_main_site_links_are_allowed(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>Exchange circular</title><link>https://www.nseindia.com/circulars/example</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        items = parse_feed(xml, "NSE Circulars", {"nsearchives.nseindia.com", "archives.nseindia.com", "www.nseindia.com", "nseindia.com"}, now)
        self.assertEqual(len(items), 1)

    def test_same_official_link_has_same_dedupe_key_across_categories(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        link = "https://nsearchives.nseindia.com/corporate/filing.pdf"
        xml = f"""<rss><channel><item><title>ABC Limited filing</title><link>{link}</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>""".encode()
        first = parse_feed(xml, "NSE Announcements", {"nsearchives.nseindia.com"}, now)[0]
        second = parse_feed(xml, "NSE Financial Results", {"nsearchives.nseindia.com"}, now)[0]
        self.assertEqual(first["id"], second["id"])

    def test_nse_feeds_are_not_fetched_without_written_permission_flag(self):
        now = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
        xml = b"""<rss><channel><item><title>SEBI market governance circular</title><link>https://www.sebi.gov.in/legal/circular.html</link><pubDate>Sun, 29 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
        class Response:
            content = xml
            def raise_for_status(self):
                return None
        with patch.dict("os.environ", {"NSE_RSS_PREMIUM_REUSE_APPROVED": "false"}, clear=False):
            with patch("scripts.premium_official_brief.requests.get", return_value=Response()) as get:
                from scripts.premium_official_brief import fetch_items
                items = fetch_items(now=now)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "SEBI")
        self.assertEqual(get.call_count, 2)


if __name__ == "__main__":
    unittest.main()
