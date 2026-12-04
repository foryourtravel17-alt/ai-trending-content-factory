import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from scripts.free_telegram_daily import build_post, preflight_destination, publish_daily_post, resolve_slot

class FreeTelegramDailyTests(unittest.TestCase):
    def test_three_slots_have_distinct_learning_posts(self):
        now = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
        posts = [build_post(now, slot) for slot in ("morning", "afternoon", "evening")]
        self.assertEqual(len(set(posts)), 3)
        self.assertTrue(all("Chart Drill" in post and "not financial advice" in post for post in posts))

    def test_slot_auto_uses_india_local_time(self):
        self.assertEqual(resolve_slot(datetime(2026, 12, 3, 2, 30, tzinfo=timezone.utc)), "morning")
        self.assertEqual(resolve_slot(datetime(2026, 12, 3, 7, 30, tzinfo=timezone.utc)), "afternoon")
        self.assertEqual(resolve_slot(datetime(2026, 12, 3, 13, 30, tzinfo=timezone.utc)), "evening")

    def test_delayed_scheduled_slot_outside_window_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            # 17:25 UTC is 22:55 Asia/Kolkata: too late for an afternoon
            # recovery event, even if GitHub starts the queued job hours late.
            delayed = datetime(2026, 12, 4, 17, 25, tzinfo=timezone.utc)
            with patch("scripts.free_telegram_daily.TOKEN", "token"), patch(
                "scripts.free_telegram_daily.api_request"
            ) as request:
                self.assertEqual(publish_daily_post(delayed, "afternoon", False, path), 0)
                request.assert_not_called()
                self.assertFalse(path.exists())

    def test_dry_run_does_not_send_or_mark_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            with patch("scripts.free_telegram_daily.TOKEN", "token"), patch("scripts.free_telegram_daily.api_request") as send:
                self.assertEqual(publish_daily_post(datetime(2026,12,3,2,30,tzinfo=timezone.utc), "morning", True, path), 0)
                send.assert_not_called()
                self.assertFalse(path.exists())

    def test_preflight_rejects_admin_without_explicit_post_permission(self):
        with patch("scripts.free_telegram_daily.TOKEN", "token"), patch(
            "scripts.free_telegram_daily.CHAT_ID", "@bullseye_theory"
        ), patch(
            "scripts.free_telegram_daily.api_request",
            side_effect=[
                {"id": 7},
                {"type": "channel"},
                {"status": "administrator"},
            ],
        ):
            with self.assertRaises(RuntimeError):
                preflight_destination()

    def test_duplicate_slot_is_blocked_after_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "state.json"
            with patch("scripts.free_telegram_daily.TOKEN", "token"), patch("scripts.free_telegram_daily.CHAT_ID", "@bullseye_theory"), patch(
                "scripts.free_telegram_daily.api_request", side_effect=[
                {"id": 7},
                {"type": "channel"},
                {"status": "administrator", "can_post_messages": True},
                {"message_id": 123},
            ]
            ) as send:
                now = datetime(2026,12,3,2,30,tzinfo=timezone.utc)
                self.assertEqual(publish_daily_post(now, "morning", False, path), 0)
                self.assertEqual(publish_daily_post(now, "morning", False, path), 0)
                self.assertEqual(send.call_count, 4)

if __name__ == "__main__":
    unittest.main()
