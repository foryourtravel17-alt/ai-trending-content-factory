#!/usr/bin/env python3
"""Send one owner-approval request for today's educational Reels (never publishes)."""
from __future__ import annotations
import html, json, os, sys, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlparse
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from src.telegram_delivery import api_request,send_once

OUTPUT=ROOT/"output"; STATE_FILE=ROOT/"data"/"state.json"; BATCH_FILE=OUTPUT/"daily_approval_batches.json"
LOCAL_TZ=ZoneInfo("Asia/Kolkata"); MAX_DRAFT_AGE=timedelta(hours=8)
SAFE_ID_CHARS=set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
REVIEW_BUCKET="REELS_REVIEW"; SIGNED_URL_TTL_SECONDS=7*24*60*60
TOKEN=os.environ.get("TELEGRAM_BOT_TOKEN","").strip(); CHAT_ID=os.environ.get("TELEGRAM_CHAT_ID","").strip()
SUPABASE_URL=os.environ.get("SUPABASE_URL","").strip().rstrip("/")
SUPABASE_SERVICE_ROLE_KEY=os.environ.get("SUPABASE_SERVICE_ROLE_KEY","").strip()

def load_json(path: Path,default):
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,json.JSONDecodeError): return default

def save_json(path: Path,value):
    path.parent.mkdir(parents=True,exist_ok=True); temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8"); temp.replace(path)

def parse_timestamp(value):
    try:
        parsed=datetime.fromisoformat(str(value).replace("Z","+00:00"))
        if parsed.tzinfo is None: parsed=parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError,ValueError): return None

def valid_private_object_reference(metadata: dict,content_id: str)->bool:
    return (metadata.get("video_bucket")==REVIEW_BUCKET and metadata.get("video_object_path")==f"reels/{content_id}.mp4"
            and metadata.get("video_content_id")==content_id and len(str(metadata.get("video_sha256","")))==64
            and isinstance(metadata.get("video_size_bytes"),int) and metadata.get("video_size_bytes",0)>0)

def eligible_reels(signals: dict,output_dir: Path,now: datetime)->list[dict]:
    """Select only today's pending, safety-screened Reels with private verified media."""
    today=now.astimezone(LOCAL_TZ).date(); candidates=[]
    for content_id,record in signals.items():
        if not isinstance(record,dict) or record.get("content_type")!="educational_reel": continue
        if record.get("status")!="pending_approval" or record.get("approval_status")!="pending" or record.get("human_approval_required") is not True: continue
        if not str(content_id) or any(ch not in SAFE_ID_CHARS for ch in str(content_id)): continue
        publishing=record.get("publishing",{}) if isinstance(record.get("publishing"),dict) else {}
        telegram_dm=publishing.get("telegram_dm",{}) if isinstance(publishing.get("telegram_dm"),dict) else {}
        if str(telegram_dm.get("status","")).lower() in {"sent","sending","unknown"}: continue
        metadata=load_json(output_dir/f"{content_id}.json",None)
        if not isinstance(metadata,dict) or metadata.get("content_id")!=content_id: continue
        approval=metadata.get("approval",{}) if isinstance(metadata.get("approval"),dict) else {}
        safety=metadata.get("safety_check",{}) if isinstance(metadata.get("safety_check"),dict) else {}
        if not (metadata.get("status")=="pending_approval" and approval.get("required") is True and approval.get("status")=="pending"
                and metadata.get("human_approval_required") is True and safety.get("passed") is True
                and valid_private_object_reference(metadata,content_id)): continue
        created=parse_timestamp(metadata.get("created_at") or record.get("created_at"))
        if not created or created.astimezone(LOCAL_TZ).date()!=today: continue
        age=now.astimezone(timezone.utc)-created
        if age<timedelta(0) or age>MAX_DRAFT_AGE: continue
        topic=metadata.get("topic",{}) if isinstance(metadata.get("topic"),dict) else {}
        script=metadata.get("script",{}) if isinstance(metadata.get("script"),dict) else {}
        candidates.append({"content_id":content_id,"title":str(topic.get("title") or content_id)[:180],
            "hook":str(script.get("hook") or "")[:240],"video_bucket":REVIEW_BUCKET,
            "video_object_path":metadata["video_object_path"],"video_sha256":metadata["video_sha256"],
            "created_at":created.isoformat()})
    candidates.sort(key=lambda item:(item["created_at"],item["content_id"]))
    return candidates

