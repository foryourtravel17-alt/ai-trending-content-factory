import json, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from scripts import upload_educational_reel as MODULE

class UploadEducationalReelTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.old_output=MODULE.OUTPUT_DIR
        MODULE.OUTPUT_DIR=self.root/"output"; (MODULE.OUTPUT_DIR/"media").mkdir(parents=True)
        self.content_id="draft_upload_test_20261022"; self.video=MODULE.OUTPUT_DIR/"media"/f"{self.content_id}.mp4"
        self.video.write_bytes(b"test-video-bytes"); self.metadata=MODULE.OUTPUT_DIR/f"{self.content_id}.json"
        self.metadata.write_text(json.dumps({"content_id":self.content_id,"status":"draft_only","video":str(self.video),
            "video_url":"https://example.supabase.co/storage/v1/object/public/REELS/reels/legacy.mp4"}),encoding="utf-8")
        self.env=patch.dict(os.environ,{"SUPABASE_URL":"https://example.supabase.co","SUPABASE_SERVICE_ROLE_KEY":"fake-test-key"}); self.env.start()
    def tearDown(self):
        self.env.stop(); MODULE.OUTPUT_DIR=self.old_output; self.temp.cleanup()
    def test_upload_records_private_reference_hash_size_duration_and_removes_public_url(self):
        with patch.object(MODULE,"verify_private_bucket"),patch.object(MODULE,"probe_duration",return_value=42.29),             patch.object(MODULE,"verify_private_video",side_effect=[FileNotFoundError(),None]),patch.object(MODULE,"upload_object") as upload:
            MODULE.upload_latest_draft()
        result=json.loads(self.metadata.read_text(encoding="utf-8"))
        self.assertEqual(result["video_content_id"],self.content_id); self.assertEqual(result["video_bucket"],"REELS_REVIEW")
        self.assertEqual(result["video_object_path"],f"reels/{self.content_id}.mp4"); self.assertNotIn("video_url",result)
        self.assertEqual(result["video_size_bytes"],len(b"test-video-bytes")); self.assertEqual(result["video_duration_seconds"],42.29)
        self.assertEqual(len(result["video_sha256"]),64); upload.assert_called_once()
    def test_existing_private_object_is_reused(self):
        record=json.loads(self.metadata.read_text(encoding="utf-8")); record.update({"video_bucket":"REELS_REVIEW","video_object_path":f"reels/{self.content_id}.mp4"})
        self.metadata.write_text(json.dumps(record),encoding="utf-8")
        with patch.object(MODULE,"verify_private_bucket"),patch.object(MODULE,"probe_duration",return_value=42.29),             patch.object(MODULE,"verify_private_video",return_value=None),patch.object(MODULE,"upload_object") as upload:
            MODULE.upload_latest_draft()
        upload.assert_not_called()
    def test_wrong_existing_bucket_fails_closed(self):
        record=json.loads(self.metadata.read_text(encoding="utf-8")); record["video_bucket"]="COURSE_VIDEOS"
        self.metadata.write_text(json.dumps(record),encoding="utf-8")
        with self.assertRaisesRegex(SystemExit,"outside the private review bucket"): MODULE.upload_latest_draft()
    def test_public_bucket_configuration_fails_closed(self):
        with patch.object(MODULE.urllib.request,"urlopen") as open_url:
            open_url.return_value.__enter__.return_value.read.return_value=json.dumps([{"id":"REELS_REVIEW","public":True,
                "file_size_limit":52428800,"allowed_mime_types":["video/mp4"]}]).encode()
            with self.assertRaisesRegex(RuntimeError,"not private"): MODULE.verify_private_bucket("https://example.supabase.co","fake-key")

if __name__=="__main__": unittest.main()
