"""Run the autonomous market-content chain; each symbol fails independently."""
from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path

from agents.analyst import analyze
from agents.card import render_card
from agents.charts import render_chart
from agents.copy import build_copy
from agents.qa import STATE_PATH, load_state, validate
from agents.publisher import publish
from agents.scout import SYMBOLS, MAX_PER_REGION, StaleCandleError, scout_symbol

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(level=getattr(logging, LOG_LEVEL, logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("orchestrator")
OUTPUT = Path("output")
DRY_RUN = os.getenv("DRY_RUN", "0").strip().lower() in {"1", "true", "yes"}
HUMAN_APPROVAL = os.getenv("HUMAN_APPROVAL", "false").strip().lower() == "true"
GENERATE_ONLY = os.getenv("GENERATE_ONLY", "false").strip().lower() == "true"
PUBLISH_ONLY = os.getenv("PUBLISH_ONLY", "false").strip().lower() == "true"
PUBLISH_ONLY_SIGNAL_ID = os.getenv("PUBLISH_ONLY_SIGNAL_ID", "").strip()


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(STATE_PATH)


def _signal_is_fresh(signal: dict) -> bool:
    """Never publish an old prepared/draft signal after an outage or delayed approval."""
    try:
        as_of = datetime.fromisoformat(str(signal["as_of"]).replace("Z", "+00:00"))
        if as_of.tzinfo is None:
            as_of = as_of.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - as_of.astimezone(timezone.utc)).total_seconds() / 3600
    except (KeyError, TypeError, ValueError):
        return False
    timeframe = str(signal.get("timeframe", "")).lower()
    max_age = 96 if timeframe in {"1d", "daily"} else (36 if signal.get("symbol") in {"BTC-USD", "ETH-USD"} else 20)
    return -0.0833 <= age_hours <= max_age


def _expire_if_stale(signal_id: str, record: dict) -> bool:
    if _signal_is_fresh(record.get("signal", {})):
        return False
    record["status"] = "expired"
    record["expired_at"] = datetime.now(timezone.utc).isoformat()
    record["last_error"] = "Signal expired before publishing; a fresh market candle is required."
    log.warning("Signal %s expired before publishing; stale levels will not be posted.", signal_id)
    return True


def _retry_pending(state: dict) -> None:
    if DRY_RUN:
        return
    for signal_id, record in list(state.get("signals", {}).items()):
        if record.get("status") != "pending_approval":
            continue
        try:
            if _expire_if_stale(signal_id, record):
                save_state(state)
                continue
            if HUMAN_APPROVAL:
                continue
            card_path = Path(record.get("card_path", ""))
            if not card_path.exists():
                log.warning("Pending draft %s has no card image; skipping retry.", signal_id)
                continue
            updated = publish(record["signal"], record["copy"], card_path, record, dry_run=DRY_RUN)
            state["signals"][signal_id] = updated
            save_state(state)
        except Exception:
            log.exception("Pending draft publish retry failed for %s.", signal_id)
            record["last_error"] = "Retry failed; see Actions logs."
            save_state(state)


def _publish_prepared(state: dict) -> int:
    errors = 0
    for signal_id, record in list(state.get("signals", {}).items()):
        if PUBLISH_ONLY_SIGNAL_ID and signal_id != PUBLISH_ONLY_SIGNAL_ID:
            continue
        # Market orchestration shares data/state.json with educational Reels.
        # Only records with the market-signal schema belong in this publisher;
        # otherwise an MP4 path can be mistaken for a market-card PNG.
        if not isinstance(record, dict) or not isinstance(record.get("signal"), dict) or not isinstance(record.get("copy"), dict):
            continue
        if record.get("content_type") == "educational_reel":
            continue
        if record.get("status") not in {"generated", "publish_failed", "partial"}:
            continue
        try:
            if _expire_if_stale(signal_id, record):
                save_state(state)
                continue
            card_path = Path(record.get("card_path", ""))
            if not card_path.is_file():
                # The market publisher must not mutate shared state for a record
                # whose expected asset is absent; the owner workflow can recover it.
                log.warning(
                    "SKIP prepared market signal %s: expected card asset is missing (%s); "
                    "record status is unchanged and this item will not abort the publish batch.",
                    signal_id, card_path,
                )
                continue
            updated = publish(record["signal"], record["copy"], card_path, record, dry_run=DRY_RUN)
            state["signals"][signal_id] = updated
            state.setdefault("runs", []).append({
                "at": datetime.now(timezone.utc).isoformat(),
                "signal_id": signal_id, "status": updated.get("status"),
                "dry_run": DRY_RUN,
            })
            save_state(state)
        except Exception:
            errors += 1
            log.exception("Publish failed for prepared signal %s; continuing.", signal_id)
            record["status"] = "publish_failed"
            record["last_error"] = "See workflow logs for details."
            save_state(state)
    return errors


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    state = load_state()
    if PUBLISH_ONLY:
        errors = _publish_prepared(state)
        log.info("Publish-only run complete. errors=%s dry_run=%s", errors, DRY_RUN)
        return 1 if errors else 0

    _retry_pending(state)
    results = {"checked": 0, "signals": 0, "skipped": 0, "errors": 0}
    candidates = []
    for region, universe in SYMBOLS.items():
        region_candidates = []
        for symbol, label in universe.items():
            results["checked"] += 1
            try:
                analysis = scout_symbol(symbol, label, region)
                signal = analysis["signal"]
                if not signal:
                    results["skipped"] += 1
                    continue
                region_candidates.append((int(signal["score"]), signal, analysis["frame"]))
                log.info("%s: %s scenario, score=%s, as_of=%s",
                         symbol, signal["direction"], signal["score"], signal["as_of"])
            except StaleCandleError as exc:
                # Stale prices are a deliberate safety rejection, not a broken
                # pipeline. Count the symbol as skipped and never build/post it.
                results["skipped"] += 1
                log.warning("Symbol %s skipped: %s", symbol, exc)
            except Exception as exc:
                results["errors"] += 1
                log.warning("Symbol %s failed; continuing to next symbol: %s", symbol, exc)
        region_candidates.sort(key=lambda item: item[0], reverse=True)
        candidates.extend(region_candidates[:MAX_PER_REGION])

    for _, signal, frame in candidates:
        signal_id = signal["signal_id"]
        prior = state.setdefault("signals", {}).get(signal_id)
        # A previous DRY_RUN records generated signal IDs in shared state. When the
        # same fresh signal is later run live, allow it through once so it can enter
        # the normal human-approval queue instead of being permanently deduplicated.
        resume_dry_run = bool(
            not DRY_RUN
            and prior
            and prior.get("status") == "generated"
            and prior.get("last_run_mode") == "dry_run"
        )
        if prior and prior.get("status") not in {"pending_approval", "publish_failed"} and not resume_dry_run:
            log.info("Duplicate signal %s already recorded with status=%s; skipped.",
                     signal_id, prior.get("status"))
            results["skipped"] += 1
            continue
        try:
            chart_path = render_chart(frame, signal)
            card_path = render_card(signal)
            analyst = analyze(signal)
            copy = build_copy(signal, analyst)
            record = prior or {
                "signal": signal, "analyst": analyst, "copy": copy,
                "chart_path": str(chart_path), "card_path": str(card_path),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "publishing": {},
            }
            ok, reason = validate(signal, state)
            if not ok and not (
                prior and (
                    prior.get("status") in {"pending_approval", "publish_failed"}
                    or resume_dry_run
                )
            ):
                log.info("QA rejected %s: %s", signal_id, reason)
                results["skipped"] += 1
                continue
            record.update({
                "signal": signal, "analyst": analyst, "copy": copy,
                "chart_path": str(chart_path), "card_path": str(card_path),
            })
            state["signals"][signal_id] = record
            if GENERATE_ONLY:
                record["status"] = "generated"
                save_state(state)
                log.info("Generated chart/card/copy for %s; publishing deferred until after commit.", signal_id)
                results["signals"] += 1
                continue
            save_state(state)
            updated = publish(signal, copy, card_path, record, dry_run=DRY_RUN)
            state["signals"][signal_id] = updated
            state.setdefault("runs", []).append({
                "at": datetime.now(timezone.utc).isoformat(),
                "signal_id": signal_id, "status": updated.get("status"), "dry_run": DRY_RUN,
            })
            save_state(state)
            results["signals"] += 1
            log.info("Completed %s with status=%s.", signal_id, updated.get("status"))
        except Exception:
            results["errors"] += 1
            log.exception("Signal %s failed; other symbols continue.", signal_id)
            if signal_id in state.get("signals", {}):
                state["signals"][signal_id]["status"] = "publish_failed"
                state["signals"][signal_id]["last_error"] = "See workflow logs for details."
                save_state(state)
    log.info("Run summary: %s; dry_run=%s; generate_only=%s; human_approval=%s",
             results, DRY_RUN, GENERATE_ONLY, HUMAN_APPROVAL)
    if results["errors"] and results["signals"] == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
