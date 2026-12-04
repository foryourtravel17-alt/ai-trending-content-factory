import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from unittest.mock import patch

from src.telegram_delivery import TelegramDeliveryUnknown
from scripts.premium_telegram import DISCLAIMER, LESSONS, build_chart, build_post, load_publish_state, main, save_publish_state


class PremiumTelegramTests(unittest.TestCase):
    def test_cli_entrypoint_resolves_shared_src_package(self):
        repository_root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            environment = os.environ.copy()
            environment.pop("PYTHONPATH", None)
            environment.update({
                "DRY_RUN": "true",
                "PREMIUM_TELEGRAM_AUTOPUBLISH": "false",
                "PREMIUM_CHART_PATH": str(Path(tmp) / "entrypoint-chart.png"),
            })
            completed = subprocess.run(
                [sys.executable, str(repository_root / "scripts" / "premium_telegram.py")],
                cwd=repository_root,
                env=environment,
                capture_output=True,
                text=True,
                timeout=30,
            )
        self.assertEqual(completed.returncode, 0, msg=completed.stderr)
        self.assertIn("DRY RUN: no Telegram API request made.", completed.stdout)

    def test_build_post_contains_brand_lesson_and_disclaimer(self):
        post = build_post(0)
        self.assertIn("BULLSEYE THEORY | PREMIUM RESEARCH NOTE", post)
        self.assertIn(LESSONS[0]["title"], post)
        self.assertIn(DISCLAIMER, post)
        self.assertLessEqual(len(post), 1024)

    def test_all_rotating_lessons_fit_telegram_caption_limit_and_keep_disclaimer(self):
        for index in range(len(LESSONS)):
            with self.subTest(index=index):
                post = build_post(index)
                self.assertLessEqual(len(post), 1024)
                self.assertIn(DISCLAIMER, post)
                self.assertIn("#BullseyeTheory", post)

    def test_chart_renders_branded_1080x1350_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            image_path = Path(tmp) / "chart.png"
            self.assertEqual(build_chart(0, str(image_path)), str(image_path))
            with Image.open(image_path) as image:
                self.assertEqual(image.size, (1080, 1350))
                self.assertEqual(image.format, "PNG")

    def test_lesson_index_cycles(self):
        self.assertIn(LESSONS[0]["title"], build_post(len(LESSONS)))

    def test_dry_run_does_not_send(self):
        with patch.dict(os.environ, {"DRY_RUN": "true", "PREMIUM_TELEGRAM_AUTOPUBLISH": "true"}, clear=False):
            with patch("scripts.premium_telegram.build_chart", return_value="/tmp/preview.png"):
                with patch("scripts.premium_telegram.telegram_photo_request") as send:
                    self.assertEqual(main(), 0)
                    send.assert_not_called()

    def test_publish_gate_blocks_when_autopublish_disabled(self):
        with patch.dict(os.environ, {"DRY_RUN": "false", "PREMIUM_TELEGRAM_AUTOPUBLISH": "false"}, clear=False):
            with patch("scripts.premium_telegram.build_chart", return_value="/tmp/preview.png"):
                with patch("scripts.premium_telegram.telegram_photo_request") as send:
                    self.assertEqual(main(), 3)
                    send.assert_not_called()

    def test_success_is_persisted_and_duplicate_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = str(Path(tmp) / "premium-state.json")
            env = {
                "DRY_RUN": "false",
                "PREMIUM_TELEGRAM_AUTOPUBLISH": "true",
                "TELEGRAM_BOT_TOKEN": "test-token",
                "PREMIUM_TELEGRAM_CHAT_ID": "-1001234567890",
                "PREMIUM_PUBLISH_STATE_PATH": state_path,
            }
            with patch.dict(os.environ, env, clear=False):
                with patch("scripts.premium_telegram.build_chart", return_value="/tmp/preview.png"):
                    with patch("scripts.premium_telegram.telegram_photo_request", return_value={"ok": True, "result": {"message_id": 987}}) as send:
                        self.assertEqual(main(), 0)
                        self.assertEqual(main(), 0)
                        self.assertEqual(send.call_count, 1)
            saved = json.loads(Path(state_path).read_text(encoding="utf-8"))
            record = next(iter(saved["posts"].values()))
            self.assertEqual(record["publishing"]["telegram_dm"]["status"], "sent")
            self.assertEqual(record["publishing"]["telegram_dm"]["message_id"], 987)


    def test_publish_state_json_round_trip_and_real_newline(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "premium-state.json"
            state = {"posts": {"2026-12-03:10:00": {"status": "sent"}}}
            save_publish_state(state, state_path)
            raw = state_path.read_bytes()
            self.assertTrue(raw.endswith(b"\n"))
            self.assertFalse(raw.endswith(b"\\n"))
            self.assertEqual(json.loads(raw.decode("utf-8")), state)
            self.assertEqual(load_publish_state(state_path), state)

    def test_ambiguous_delivery_is_persisted_and_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = str(Path(tmp) / "premium-state.json")
            env = {
                "DRY_RUN": "false",
                "PREMIUM_TELEGRAM_AUTOPUBLISH": "true",
                "TELEGRAM_BOT_TOKEN": "test-token",
                "PREMIUM_TELEGRAM_CHAT_ID": "-1001234567890",
                "PREMIUM_PUBLISH_STATE_PATH": state_path,
            }
            with patch.dict(os.environ, env, clear=False):
                with patch("scripts.premium_telegram.build_chart", return_value="/tmp/preview.png"):
                    with patch("scripts.premium_telegram.telegram_photo_request", side_effect=TelegramDeliveryUnknown("network outcome unknown")) as send:
                        self.assertEqual(main(), 1)
                        self.assertEqual(main(), 0)
                        self.assertEqual(send.call_count, 1)
            saved = json.loads(Path(state_path).read_text(encoding="utf-8"))
            record = next(iter(saved["posts"].values()))
            self.assertEqual(record["publishing"]["telegram_dm"]["status"], "unknown")


if __name__ == "__main__":
    unittest.main()
