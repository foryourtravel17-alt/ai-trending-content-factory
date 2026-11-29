from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
API = f"https://api.telegram.org/bot{TOKEN}"
STATE_FILE = Path("output/telegram_state.json")
QUEUE_FILE = Path("output/approval_queue.json")
BATCH_FILE = Path("output/daily_approval_batches.json")
MARKET_STATE_FILE = Path("data/state.json")
OUTPUT_DIR = Path("output")
SAFE_ID = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-")
MAX_CALLBACK_RETRIES = 12


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def save_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def api(method, data=None, timeout=30):
    """Call Telegram with bounded retries for transient network and rate-limit failures."""
    data = data or {}
    encoded = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request(f"{API}/{method}", data=encoded, method="POST")
    retryable_http = {408, 425, 429, 500, 502, 503, 504}
    max_attempts = 4

    for attempt in range(max_attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                payload = json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            if exc.code in retryable_http and attempt < max_attempts - 1:
                retry_after = (exc.headers or {}).get("Retry-After", "")
                try:
                    delay = min(max(float(retry_after), 1.0), 15.0) if retry_after else min(2 ** attempt, 8)
                except (TypeError, ValueError):
                    delay = min(2 ** attempt, 8)
                time.sleep(delay)
                continue
            raise RuntimeError(f"Telegram API HTTP {exc.code}; response redacted to protect bot token.") from None
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            if attempt < max_attempts - 1:
                time.sleep(min(2 ** attempt, 8))
                continue
            raise RuntimeError(f"Telegram API request failed ({type(exc).__name__}); bot token redacted.") from None

        if not payload.get("ok"):
            raise RuntimeError("Telegram API returned an unsuccessful response; details redacted.")
        return payload["result"]

    raise RuntimeError("Telegram API retry budget exhausted; bot token redacted.")




def send_decision_confirmation(callback: dict, text: str) -> None:
    """Send durable chat confirmation even when Telegram's callback toast fails."""
    message = (callback or {}).get("message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    if not chat_id:
        return
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    message_id = message.get("message_id")
    if message_id:
        payload["reply_parameters"] = json.dumps({
            "message_id": message_id,
            "allow_sending_without_reply": True,
        })
    try:
        api("sendMessage", payload)
    except Exception as exc:
        print(f"Confirmation message skipped: {type(exc).__name__}")


def _reviewer_label(callback):
    actor = (callback or {}).get("from") or {}
    username = str(actor.get("username") or "").strip()
    user_id = str(actor.get("id") or "").strip()
    return f"@{username}" if username else (f"id:{user_id}" if user_id else "unknown")

def is_authorized_callback(callback: dict) -> bool:
    """Accept buttons only from the configured approval chat and owner/allowlist."""
    expected_chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not expected_chat or not isinstance(callback, dict):
        return False
    message = callback.get("message") or {}
    chat_id = str((message.get("chat") or {}).get("id") or "").strip()
    actor_id = str(((callback.get("from") or {}).get("id")) or "").strip()
    if chat_id != expected_chat or not actor_id:
        return False

    configured_ids = os.environ.get("TELEGRAM_APPROVER_USER_IDS", "").strip()
    if configured_ids:
        allowed_ids = {part.strip() for part in configured_ids.split(",") if part.strip()}
    else:
        # In a private Telegram chat, the chat ID equals the owner's user ID.
        # Group chats must configure TELEGRAM_APPROVER_USER_IDS explicitly.
        allowed_ids = {expected_chat}
    return actor_id in allowed_ids


def apply_market_decision(record: dict, action: str, now: str, reviewed_by: str = "unknown") -> bool:
    """Apply a single approval decision without allowing conflicting clicks to overwrite it."""
    if record.get("status") == "expired" or record.get("expired_at"):
        return False
    if record.get("approval_status") in ("approved", "rejected"):
        return False
    if action not in ("market_approve", "market_reject"):
        return False

    approved = action == "market_approve"
    record["status"] = "generated" if approved else "rejected"
    record["approval_status"] = "approved" if approved else "rejected"
    record["approved_at" if approved else "rejected_at"] = now
    record["reviewed_at"] = now
    record["reviewed_by"] = reviewed_by
    record["approval"] = {
        **(record.get("approval") if isinstance(record.get("approval"), dict) else {}),
        "required": True,
        "status": "approved" if approved else "rejected",
        "mode": "human_review",
        "decided_at": now,
        "reviewed_at": now,
        "reviewed_by": reviewed_by,
    }

    if record.get("content_type") == "educational_reel":
        fact_check = record.get("fact_check")
        if not isinstance(fact_check, dict):
            fact_check = {}
            record["fact_check"] = fact_check
        fact_check["status"] = "approved" if approved else "rejected"
        fact_check["reviewed_at"] = now
        fact_check["reviewed_by"] = reviewed_by
        notes = fact_check.get("notes")
        if not isinstance(notes, list):
            notes = []
            fact_check["notes"] = notes
        note = (
            "Human reviewer approved the displayed educational draft in Telegram."
            if approved else "Human reviewer rejected the displayed educational draft in Telegram."
        )
        if note not in notes:
            notes.append(note)
    return True


def sync_educational_metadata(content_id: str, action: str, now: str, reviewed_by: str) -> bool:
    """Mirror the shared-state decision to the matching Reel metadata file."""
    if not content_id or any(ch not in SAFE_ID for ch in content_id):
        return False
    path = OUTPUT_DIR / f"{content_id}.json"
    content = load_json(path, None)
    if not isinstance(content, dict) or content.get("content_id") != content_id:
        return False

    approved = action == "market_approve"
    if action not in ("market_approve", "market_reject"):
        return False
    content["status"] = "approved_for_publishing" if approved else "rejected"
    approval = content.get("approval")
    if not isinstance(approval, dict):
        approval = {}
        content["approval"] = approval
    approval.update({
        "required": True,
        "status": "approved" if approved else "rejected",
        "mode": "human_review",
        "decided_at": now,
        "reviewed_at": now,
        "reviewed_by": reviewed_by,
    })
    fact_check = content.get("fact_check")
    if not isinstance(fact_check, dict):
        fact_check = {}
        content["fact_check"] = fact_check
    fact_check["status"] = "approved" if approved else "rejected"
    fact_check["reviewed_at"] = now
    fact_check["reviewed_by"] = reviewed_by
    notes = fact_check.get("notes")
    if not isinstance(notes, list):
        notes = []
        fact_check["notes"] = notes
    note = (
        "Human reviewer approved the displayed educational draft in Telegram."
        if approved else "Human reviewer rejected the displayed educational draft in Telegram."
    )
    if note not in notes:
        notes.append(note)
    content["approval_action"] = "approve" if approved else "reject"
    content["approval_action_at"] = now
    save_json(path, content)
    return True


def write_output(values):
    target = os.getenv("GITHUB_OUTPUT")
    if not target:
        return
    with open(target, "a", encoding="utf-8") as handle:
        for key, value in values.items():
            handle.write(f"{key}={value}\n")



def apply_educational_batch_decision(batch_id, action, now, reviewed_by, market_state, queue_by_id):
    """Apply one all-or-none owner decision to the exact daily Reel batch."""
    if action not in ("market_approve", "market_reject") or not str(batch_id).isdigit() or len(str(batch_id)) != 8:
        return {"answer": "Invalid approval batch. No decision was saved.", "retryable": False, "approved_ids": []}
    manifest = load_json(BATCH_FILE, {"version": 1, "batches": {}})
    batches = manifest.get("batches") if isinstance(manifest, dict) else None
    batch = batches.get(batch_id) if isinstance(batches, dict) else None
    if not isinstance(batch, dict):
        return {"answer": "This approval batch is unavailable. No decision was saved.", "retryable": True, "approved_ids": []}
    status = str(batch.get("status", "")).lower()
    if status in {"approved", "rejected"}:
        return {"answer": "This batch was already decided. The earlier decision was preserved.", "retryable": False, "approved_ids": []}
    if status != "sent":
        return {"answer": "The approval batch is not confirmed as delivered yet. No decision was saved.", "retryable": True, "approved_ids": []}
    content_ids = batch.get("content_ids")
    if not isinstance(content_ids, list) or not content_ids or len(content_ids) > 8:
        return {"answer": "The approval batch manifest is invalid. No decision was saved.", "retryable": False, "approved_ids": []}
    ids = list(dict.fromkeys(str(value) for value in content_ids))
    if len(ids) != len(content_ids) or any(not value or any(ch not in SAFE_ID for ch in value) for value in ids):
        return {"answer": "The approval batch contains an invalid content ID. No decision was saved.", "retryable": False, "approved_ids": []}

    metadata_snapshots = {}
    for content_id in ids:
        record = market_state.get("signals", {}).get(content_id)
        metadata_path = OUTPUT_DIR / f"{content_id}.json"
        metadata = load_json(metadata_path, None)
        if (
            not isinstance(record, dict)
            or record.get("content_type") != "educational_reel"
            or record.get("status") != "pending_approval"
            or record.get("approval_status") != "pending"
            or record.get("human_approval_required") is not True
            or not isinstance(metadata, dict)
            or metadata.get("content_id") != content_id
            or metadata.get("status") != "pending_approval"
            or metadata.get("human_approval_required") is not True
            or not isinstance(metadata.get("approval"), dict)
            or metadata["approval"].get("required") is not True
            or metadata["approval"].get("status") != "pending"
            or not isinstance(metadata.get("safety_check"), dict)
            or metadata["safety_check"].get("passed") is not True
            or metadata.get("video_content_id") != content_id
        ):
            return {"answer": "At least one Reel is missing, mismatched, already decided, or failed safety checks. No batch decision was saved.", "retryable": True, "approved_ids": []}
        created_at = metadata.get("created_at") or record.get("created_at")
        try:
            created = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
            if created.tzinfo is None:
                created = created.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            return {"answer": "A Reel in this batch has an invalid timestamp. No decision was saved.", "retryable": True, "approved_ids": []}
        age = datetime.now(timezone.utc) - created.astimezone(timezone.utc)
        if age < timedelta(0) or age > timedelta(hours=48):
            return {"answer": "At least one Reel in this batch is stale. No decision was saved; generate a fresh batch.", "retryable": False, "approved_ids": []}
        metadata_snapshots[metadata_path] = metadata

    import copy
    signal_snapshot = copy.deepcopy(market_state["signals"])
    queue_snapshot = copy.deepcopy(queue_by_id)
    approved_ids = []
    try:
        for content_id in ids:
            record = market_state["signals"][content_id]
            if not apply_market_decision(record, action, now, reviewed_by):
                raise RuntimeError("A batch record changed after preflight.")
            if not sync_educational_metadata(content_id, action, now, reviewed_by):
                raise RuntimeError("A Reel metadata file could not be updated.")
            if content_id in queue_by_id:
                queue_by_id[content_id]["status"] = "approved" if action == "market_approve" else "rejected"
                queue_by_id[content_id]["processed"] = True
                queue_by_id[content_id]["decided_at"] = now
            if action == "market_approve":
                approved_ids.append(content_id)
    except Exception as exc:
        market_state["signals"] = signal_snapshot
        queue_by_id.clear()
        queue_by_id.update(queue_snapshot)
        for metadata_path, metadata in metadata_snapshots.items():
            save_json(metadata_path, metadata)
        return {"answer": f"Batch decision failed ({type(exc).__name__}). No partial batch was accepted; retry is available.", "retryable": True, "approved_ids": []}

    batch["status"] = "approved" if action == "market_approve" else "rejected"
    batch["decision_at"] = now
    batch["reviewed_by"] = reviewed_by
    batch["decision_count"] = len(ids)
    save_json(BATCH_FILE, manifest)
    save_json(MARKET_STATE_FILE, market_state)
    if action == "market_approve":
        return {"answer": f"Approved all {len(ids)} Reel(s). Freshness, media-integrity, duplicate and publishing checks will now run.", "retryable": False, "approved_ids": approved_ids}
    return {"answer": f"Rejected all {len(ids)} Reel(s). None will be published.", "retryable": False, "approved_ids": []}


def main():
    state = load_json(STATE_FILE, {"update_offset": 0})
    queue = load_json(QUEUE_FILE, {"items": [], "telegram_sent": []})
    market_state = load_json(MARKET_STATE_FILE, {"signals": {}, "runs": []})
    if isinstance(queue, list):
        queue = {"items": queue, "telegram_sent": []}
    if not isinstance(queue, dict):
        queue = {"items": [], "telegram_sent": []}
    market_state.setdefault("signals", {})
    if not isinstance(market_state["signals"], dict):
        market_state["signals"] = {}
    queue_by_id = {
        item.get("content_id"): item
        for item in queue.get("items", [])
        if isinstance(item, dict) and item.get("content_id")
    }
    offset = int(state.get("update_offset", 0))
    retries = state.setdefault("callback_retries", {})
    if not isinstance(retries, dict):
        retries = {}
        state["callback_retries"] = retries
    deadline = time.time() + max(5, int(os.getenv("POLL_SECONDS", "240")))
    processed_any = False
    market_approved_ids = []
    educational_approved_ids = []

    print(f"Starting offset: {offset}")
    while time.time() < deadline:
        result = api(
            "getUpdates",
            {"offset": offset, "timeout": 5, "allowed_updates": json.dumps(["callback_query"])},
            timeout=15,
        )
        print(f"Telegram updates received: {len(result)}")
        if not result:
            continue

        next_offset = offset
        blocked = False
        for update in result:
            update_id = int(update["update_id"])
            callback = update.get("callback_query")
            retryable = False
            strip_buttons = False
            if callback and not is_authorized_callback(callback):
                callback_id = str(callback.get("id", ""))
                try:
                    api("answerCallbackQuery", {
                        "callback_query_id": callback_id,
                        "text": "Not authorized. No decision was saved.",
                        "show_alert": "true",
                    })
                except Exception as exc:
                    print(f"Unauthorized callback acknowledgement skipped: {type(exc).__name__}")
                print("Ignored Telegram approval callback from unauthorized chat/user.")
                callback = None
            if callback:
                data = str(callback.get("data", ""))
                callback_id = str(callback.get("id", ""))
                reviewer = _reviewer_label(callback)

                if data.startswith(("reel_batch_approve:", "reel_batch_reject:")):
                    action_name, batch_id = data.split(":", 1)
                    action = "market_approve" if action_name == "reel_batch_approve" else "market_reject"
                    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    outcome = apply_educational_batch_decision(batch_id, action, now, reviewer, market_state, queue_by_id)
                    answer = outcome["answer"]
                    retryable = outcome["retryable"]
                    for content_id in outcome["approved_ids"]:
                        if content_id not in educational_approved_ids:
                            educational_approved_ids.append(content_id)
                    print(f"Daily educational Reel batch {batch_id}: {answer}")
                elif data.startswith(("market_approve:", "market_reject:", "a:", "r:")):
                    action, signal_id = data.split(":", 1)
                    action = {"a": "market_approve", "r": "market_reject"}.get(action, action)
                    record = market_state["signals"].get(signal_id)
                    if not record:
                        record = recover_educational_record(signal_id)
                        if record:
                            market_state["signals"][signal_id] = record
                    if not record:
                        answer = "This draft is no longer available. No decision was saved."
                        retryable = True
                    elif record.get("status") == "expired" or record.get("expired_at"):
                        answer = "This approval has expired. No decision was saved and no post will be made; a fresh draft is required."
                        print(f"Ignored approval callback for expired draft: {signal_id}")
                    elif record.get("content_type") == "educational_reel" and not sync_metadata_preflight(signal_id):
                        answer = "Draft metadata is missing or mismatched. No decision was saved."
                        print(f"Blocked approval for missing/mismatched educational metadata: {signal_id}")
                        retryable = True
                    else:
                        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        changed = apply_market_decision(record, action, now, reviewer)
                        if not changed:
                            answer = "Already decided. The earlier decision was preserved."
                            print(f"Duplicate/conflicting callback ignored: {signal_id}")
                        elif record.get("content_type") == "educational_reel":
                            synced = sync_educational_metadata(signal_id, action, now, reviewer)
                            if not synced:
                                record["status"] = "pending_approval"
                                record["approval_status"] = "pending"
                                record["approval"] = {"required": True, "status": "pending", "mode": "human_review"}
                                record["fact_check"] = {"status": "needs_human_review"}
                                answer = "Draft metadata could not be updated. No decision was committed."
                                print(f"Metadata write failed for educational draft: {signal_id}")
                                retryable = True
                            else:
                                if signal_id in queue_by_id:
                                    queue_by_id[signal_id]["status"] = "approved" if action == "market_approve" else "rejected"
                                    queue_by_id[signal_id]["processed"] = True
                                    queue_by_id[signal_id]["decided_at"] = now
                                if action == "market_approve" and signal_id not in educational_approved_ids:
                                    educational_approved_ids.append(signal_id)
                                answer = (
                                    "Approval recorded. Reel is queued for the publishing eligibility checks."
                                    if action == "market_approve"
                                    else "Rejected — no public post."
                                )
                                save_json(MARKET_STATE_FILE, market_state)
                                print(f"Educational Reel decision recorded: {signal_id} ({record['approval_status']}).")
                        else:
                            if action == "market_approve" and signal_id not in market_approved_ids:
                                market_approved_ids.append(signal_id)
                            answer = (
                                "Approved — publishing eligibility checks will run."
                                if action == "market_approve" else "Rejected — no public post."
                            )
                            save_json(MARKET_STATE_FILE, market_state)
                            print(f"Market scenario decision recorded: {signal_id} ({record['approval_status']}).")
                else:
                    answer = "Unsupported approval button. No decision was saved."
                    print("Ignoring unsupported Telegram callback type; no decision was saved.")

                try:
                    api("answerCallbackQuery", {
                        "callback_query_id": callback_id, "text": answer, "show_alert": "false",
                    })
                except Exception as exc:
                    print(f"Callback acknowledgement skipped: {type(exc).__name__}")
                if not retryable:
                    send_decision_confirmation(callback, answer)
                strip_buttons = not retryable
                message = callback.get("message") or {}
                chat_id = (message.get("chat") or {}).get("id")
                message_id = message.get("message_id")
                if strip_buttons and chat_id and message_id:
                    try:
                        api("editMessageReplyMarkup", {
                            "chat_id": chat_id, "message_id": message_id,
                            "reply_markup": json.dumps({"inline_keyboard": []}),
                        })
                    except Exception as exc:
                        print(f"Button removal skipped: {type(exc).__name__}")

            attempts = int(retries.get(str(update_id), 0))
            consume = not retryable
            if retryable:
                attempts += 1
                retries[str(update_id)] = attempts
                if attempts >= MAX_CALLBACK_RETRIES:
                    consume = True
                    print(f"Callback {update_id} remained blocked after {attempts} attempts; consuming to prevent a permanent stall.")
                    if callback:
                        message = callback.get("message") or {}
                        chat_id = (message.get("chat") or {}).get("id")
                        message_id = message.get("message_id")
                        if chat_id and message_id:
                            try:
                                api("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id, "reply_markup": json.dumps({"inline_keyboard": []})})
                            except Exception as exc:
                                print(f"Button removal after retry cap skipped: {type(exc).__name__}")
            if consume:
                retries.pop(str(update_id), None)
                if not blocked:
                    next_offset = update_id + 1
            else:
                blocked = True
                next_offset = update_id
            processed_any = True
        if next_offset != offset:
            offset = next_offset
            state["update_offset"] = offset
        if processed_any:
            break

    queue["items"] = list(queue_by_id.values())
    save_json(QUEUE_FILE, queue)
    save_json(STATE_FILE, state)
    if processed_any:
        print(f"Saved next offset: {state['update_offset']}")
    else:
        print("No Telegram approval callbacks found during this run.")
    write_output({
        "market_approved": "true" if market_approved_ids else "false",
        "market_signal_id": market_approved_ids[0] if market_approved_ids else "",
        "market_approved_ids": ",".join(market_approved_ids),
        "educational_approved": "true" if educational_approved_ids else "false",
        "educational_approved_ids": ",".join(educational_approved_ids),
    })


def sync_metadata_preflight(content_id: str) -> bool:
    if not content_id or any(ch not in SAFE_ID for ch in content_id):
        return False
    content = load_json(OUTPUT_DIR / f"{content_id}.json", None)
    return isinstance(content, dict) and content.get("content_id") == content_id


def recover_educational_record(content_id: str):
    """Rebuild a missing approval-state index entry from its authoritative draft metadata."""
    if not content_id or any(ch not in SAFE_ID for ch in content_id):
        return None
    content = load_json(OUTPUT_DIR / f"{content_id}.json", None)
    if not isinstance(content, dict) or content.get("content_id") != content_id:
        return None
    approval = content.get("approval") if isinstance(content.get("approval"), dict) else {}
    safety = content.get("safety_check") if isinstance(content.get("safety_check"), dict) else {}
    if (
        str(content.get("status", "")).lower() != "pending_approval"
        or approval.get("required") is not True
        or str(approval.get("status", "")).lower() != "pending"
        or content.get("human_approval_required") is not True
        or safety.get("passed") is not True
        or not (content.get("reel_generated") is True or content.get("video_url"))
    ):
        return None

    topic = content.get("topic") if isinstance(content.get("topic"), dict) else {}
    social = content.get("social") if isinstance(content.get("social"), dict) else {}
    caption = str(social.get("caption", content.get("caption", "")))
    hashtags = social.get("hashtags", content.get("hashtags", []))
    if isinstance(hashtags, list):
        caption = (caption + "\n\n" + " ".join(str(tag) for tag in hashtags)).strip()
    created_at = str(content.get("created_at") or content.get("generated_at") or "")
    return {
        "content_type": "educational_reel",
        "content_id": content_id,
        "metadata_path": str(OUTPUT_DIR / f"{content_id}.json"),
        "status": "pending_approval",
        "approval_status": "pending",
        "approval_mode": "human_review",
        "created_at": created_at,
        "human_approval_required": True,
        "signal": {
            "signal_id": content_id,
            "symbol": "EDUCATIONAL_REEL",
            "as_of": created_at,
            "title": str(topic.get("title", content_id)),
        },
        "copy": {"telegram_html": caption},
        "card_path": str(content.get("video", f"output/media/{content_id}.mp4")),
        "fact_check": {
            "status": "needs_human_review",
            "safety_screened_at": safety.get("screened_at") or safety.get("checked_at") or "",
            "notes": [
                "Recovered from the matching pending educational draft metadata.",
                "Human approval remains required; publishing eligibility checks still apply.",
            ],
        },
        "publishing": {},
    }


if __name__ == "__main__":
    main()