def create_signed_video_url(supabase_url: str,api_key: str,bucket: str,object_path: str)->str:
    if not supabase_url or not api_key: raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for private Reel previews.")
    if bucket!=REVIEW_BUCKET or not object_path.startswith("reels/") or ".." in object_path.split("/"):
        raise ValueError("Unsafe private Reel object reference; refusing to sign.")
    endpoint=f"{supabase_url.rstrip('/')}/storage/v1/object/sign/{quote(bucket,safe='')}/{quote(object_path,safe='/')}"
    request_obj=urllib.request.Request(endpoint,data=json.dumps({"expiresIn":SIGNED_URL_TTL_SECONDS}).encode("utf-8"),method="POST",
        headers={"Authorization":f"Bearer {api_key}","apikey":api_key,"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request_obj,timeout=30) as response: payload=json.loads(response.read().decode("utf-8"))
    except Exception as exc: raise RuntimeError(f"Could not create time-limited private Reel preview ({type(exc).__name__}).") from None
    signed=str(payload.get("signedURL") or payload.get("signedUrl") or "").strip()
    if not signed: raise RuntimeError("Supabase did not return a signed private Reel preview URL.")
    if signed.startswith("https://"):
        if urlparse(signed).hostname!=urlparse(supabase_url).hostname: raise RuntimeError("Supabase returned a signed preview URL for an unexpected host.")
        return signed
    if signed.startswith("/storage/v1/"): return supabase_url.rstrip("/")+signed
    return supabase_url.rstrip("/")+"/storage/v1/"+signed.lstrip("/")

def format_approval_message(batch_id: str,items: list[dict],local_date: str,preview_urls: dict[str,str]|None=None):
    preview_urls=preview_urls or {}
    lines=["<b>🐂 Bullseye Theory — Daily Free Reel Approval</b>",f"<b>Date:</b> {html.escape(local_date)} (IST)",
        f"<b>Batch:</b> {len(items)} Reel(s)","","Review the complete batch. One decision applies to every listed Reel.",""]
    for index,item in enumerate(items,start=1):
        preview_url=preview_urls.get(item["content_id"])
        if not preview_url: raise ValueError("A private signed preview URL is required for every Reel.")
        lines.extend([f"<b>{index}. {html.escape(item['title'])}</b>",html.escape(item.get("hook","")),
            f'<a href="{html.escape(preview_url,quote=True)}">▶ Preview Reel {index}</a>',""])
    lines.extend(["<i>Preview links expire after seven days. Approval applies to this exact batch only. Freshness, media-match, duplicate and publishing checks still run before posting.</i>",
        "<i>Educational content only; not financial advice.</i>"])
    message="\n".join(lines)
    if len(message)>3900: raise ValueError("Daily approval batch is too long; refusing to send an ambiguous shortened review.")
    keyboard={"inline_keyboard":[[{"text":f"✅ APPROVE ALL ({len(items)})","callback_data":f"reel_batch_approve:{batch_id}"},
        {"text":"❌ REJECT ALL","callback_data":f"reel_batch_reject:{batch_id}"}]]}
    if any(len(button["callback_data"].encode("utf-8"))>64 for button in keyboard["inline_keyboard"][0]): raise ValueError("Telegram callback_data exceeds the 64-byte limit.")
    return message,keyboard

def send_daily_batch(now: datetime|None=None)->int:
    now=now or datetime.now(timezone.utc)
    state=load_json(STATE_FILE,None)
    if not isinstance(state,dict) or not isinstance(state.get("signals"),dict): raise RuntimeError("Market state is missing or has an unsupported format.")
    manifest=load_json(BATCH_FILE,{"version":1,"batches":{}})
    if not isinstance(manifest,dict) or not isinstance(manifest.get("batches"),dict): raise RuntimeError("Daily approval batch manifest has an unsupported format.")
    save_json(BATCH_FILE,manifest)
    local_now=now.astimezone(LOCAL_TZ); local_date=local_now.date().isoformat(); batch_id=local_now.strftime("%Y%m%d")
    previous=manifest["batches"].get(batch_id)
    if isinstance(previous,dict):
        status=str(previous.get("status","")).lower()
        dm_status=str(((previous.get("publishing") or {}).get("telegram_dm") or {}).get("status","")).lower()
        if status in {"sent","approved","rejected","unknown"} or dm_status in {"sent","sending","unknown"}:
            print(f"Daily Reel approval batch already exists for {local_date} ({status or dm_status}); duplicate blocked."); return 0
    items=eligible_reels(state["signals"],OUTPUT,now)
    if not items: print(f"No eligible private current-day educational Reels for {local_date}; no approval message sent."); return 0
    if len(items)>8: raise RuntimeError("Unexpectedly large daily Reel batch; refusing to send.")
    if not TOKEN or not CHAT_ID: raise RuntimeError("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are required for the private approval request.")
    batch={"batch_id":batch_id,"local_date":local_date,"status":"pending","content_ids":[item["content_id"] for item in items],
        "items":items,"created_at":now.astimezone(timezone.utc).isoformat(),"publishing":{}}
    manifest["batches"][batch_id]=batch; save_json(BATCH_FILE,manifest)
    preview_urls={item["content_id"]:create_signed_video_url(SUPABASE_URL,SUPABASE_SERVICE_ROLE_KEY,item["video_bucket"],item["video_object_path"]) for item in items}
    message,keyboard=format_approval_message(batch_id,items,local_date,preview_urls)
    result=send_once(batch,lambda:api_request("sendMessage",{"chat_id":CHAT_ID,"text":message,"parse_mode":"HTML",
        "reply_markup":json.dumps(keyboard,separators=(",",":")),"disable_web_page_preview":"false"},
        base_url=f"https://api.telegram.org/bot{TOKEN}",timeout=30),lambda:save_json(BATCH_FILE,manifest))
    if result is None: print("Prior/ambiguous Telegram send detected; no duplicate approval request sent."); return 0
    batch["status"]="sent"; batch["message_id"]=result["message_id"]; batch["sent_at"]=datetime.now(timezone.utc).isoformat()
    save_json(BATCH_FILE,manifest); print(f"Sent one approval request for {len(items)} Reel(s) for {local_date}. No public post was made."); return 0

if __name__=="__main__": raise SystemExit(send_daily_batch())
