#!/usr/bin/env python3
"""Upload the exact rendered educational Reel to a private Supabase review bucket."""
from __future__ import annotations
import hashlib, json, os, subprocess, tempfile, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_DIR = Path("output")
BUCKET = "REELS_REVIEW"
MAX_FILE_SIZE = 50 * 1024 * 1024

def load_json(path):
    try: return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError): return None

def save_json(path, data):
    path = Path(path); temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"); temp.replace(path)

def probe_duration(path: Path) -> float:
    try:
        result = subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","default=noprint_wrappers=1:nokey=1",str(path)],check=True,capture_output=True,text=True,timeout=30)
        duration = float(result.stdout.strip())
    except Exception as exc:
        raise RuntimeError(f"ffprobe could not validate the generated Reel ({type(exc).__name__}).") from None
    if duration <= 0: raise RuntimeError("ffprobe reported a non-positive Reel duration.")
    return duration

def sha256_and_size(path: Path):
    digest=hashlib.sha256(); size=0
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""): digest.update(chunk); size+=len(chunk)
    return digest.hexdigest(),size

def _auth_headers(api_key: str) -> dict:
    return {"Authorization":f"Bearer {api_key}","apikey":api_key}

def _error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        payload=json.loads(exc.read().decode("utf-8",errors="replace"))
        detail=str(payload.get("message") or payload.get("error") or payload.get("statusCode") or "")
    except Exception: detail=""
    return " ".join(detail.split())[:180]

def verify_private_bucket(supabase_url: str, api_key: str):
    request_obj=urllib.request.Request(f"{supabase_url.rstrip('/')}/storage/v1/bucket",headers=_auth_headers(api_key),method="GET")
    try:
        with urllib.request.urlopen(request_obj,timeout=30) as response: buckets=json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(f"Could not verify private Reel bucket ({type(exc).__name__}); credentials redacted.") from None
    bucket=next((item for item in buckets if item.get("id")==BUCKET),None)
    if not bucket or bucket.get("public") is not False: raise RuntimeError("REELS_REVIEW bucket is missing or not private; refusing public media upload.")
    if bucket.get("file_size_limit") != MAX_FILE_SIZE: raise RuntimeError("REELS_REVIEW bucket must enforce a 50 MiB file-size limit.")
    if bucket.get("allowed_mime_types") != ["video/mp4"]: raise RuntimeError("REELS_REVIEW bucket must allow MP4 files only.")

def verify_private_video(supabase_url: str, api_key: str, object_path: str, sha256: str, size_bytes: int, duration_seconds: float):
    digest=hashlib.sha256(); actual_size=0; temp_path=None
    url=f"{supabase_url.rstrip('/')}/storage/v1/object/authenticated/{BUCKET}/{urllib.parse.quote(object_path,safe='/')}"
    request_obj=urllib.request.Request(url,headers=_auth_headers(api_key),method="GET")
    try:
        with urllib.request.urlopen(request_obj,timeout=180) as response:
            with tempfile.NamedTemporaryFile(suffix=".mp4",delete=False) as temp:
                temp_path=Path(temp.name)
                while True:
                    chunk=response.read(1024*1024)
                    if not chunk: break
                    digest.update(chunk); actual_size+=len(chunk); temp.write(chunk)
    except urllib.error.HTTPError as exc:
        detail=_error_detail(exc)
        if exc.code==404 or (exc.code==400 and any(m in detail.lower() for m in ("object not found","resource not found","not found"))):
            raise FileNotFoundError("Private Supabase review object not found yet.") from None
        suffix=f" ({detail})" if detail else ""
        raise RuntimeError(f"Private Supabase video verification returned HTTP {exc.code}{suffix}.") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not verify private Supabase video ({type(exc).__name__}).") from None
    try:
        if actual_size!=size_bytes or digest.hexdigest()!=sha256: raise RuntimeError("Private Supabase object bytes do not match generated MP4 SHA-256/size.")
        actual_duration=probe_duration(temp_path)
        if abs(actual_duration-duration_seconds)>0.75: raise RuntimeError(f"Private Supabase object duration mismatch (expected {duration_seconds:.2f}s, got {actual_duration:.2f}s).")
    finally:
        if temp_path: temp_path.unlink(missing_ok=True)

