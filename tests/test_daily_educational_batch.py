import json
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.send_daily_educational_batch import eligible_reels, format_approval_message


class DailyEducationalBatchTests(unittest.TestCase):
    def write_metadata(self, output, content_id, created_at):
        metadata = {
            "content_id": content_id,
            "status": "pending_approval",
            "created_at": created_at.isoformat(),
            "human_approval_required": True,
            "approval": {"required": True, "status": "pending", "mode": "human_review"},
            "safety_check": {"passed": True},
            "topic": {"title": f"Title {content_id}"},
            "script": {"hook": "Original educational hook"},
            "video_content_id": content_id,
            "video_url": f"https://project.supabase.co/storage/v1/object/public/REELS/reels/{content_id}.mp4",
        }
        (output / f"{content_id}.json").write_text(json.dumps(metadata), encoding="utf-8")
        return {
            "content_type": "educational_reel",
            "content_id": content_id,
            "status": "pending_approval",
            "approval_status": "pending",
            "human_approval_required": True,
            "created_at": created_at.isoformat(),
            "publishing": {},
        }

    def test_collects_only_current_day_safe_pending_reels(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            now = datetime(2026, 11, 30, 6, 30, tzinfo=timezone.utc)
            current = datetime(2026, 11, 30, 4, 55, tzinfo=timezone.utc)
            stale = now - timedelta(hours=10)
            signals = {
                "draft_one": self.write_metadata(output, "draft_one", current),
                "draft_old": self.write_metadata(output, "draft_old", stale),
                "draft_sent": self.write_metadata(output, "draft_sent", current),
            }
            signals["draft_sent"]["publishing"]["telegram_dm"] = {"status": "sent", "message_id": 12}
            signals["draft_unsafe"] = self.write_metadata(output, "draft_unsafe", current)
            unsafe_path = output / "draft_unsafe.json"
            unsafe = json.loads(unsafe_path.read_text(encoding="utf-8"))
            unsafe["safety_check"]["passed"] = False
            unsafe_path.write_text(json.dumps(unsafe), encoding="utf-8")
            items = eligible_reels(signals, output, now)
            self.assertEqual([item["content_id"] for item in items], ["draft_one"])

    def test_single_message_contains_one_approve_all_and_reject_all_decision(self):
        items = [{
            "content_id": "draft_one",
            "title": "Risk management basics",
            "hook": "Start with the risk",
            "video_url": "https://project.supabase.co/storage/v1/object/public/REELS/reels/draft_one.mp4",
            "created_at": "2026-11-30T04:55:00+00:00",
        }]
        message, keyboard = format_approval_message("20261130", items, "2026-11-30")
        self.assertIn("Daily Free Reel Approval", message)
        self.assertIn("Preview Reel 1", message)
        self.assertEqual(len(keyboard["inline_keyboard"]), 1)
        self.assertEqual(len(keyboard["inline_keyboard"][0]), 2)
        self.assertEqual(keyboard["inline_keyboard"][0][0]["callback_data"], "reel_batch_approve:20261130")
        self.assertEqual(keyboard["inline_keyboard"][0][1]["callback_data"], "reel_batch_reject:20261130")


if __name__ == "__main__":
    unittest.main()
