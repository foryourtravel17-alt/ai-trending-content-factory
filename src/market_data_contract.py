"""Fail-closed contract for licensed market-data adapters.

This module deliberately contains no network client. Providers must be integrated
only after their written terms authorize automated access and paid redistribution.
Synthetic fixtures are for tests/previews only and can never be marked publishable.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any, Iterable


class MarketDataContractError(ValueError):
    """Raised when source permissions or market observations fail validation."""


@dataclass(frozen=True)
class ProviderPermissions:
    provider: str
    source_url: str
    licence_reference: str
    automated_access: bool
    storage: bool
    commercial_use: bool
    paid_redistribution: bool
    derived_charts: bool
    attribution_required: bool = True
    attribution_text: str = ""
    agreement_reference: str = ""
    synthetic: bool = False


@dataclass(frozen=True)
class MarketDataBatch:
    provider: str
    source_url: str
    licence_reference: str
    instrument: str
    exchange: str
    interval: str
    retrieved_at: str
    observed_at: str
    attribution: str
    provenance_sha256: str
    candles: tuple[dict[str, Any], ...]


def _parse_utc(value: str, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise MarketDataContractError(f"{field} is required")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise MarketDataContractError(f"{field} must be an ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise MarketDataContractError(f"{field} must include a timezone")
    return parsed.astimezone(timezone.utc)


def assert_provider_publishable(permission: ProviderPermissions) -> None:
    """Reject providers without explicit rights for the intended paid-channel use."""
    required_text = {
        "provider": permission.provider,
        "source_url": permission.source_url,
        "licence_reference": permission.licence_reference,
    }
    for field, value in required_text.items():
        if not isinstance(value, str) or not value.strip():
            raise MarketDataContractError(f"{field} is required")
    if not permission.source_url.startswith("https://"):
        raise MarketDataContractError("source_url must use HTTPS")
    if permission.synthetic:
        raise MarketDataContractError("synthetic data is test-only and cannot be published")
    required_rights = (
        "automated_access", "storage", "commercial_use",
        "paid_redistribution", "derived_charts",
    )
    missing = [name for name in required_rights if getattr(permission, name) is not True]
    if missing:
        raise MarketDataContractError(
            "provider is not approved for paid publishing; missing explicit rights: "
            + ", ".join(missing)
        )
    if permission.attribution_required and not permission.attribution_text.strip():
        raise MarketDataContractError("required source attribution is missing")
    if not permission.agreement_reference.strip():
        raise MarketDataContractError("written agreement/permission reference is required")


def validate_ohlc_batch(
    rows: Iterable[dict[str, Any]],
    *,
    permission: ProviderPermissions,
    instrument: str,
    exchange: str,
    interval: str,
    retrieved_at: str,
    max_age_minutes: int = 30,
) -> MarketDataBatch:
    """Validate provenance, permissions, timestamps and OHLC invariants."""
    assert_provider_publishable(permission)
    if not instrument.strip() or not exchange.strip():
        raise MarketDataContractError("instrument and exchange are required")
    if interval not in {"1m", "5m", "15m", "1h", "1d"}:
        raise MarketDataContractError("unsupported candle interval")
    if not isinstance(max_age_minutes, int) or max_age_minutes < 1:
        raise MarketDataContractError("max_age_minutes must be a positive integer")

    retrieved = _parse_utc(retrieved_at, "retrieved_at")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise MarketDataContractError(f"candle {index} must be an object")
        timestamp = _parse_utc(row.get("timestamp"), f"candle {index} timestamp")
        timestamp_text = timestamp.isoformat().replace("+00:00", "Z")
        if timestamp_text in seen:
            raise MarketDataContractError(f"duplicate candle timestamp: {timestamp_text}")
        seen.add(timestamp_text)
        values: dict[str, float] = {}
        for field in ("open", "high", "low", "close", "volume"):
            try:
                value = float(row[field])
            except (KeyError, TypeError, ValueError) as exc:
                raise MarketDataContractError(f"candle {index} has invalid {field}") from exc
            if not math.isfinite(value):
                raise MarketDataContractError(f"candle {index} {field} must be finite")
            values[field] = value
        if min(values["open"], values["high"], values["low"], values["close"]) <= 0:
            raise MarketDataContractError(f"candle {index} prices must be positive")
        if values["volume"] < 0:
            raise MarketDataContractError(f"candle {index} volume cannot be negative")
        if values["high"] < max(values["open"], values["close"], values["low"]):
            raise MarketDataContractError(f"candle {index} high is inconsistent")
        if values["low"] > min(values["open"], values["close"], values["high"]):
            raise MarketDataContractError(f"candle {index} low is inconsistent")
        normalized.append({"timestamp": timestamp_text, **values})

    if not normalized:
        raise MarketDataContractError("at least one OHLC candle is required")
    normalized.sort(key=lambda item: item["timestamp"])
    observed = _parse_utc(normalized[-1]["timestamp"], "latest candle timestamp")
    age_seconds = (retrieved - observed).total_seconds()
    if age_seconds < -60:
        raise MarketDataContractError("latest candle timestamp is in the future")
    if age_seconds > max_age_minutes * 60:
        raise MarketDataContractError(
            f"market data is stale ({age_seconds / 60:.1f} minutes old)"
        )

    payload = {
        "provider": permission.provider,
        "source_url": permission.source_url,
        "licence_reference": permission.licence_reference,
        "instrument": instrument.strip(),
        "exchange": exchange.strip(),
        "interval": interval,
        "retrieved_at": retrieved.isoformat().replace("+00:00", "Z"),
        "observed_at": observed.isoformat().replace("+00:00", "Z"),
        "attribution": permission.attribution_text.strip(),
        "candles": normalized,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    return MarketDataBatch(
        provider=payload["provider"],
        source_url=payload["source_url"],
        licence_reference=payload["licence_reference"],
        instrument=payload["instrument"],
        exchange=payload["exchange"],
        interval=payload["interval"],
        retrieved_at=payload["retrieved_at"],
        observed_at=payload["observed_at"],
        attribution=payload["attribution"],
        provenance_sha256=digest,
        candles=tuple(normalized),
    )
