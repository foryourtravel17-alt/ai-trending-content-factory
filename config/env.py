"""Canonical environment-variable resolution for both Bullseye pipelines."""
from __future__ import annotations
import os
import hashlib
import json
from datetime import datetime, timezone, timedelta


def first_nonempty(*names: str, default: str = "") -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    return default


def llm_settings() -> dict:
    """Return bounded, server-side LLM settings; disabled unless explicitly enabled."""
    enabled_value = os.getenv("LLM_ENABLED", "false").strip().lower()
    enabled = enabled_value in {"true", "1", "yes", "on"}
    free_only_value = os.getenv("LLM_FREE_ONLY", "false").strip().lower()
    free_only = free_only_value in {"true", "1", "yes", "on"}
    # Preserve the existing Venice default for deployments that already use
    # LLM_API_KEY without setting a provider URL. Muapi must be selected
    # explicitly, so an old credential is never sent to a different provider.
    base_url = first_nonempty(
        "LLM_BASE", "LLM_BASE_URL",
        default="https://api.venice.ai/api/v1",
    ).rstrip("/")
    try:
        timeout = float(os.getenv("LLM_TIMEOUT", "20"))
    except (TypeError, ValueError):
        timeout = 20.0
    timeout = min(max(timeout, 1.0), 120.0)
    try:
        max_output_tokens = int(os.getenv("LLM_MAX_OUTPUT_TOKENS", "350"))
    except (TypeError, ValueError):
        max_output_tokens = 350
    max_output_tokens = min(max(max_output_tokens, 1), 2048)
    # Keep the previous model default only for the previous default provider.
    # A non-default provider must have an explicitly selected model ID.
    default_model = "llama-3.3-70b" if "venice.ai" in base_url.lower() else ""
    return {
        "enabled": enabled,
        "free_only": free_only,
        "base_url": base_url,
        "api_key": first_nonempty("LLM_API_KEY"),
        "model": first_nonempty("LLM_MODEL", default=default_model),
        "timeout": timeout,
        "max_output_tokens": max_output_tokens,
    }


def human_approval_required() -> bool:
    """Fail closed: unset or ambiguous values require human approval."""
    value = os.getenv("HUMAN_APPROVAL", "").strip().lower()
    return value not in {"false", "0", "no", "off"}


def approval_hash(content: dict) -> str:
    basis = {
        "content_id": content.get("content_id"),
        "version": content.get("content_version", 1),
        "created_at": content.get("created_at"),
        "title": (content.get("topic") or {}).get("title"),
        "hook": (content.get("script") or {}).get("hook"),
        "body": (content.get("script") or {}).get("body"),
    }
    return hashlib.sha256(json.dumps(basis, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def is_content_fresh(created_at: str, max_age_hours: int = 24, now: datetime | None = None) -> bool:
    try:
        created = datetime.fromisoformat(str(created_at).replace("Z", "+00:00"))
        if created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        current = now or datetime.now(timezone.utc)
        if current.tzinfo is None:
            current = current.replace(tzinfo=timezone.utc)
        age = current.astimezone(timezone.utc) - created.astimezone(timezone.utc)
        return timedelta(0) <= age <= timedelta(hours=max_age_hours)
    except (TypeError, ValueError):
        return False


def content_is_approved(content: dict) -> bool:
    fact = (content.get("fact_check") or {}).get("status")
    safety = (content.get("safety_check") or {}).get("passed") is True
    if content.get("status") != "approved_for_publishing":
        return False
    if fact not in {"passed", "verified", "approved"} or not safety:
        return False
    if human_approval_required():
        approval = content.get("approval") or {}
        try:
            version_matches = int(approval.get("version", 0)) == int(content.get("content_version", 1))
        except (TypeError, ValueError):
            version_matches = False
        return (
            approval.get("required") is True
            and approval.get("status") == "approved"
            and content.get("status") == "approved_for_publishing"
            and version_matches
            and approval.get("content_hash") == approval_hash(content)
        )
    return True
