import json,tempfile,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from unittest.mock import patch
from scripts.send_daily_educational_batch import create_signed_video_url,eligible_reels,format_approval_message

class DailyEducationalBatchTests(unittest.TestCase):
    def write_metadata(self,output,content_id,created_at):
        metadata={"content_id":content_id,"status":"pending_approval","created_at":created_at.isoformat(),"human_approval_required":True,
            "approval":{"required":True,"status":"pending","mode":"human_review"},"safety_check":{"passed":True},
            "topic":{"title":f"Title {content_id}"},"script":{"hook":"Original educational hook"},"video_content_id":content_id,
            "video_bucket":"REELS_REVIEW","video_object_path":f"reels/{content_id}.mp4","video_sha256":"a"*64,"video_size_bytes":12345}
        (output/f"{content_id}.json").write_text(json.dumps(metadata),encoding="utf-8")
        return {"content_type":"educational_reel","content_id":content_id,"status":"pending_approval","approval_status":"pending",
            "human_approval_required":True,"created_at":created_at.isoformat(),"publishing":{}}
    def test_collects_only_current_day_safe_pending_private_reels(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp); now=datetime(2026,11,30,6,30,tzinfo=timezone.utc); current=datetime(2026,11,30,4,55,tzinfo=timezone.utc); stale=now-timedelta(hours=10)
            signals={"draft_one":self.write_metadata(output,"draft_one",current),"draft_old":self.write_metadata(output,"draft_old",stale),
                "draft_sent":self.write_metadata(output,"draft_sent",current)}
            signals["draft_sent"]["publishing"]["telegram_dm"]={"status":"sent","message_id":12}
            signals["draft_unsafe"]=self.write_metadata(output,"draft_unsafe",current); p=output/"draft_unsafe.json"
            unsafe=json.loads(p.read_text(encoding="utf-8")); unsafe["safety_check"]["passed"]=False; p.write_text(json.dumps(unsafe),encoding="utf-8")
            items=eligible_reels(signals,output,now); self.assertEqual([x["content_id"] for x in items],["draft_one"])
            self.assertNotIn("video_url",items[0]); self.assertEqual(items[0]["video_bucket"],"REELS_REVIEW")
    def test_legacy_public_reel_is_not_eligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp); now=datetime(2026,11,30,6,30,tzinfo=timezone.utc); signals={"draft_old":self.write_metadata(output,"draft_old",now)}
            p=output/"draft_old.json"; m=json.loads(p.read_text(encoding="utf-8")); m.pop("video_bucket"); m.pop("video_object_path")
            m["video_url"]="https://example.supabase.co/storage/v1/object/public/REELS/reels/draft_old.mp4"; p.write_text(json.dumps(m),encoding="utf-8")
            self.assertEqual(eligible_reels(signals,output,now),[])
    def test_approval_message_uses_signed_preview_and_keeps_decision_controls(self):
        items=[{"content_id":"draft_one","title":"Risk management basics","hook":"Start with the risk","video_bucket":"REELS_REVIEW",
            "video_object_path":"reels/draft_one.mp4","video_sha256":"a"*64,"created_at":"2026-11-30T04:55:00+00:00"}]
        preview="https://project.supabase.co/storage/v1/object/sign/REELS_REVIEW/reels/draft_one.mp4?token=temporary"
        message,keyboard=format_approval_message("20261130",items,"2026-11-30",{"draft_one":preview})
        self.assertIn("Daily Free Reel Approval",message); self.assertIn(preview,message)
        self.assertEqual(keyboard["inline_keyboard"][0][0]["callback_data"],"reel_batch_approve:20261130")
        self.assertEqual(keyboard["inline_keyboard"][0][1]["callback_data"],"reel_batch_reject:20261130")
    def test_signed_url_only_for_private_review_bucket(self):
        payload=json.dumps({"signedURL":"/object/sign/REELS_REVIEW/reels/draft_one.mp4?token=abc"}).encode()
        with patch("scripts.send_daily_educational_batch.urllib.request.urlopen") as open_url:
            open_url.return_value.__enter__.return_value.read.return_value=payload
            result=create_signed_video_url("https://project.supabase.co","service-key","REELS_REVIEW","reels/draft_one.mp4")
        self.assertEqual(result,"https://project.supabase.co/storage/v1/object/sign/REELS_REVIEW/reels/draft_one.mp4?token=abc")
        with self.assertRaises(ValueError): create_signed_video_url("https://project.supabase.co","service-key","REELS","reels/draft_one.mp4")

if __name__=="__main__": unittest.main()
