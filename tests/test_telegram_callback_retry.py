import importlib
import json
import os
import sys
import tempfile
import urllib.error
from unittest.mock import patch
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class PollerRetryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "output").mkdir()
        (self.root / "data").mkdir()
        self.cwd = os.getcwd()
        self.env = {k: os.environ.get(k) for k in (
            "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_APPROVER_USER_IDS",
            "POLL_SECONDS", "GITHUB_OUTPUT"
        )}
        os.chdir(self.root)
        os.environ.update({
            "TELEGRAM_BOT_TOKEN": "test-token",
            "TELEGRAM_CHAT_ID": "111",
            "TELEGRAM_APPROVER_USER_IDS": "111",
            "POLL_SECONDS": "5",
            "GITHUB_OUTPUT": str(self.root / "gh_output.txt"),
        })
        (self.root / "gh_output.txt").write_text("", encoding="utf-8")
        self.module = importlib.import_module("src.telegram_process")
        importlib.reload(self.module)

    def tearDown(self):
        os.chdir(self.cwd)
        for key, value in self.env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def seed(self, metadata=True, record=True, content_id="draft_x_1", status="pending_approval"):
        signals = {}
        if record:
            signals[content_id] = {
                "content_id": content_id, "content_type": "educational_reel",
                "status": status, "approval_status": "pending",
                "human_approval_required": True,
                "approval": {"required": True, "status": "pending", "mode": "human_review"},
                "fact_check": {"status": "needs_human_review"},
            }
        (self.root / "data" / "state.json").write_text(
            json.dumps({"signals": signals, "runs": []}), encoding="utf-8")
        (self.root / "output" / "telegram_state.json").write_text(
            json.dumps({"update_offset": 100}), encoding="utf-8")
        (self.root / "output" / "approval_queue.json").write_text(
            json.dumps({"items": [], "telegram_sent": []}), encoding="utf-8")
        if metadata:
            (self.root / "output" / f"{content_id}.json").write_text(
                json.dumps({"content_id": content_id, "status": status,
                            "created_at": "2026-11-20T17:18:04+00:00",
                            "approval": {"required": True, "status": "pending", "mode": "human_review"},
                            "human_approval_required": True,
                            "reel_generated": True,
                            "safety_check": {"passed": True},
                            "topic": {"title": "Educational test draft"},
                            "social": {"caption": "Test caption", "hashtags": ["#Test"]},
                            "fact_check": {"status": "needs_human_review"}}), encoding="utf-8")

    def run_update(self, callback_data="market_approve:draft_x_1"):
        update = {"update_id": 500, "callback_query": {
            "id": "cb-1", "data": callback_data,
            "from": {"id": 111, "username": "bullseyetheory"},
            "message": {"chat": {"id": 111}, "message_id": 354}}}
        calls = []
        served = {"done": False}
        def fake_api(method, data=None, timeout=30):
            calls.append((method, data or {}))
            if method == "getUpdates":
                if served["done"]:
                    return []
                served["done"] = True
                return [update]
            return {"ok": True}
        self.module.api = fake_api
        self.module.main()
        return calls

    def offset(self):
        return json.loads((self.root / "output" / "telegram_state.json").read_text())["update_offset"]

    def seed_batch(self, content_ids=("draft_batch_a", "draft_batch_b")):
        created_at = __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()
        signals = {}
        queue_items = []
        for content_id in content_ids:
            signals[content_id] = {
                "content_id": content_id,
                "content_type": "educational_reel",
                "status": "pending_approval",
                "approval_status": "pending",
                "human_approval_required": True,
                "approval": {"required": True, "status": "pending", "mode": "human_review"},
                "created_at": created_at,
                "fact_check": {"status": "needs_human_review"},
                "publishing": {},
            }
            metadata = {
                "content_id": content_id,
                "status": "pending_approval",
                "created_at": created_at,
                "human_approval_required": True,
                "approval": {"required": True, "status": "pending", "mode": "human_review"},
                "safety_check": {"passed": True},
                "video_content_id": content_id,
                "topic": {"title": f"Batch item {content_id}"},
                "script": {"hook": "Review this educational draft"},
                "fact_check": {"status": "needs_human_review"},
            }
            (self.root / "output" / f"{content_id}.json").write_text(json.dumps(metadata), encoding="utf-8")
            queue_items.append({"content_id": content_id, "status": "pending_approval", "processed": False})
        (self.root / "data" / "state.json").write_text(json.dumps({"signals": signals, "runs": []}), encoding="utf-8")
        (self.root / "output" / "approval_queue.json").write_text(
            json.dumps({"items": queue_items, "telegram_sent": []}), encoding="utf-8")
        (self.root / "output" / "daily_approval_batches.json").write_text(
            json.dumps({"version": 1, "batches": {"20261129": {
                "batch_id": "20261129", "local_date": "2026-11-29", "status": "sent",
                "content_ids": list(content_ids), "message_id": 987,
            }}}), encoding="utf-8")

    def test_one_batch_approval_approves_every_exact_reel_once(self):
        self.seed_batch()
        calls = self.run_update("reel_batch_approve:20261129")
        self.assertIn("editMessageReplyMarkup", [method for method, _ in calls])
        state = json.loads((self.root / "data" / "state.json").read_text())
        for content_id in ("draft_batch_a", "draft_batch_b"):
            self.assertEqual(state["signals"][content_id]["approval_status"], "approved")
            self.assertEqual(state["signals"][content_id]["fact_check"]["status"], "approved")
            metadata = json.loads((self.root / "output" / f"{content_id}.json").read_text())
            self.assertEqual(metadata["status"], "approved_for_publishing")
        batch_file = json.loads((self.root / "output" / "daily_approval_batches.json").read_text())
        self.assertEqual(batch_file["batches"]["20261129"]["status"], "approved")
        output = (self.root / "gh_output.txt").read_text()
        self.assertIn("educational_approved_ids=draft_batch_a,draft_batch_b", output)
        self.assertEqual(self.offset(), 501)

    def test_one_batch_rejection_rejects_every_exact_reel(self):
        self.seed_batch()
        self.run_update("reel_batch_reject:20261129")
        state = json.loads((self.root / "data" / "state.json").read_text())
        for content_id in ("draft_batch_a", "draft_batch_b"):
            self.assertEqual(state["signals"][content_id]["approval_status"], "rejected")
            metadata = json.loads((self.root / "output" / f"{content_id}.json").read_text())
            self.assertEqual(metadata["status"], "rejected")
        batch_file = json.loads((self.root / "output" / "daily_approval_batches.json").read_text())
        self.assertEqual(batch_file["batches"]["20261129"]["status"], "rejected")
        self.assertNotIn("educational_approved_ids=draft_batch_a", (self.root / "gh_output.txt").read_text())

    def test_batch_missing_one_metadata_file_is_all_or_none_and_retryable(self):
        self.seed_batch()
        (self.root / "output" / "draft_batch_b.json").unlink()
        calls = self.run_update("reel_batch_approve:20261129")
        self.assertNotIn("editMessageReplyMarkup", [method for method, _ in calls])
        self.assertEqual(self.offset(), 500)
        state = json.loads((self.root / "data" / "state.json").read_text())
        self.assertEqual(state["signals"]["draft_batch_a"]["approval_status"], "pending")
        self.assertEqual(state["signals"]["draft_batch_b"]["approval_status"], "pending")
        poller_state = json.loads((self.root / "output" / "telegram_state.json").read_text())
        self.assertEqual(poller_state["callback_retries"]["500"], 1)

    def test_missing_metadata_keeps_callback_retryable(self):
        self.seed(metadata=False)
        methods = [method for method, _ in self.run_update()]
        self.assertIn("answerCallbackQuery", methods)
        self.assertNotIn("editMessageReplyMarkup", methods)
        self.assertEqual(self.offset(), 500)
        state = json.loads((self.root / "data" / "state.json").read_text())
        self.assertEqual(state["signals"]["draft_x_1"]["approval_status"], "pending")
        poller_state = json.loads((self.root / "output" / "telegram_state.json").read_text())
        self.assertEqual(poller_state["callback_retries"]["500"], 1)

    def test_missing_record_recovers_from_valid_educational_metadata(self):
        self.seed(metadata=True, record=False)
        calls = self.run_update()
        methods = [method for method, _ in calls]
        self.assertIn("answerCallbackQuery", methods)
        self.assertIn("editMessageReplyMarkup", methods)
        self.assertEqual(self.offset(), 501)
        market = json.loads((self.root / "data" / "state.json").read_text())
        self.assertEqual(market["signals"]["draft_x_1"]["content_type"], "educational_reel")
        self.assertEqual(market["signals"]["draft_x_1"]["approval_status"], "approved")
        self.assertIn("educational_approved_ids=draft_x_1",
                      (self.root / "gh_output.txt").read_text())
        metadata = json.loads((self.root / "output" / "draft_x_1.json").read_text())
        self.assertEqual(metadata["status"], "approved_for_publishing")

    def test_missing_record_with_unsafe_or_incomplete_metadata_stays_retryable(self):
        self.seed(metadata=True, record=False)
        metadata_path = self.root / "output" / "draft_x_1.json"
        metadata = json.loads(metadata_path.read_text())
        metadata["safety_check"]["passed"] = False
        metadata_path.write_text(json.dumps(metadata), encoding="utf-8")
        methods = [method for method, _ in self.run_update()]
        self.assertIn("answerCallbackQuery", methods)
        self.assertNotIn("editMessageReplyMarkup", methods)
        self.assertEqual(self.offset(), 500)

    def test_successful_approval_commits_and_advances(self):
        self.seed(metadata=True)
        methods = [method for method, _ in self.run_update()]
        self.assertIn("editMessageReplyMarkup", methods)
        market = json.loads((self.root / "data" / "state.json").read_text())
        self.assertEqual(market["signals"]["draft_x_1"]["approval_status"], "approved")
        self.assertEqual(market["signals"]["draft_x_1"]["fact_check"]["status"], "approved")
        self.assertEqual(self.offset(), 501)
        self.assertIn("educational_approved_ids=draft_x_1",
                      (self.root / "gh_output.txt").read_text())
        metadata = json.loads((self.root / "output" / "draft_x_1.json").read_text())
        self.assertEqual(metadata["status"], "approved_for_publishing")

    def test_expired_approval_callback_is_consumed_without_saving_approval(self):
        self.seed(metadata=False, status="expired")
        calls = self.run_update()
        methods = [method for method, _ in calls]
        self.assertIn("editMessageReplyMarkup", methods)
        self.assertEqual(self.offset(), 501)
        market = json.loads((self.root / "data" / "state.json").read_text())
        record = market["signals"]["draft_x_1"]
        self.assertEqual(record["status"], "expired")
        self.assertEqual(record["approval_status"], "pending")
        self.assertNotIn("reviewed_at", record)
        self.assertNotIn("educational_approved_ids=draft_x_1",
                         (self.root / "gh_output.txt").read_text())
        answers = [data.get("text", "") for method, data in calls if method == "answerCallbackQuery"]
        self.assertTrue(any("expired" in answer.lower() for answer in answers), answers)

    def test_compact_callback_approves_long_id_within_telegram_limit(self):
        content_id = "draft_support-resistance_afternoon_20261031_144537"
        callback_data = "a:" + content_id
        self.assertLessEqual(len(callback_data.encode("utf-8")), 64)
        self.seed(metadata=True, content_id=content_id)
        methods = [method for method, _ in self.run_update(callback_data)]
        self.assertIn("editMessageReplyMarkup", methods)
        market = json.loads((self.root / "data" / "state.json").read_text())
        self.assertEqual(market["signals"][content_id]["approval_status"], "approved")
        metadata = json.loads((self.root / "output" / f"{content_id}.json").read_text())
        self.assertEqual(metadata["status"], "approved_for_publishing")


    def test_api_retries_transient_network_error_then_succeeds(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"ok":true,"result":[{"update_id":1}]}'
        with patch.object(self.module.urllib.request, "urlopen",
                          side_effect=[urllib.error.URLError("temporary DNS failure"), Response()]) as request, \
             patch.object(self.module.time, "sleep") as sleep:
            result = self.module.api("getUpdates", {"timeout": 1}, timeout=3)
        self.assertEqual(result, [{"update_id": 1}])
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(1)

    def test_api_retries_telegram_rate_limit_and_honors_retry_after(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self): return b'{"ok":true,"result":{"message_id":7}}'
        rate_limited = urllib.error.HTTPError(
            "https://api.telegram.org/botREDACTED/sendMessage", 429, "Too Many Requests",
            {"Retry-After": "2"}, None
        )
        with patch.object(self.module.urllib.request, "urlopen",
                          side_effect=[rate_limited, Response()]) as request, \
             patch.object(self.module.time, "sleep") as sleep:
            result = self.module.api("sendMessage", {"chat_id": "111", "text": "test"})
        self.assertEqual(result, {"message_id": 7})
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(2.0)

    def test_api_does_not_retry_permanent_http_error(self):
        permanent = urllib.error.HTTPError(
            "https://api.telegram.org/botREDACTED/getUpdates", 400, "Bad Request", {}, None
        )
        with patch.object(self.module.urllib.request, "urlopen", side_effect=permanent) as request, \
             patch.object(self.module.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "HTTP 400") as caught:
                self.module.api("getUpdates")
        self.assertEqual(request.call_count, 1)
        sleep.assert_not_called()
        self.assertNotIn("test-token", str(caught.exception))

    def test_api_exhausts_network_retry_budget_without_leaking_token(self):
        with patch.object(self.module.urllib.request, "urlopen",
                          side_effect=urllib.error.URLError("temporary")) as request, \
             patch.object(self.module.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "URLError") as caught:
                self.module.api("getUpdates")
        self.assertEqual(request.call_count, 4)
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [1, 2, 4])
        self.assertNotIn("test-token", str(caught.exception))

    def test_workflow_uses_autostash_and_retry_test_trigger(self):
        text = (ROOT / ".github" / "workflows" / "market_approval_poll.yml").read_text()
        self.assertIn("git pull --rebase --autostash origin main", text)
        self.assertIn("tests/test_telegram_callback_retry.py", text)
        self.assertIn("github.event_name == 'schedule' && '60' || '240'", text)


if __name__ == "__main__":
    unittest.main()