def upload_object(upload_url: str, api_key: str, video_path: Path):
    request_obj=urllib.request.Request(upload_url,data=video_path.read_bytes(),method="PUT",headers={**_auth_headers(api_key),"Content-Type":"video/mp4","x-upsert":"false"})
    try:
        with urllib.request.urlopen(request_obj,timeout=180) as response: response.read()
    except urllib.error.HTTPError as exc:
        if exc.code==409: return
        detail=_error_detail(exc); suffix=f" ({detail})" if detail else ""
        raise RuntimeError(f"Supabase private MP4 upload failed HTTP {exc.code}{suffix}; credentials redacted.") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Supabase private MP4 upload failed ({type(exc).__name__}); credentials redacted.") from None

def upload_latest_draft():
    supabase_url=os.environ.get("SUPABASE_URL","").strip().rstrip("/")
    api_key=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","").strip()
    if not supabase_url or not api_key: raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for private MP4 handoff.")
    candidates=[]
    for path in OUTPUT_DIR.glob("draft_*.json"):
        if path.name=="draft_seed.json": continue
        record=load_json(path)
        if isinstance(record,dict) and record.get("content_id")==path.stem: candidates.append((path,record))
    if not candidates: raise SystemExit("No matching output/draft_<content_id>.json metadata found.")
    metadata_path,record=max(candidates,key=lambda item:item[0].stat().st_mtime)
    content_id=str(record.get("content_id","")).strip()
    if not content_id or metadata_path.stem!=content_id: raise SystemExit("Draft metadata content_id/filename mismatch.")
    if record.get("status") in {"approved_for_publishing","published","rejected"}: raise SystemExit("Refusing to replace media for an already decided/published draft.")
    if record.get("video_bucket") and record.get("video_bucket")!=BUCKET: raise SystemExit("Existing video_bucket points outside the private review bucket; refusing overwrite.")
    video_path=Path(str(record.get("video") or (OUTPUT_DIR/"media"/f"{content_id}.mp4")))
    if not video_path.is_file() or video_path.stat().st_size<=0: video_path=OUTPUT_DIR/"media"/f"{content_id}.mp4"
    if not video_path.is_file() or video_path.stat().st_size<=0: raise SystemExit(f"Matching non-empty MP4 missing for {content_id}.")
    if video_path.stat().st_size>MAX_FILE_SIZE: raise SystemExit("Rendered Reel exceeds the private review bucket's 50 MiB limit.")
    verify_private_bucket(supabase_url,api_key)
    sha256,size_bytes=sha256_and_size(video_path); duration_seconds=probe_duration(video_path); object_path=f"reels/{content_id}.mp4"
    upload_url=f"{supabase_url}/storage/v1/object/{BUCKET}/{urllib.parse.quote(object_path,safe='/')}"
    try:
        verify_private_video(supabase_url,api_key,object_path,sha256,size_bytes,duration_seconds)
        print(f"Reusing byte-identical private review object for {content_id}.")
    except FileNotFoundError:
        upload_object(upload_url,api_key,video_path)
        verify_private_video(supabase_url,api_key,object_path,sha256,size_bytes,duration_seconds)
        print(f"Uploaded and verified private review object for {content_id}.")
    record.pop("video_url",None)
    record.update({"video_bucket":BUCKET,"video_object_path":object_path,"video_content_id":content_id,"video_sha256":sha256,"video_size_bytes":size_bytes,"video_duration_seconds":duration_seconds,"video_uploaded_at":datetime.now(timezone.utc).isoformat()})
    save_json(metadata_path,record)
    print(f"Saved private review object reference and integrity metadata for {content_id}; no public post was made.")

if __name__=="__main__": upload_latest_draft()
