"""Daily NIFTY and BANK NIFTY SMA20 + volume-spike observations."""
from __future__ import annotations
import html, json, logging, os
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import yfinance as yf
from agents.analyst import analyze
from agents.card import render_card
from agents.charts import render_chart
from agents.copy import build_copy
from agents.publisher import publish
from agents.qa import STATE_PATH, load_state, validate
from agents.scout import compute_indicators, slugify

IST = ZoneInfo("Asia/Kolkata")
logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("daily_index_observation")
SYMBOLS = {"^NSEI": "NIFTY 50", "^NSEBANK": "BANK NIFTY"}


def _normalize_daily(raw: pd.DataFrame, symbol: str) -> pd.DataFrame:
    if raw is None or raw.empty:
        raise ValueError(f"{symbol}: Yahoo Finance returned no daily candles.")
    frame = raw.copy()
    if isinstance(frame.columns, pd.MultiIndex):
        matched = False
        for level in range(frame.columns.nlevels):
            if symbol in frame.columns.get_level_values(level):
                frame = frame.xs(symbol, axis=1, level=level, drop_level=True)
                matched = True
                break
        if not matched:
            frame.columns = frame.columns.get_level_values(0)
    frame.columns = [str(column).title() for column in frame.columns]
    if not {"Open", "High", "Low", "Close"}.issubset(frame.columns):
        raise ValueError(f"{symbol}: required OHLC fields are missing.")
    if "Volume" not in frame.columns:
        frame["Volume"] = np.nan
    frame = frame[~frame.index.duplicated(keep="last")].sort_index()
    frame = frame.dropna(subset=["Open", "High", "Low", "Close"])
    if frame.index.tz is None:
        frame.index = frame.index.tz_localize(IST)
    else:
        frame.index = frame.index.tz_convert(IST)
    # Never use today's partial daily candle.
    frame = frame[frame.index.date < datetime.now(IST).date()]
    frame = frame.tail(50).copy()
    if len(frame) < 50:
        raise ValueError(f"{symbol}: only {len(frame)} completed daily candles; 50 required.")
    return frame


def fetch_daily_ohlc(symbol: str) -> pd.DataFrame:
    log.info("Fetching 50 completed daily candles for %s", symbol)
    raw = yf.Ticker(symbol).history(
        period="6mo", interval="1d", auto_adjust=True, actions=False, timeout=25
    )
    return _normalize_daily(raw, symbol)


def add_daily_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    df = compute_indicators(frame)
    df["SMA20"] = df["Close"].rolling(20, min_periods=20).mean()
    df["VOLUME_AVG20"] = df["Volume"].shift(1).rolling(20, min_periods=20).mean()
    df["PREVIOUS_20_HIGH"] = df["High"].shift(1).rolling(20, min_periods=20).max()
    df["PREVIOUS_20_LOW"] = df["Low"].shift(1).rolling(20, min_periods=20).min()
    return df


def make_daily_signal(symbol: str, label: str, frame: pd.DataFrame,
                      volume_multiplier: float = 1.5) -> dict | None:
    if frame is None or frame.empty:
        return None
    row = frame.iloc[-1]
    required = ["Close", "SMA20", "Volume", "VOLUME_AVG20", "ATR14",
                "PREVIOUS_20_HIGH", "PREVIOUS_20_LOW", "EMA20", "EMA50", "RSI14"]
    if any(row.get(key) is None or not np.isfinite(float(row.get(key))) for key in required):
        log.warning("%s: required price/volume indicators unavailable; no signal.", symbol)
        return None
    close, sma20 = float(row["Close"]), float(row["SMA20"])
    volume, volume_average, atr = float(row["Volume"]), float(row["VOLUME_AVG20"]), float(row["ATR14"])
    if close <= 0 or atr <= 0 or volume <= 0 or volume_average <= 0:
        log.warning("%s: missing/zero index volume or invalid ATR; no signal.", symbol)
        return None
    volume_ratio = volume / volume_average
    if close <= sma20 or volume_ratio < volume_multiplier:
        log.info("%s: SMA20/volume-spike conditions not met.", symbol)
        return None
    previous_close = float(frame["Close"].iloc[-2])
    previous_sma = float(frame["SMA20"].iloc[-2])
    breakout = close > float(row["PREVIOUS_20_HIGH"])
    reversal = previous_close <= previous_sma and close > sma20
    if breakout:
        setup_type = "Breakout"
    elif reversal:
        setup_type = "Reversal"
    else:
        log.info("%s: no confirmed breakout/reclaim; no signal.", symbol)
        return None

    entry, risk = close, atr
    stop, tp1, tp2, tp3 = entry - risk, entry + risk, entry + 2 * risk, entry + 3 * risk
    timestamp = frame.index[-1]
    as_of = timestamp.tz_convert("UTC").to_pydatetime().isoformat()
    session_date = timestamp.strftime("%Y-%m-%d")
    signal_id = f"{slugify(symbol)}-{session_date}-daily-{setup_type.lower()}"
    confidence = "High" if setup_type == "Breakout" and volume_ratio >= 2.0 else "Medium"
    return {
        "signal_id": signal_id, "slug": signal_id, "symbol": symbol, "label": label,
        "region": "INDIA", "language": "Hinglish", "direction": "LONG",
        "setup_type": setup_type, "timeframe": "1d",
        "entry": entry, "stop_loss": stop, "tp1": tp1, "tp2": tp2, "tp3": tp3,
        "targets": [tp1, tp2, tp3], "rr_tp2": 2.0,
        "ema20": float(row["EMA20"]), "ema50": float(row["EMA50"]),
        "rsi14": float(row["RSI14"]), "macd": float(row["MACD"]),
        "macd_signal": float(row["MACD_SIGNAL"]), "macd_hist": float(row["MACD_HIST"]),
        "atr14": atr, "sma20": sma20, "volume": volume,
        "volume_average20": volume_average, "volume_ratio": volume_ratio,
        "support": float(row["PREVIOUS_20_LOW"]),
        "resistance": float(row["PREVIOUS_20_HIGH"]),
        "as_of": as_of, "session_date": session_date,
        "confidence": confidence, "score": 80 if confidence == "High" else 65,
        "data_source": "Yahoo Finance daily OHLC; last completed session",
        "disclaimer": "Educational market observation; not a verified win probability or guaranteed outcome.",
    }


def format_signal(signal: dict, analyst: dict) -> str:
    view = html.escape(str(analyst.get("view", ""))[:160])
    return (
        "🎯 <b>BULLSEYE VIP SIGNAL</b>\n"
        f"Symbol: {html.escape(signal['label'])}\n"
        f"Type: {html.escape(signal['setup_type'])}\n"
        f"Entry: {signal['entry']:,.2f}\n"
        f"Target: {signal['tp1']:,.2f} / {signal['tp2']:,.2f}\n"
        f"SL: {signal['stop_loss']:,.2f}\n"
        f"Confidence: {html.escape(signal['confidence'])}\n\n"
        "<i>Educational Observation based on automated structure.</i>\n\n"
        f"Daily close: {signal['session_date']} | Volume: {signal['volume_ratio']:.2f}x 20-day average\n"
        f"{view}\n\n"
        "⚠️ Confidence is a rule-confluence label, not a measured win rate. "
        "Levels can fail; verify price before acting.\n\n"
        "📚 Want to learn the method behind these observations? Join the Bullseye Theory course (₹999). Course details in the pinned post."
    )[:1000]


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_PATH.with_suffix(".tmp")
    temp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(STATE_PATH)


def _generate(state: dict) -> tuple[int, int, int]:
    generated = skipped = errors = 0
    for symbol, label in SYMBOLS.items():
        try:
            frame = add_daily_indicators(fetch_daily_ohlc(symbol))
            signal = make_daily_signal(symbol, label, frame)
            if signal is None:
                skipped += 1
                continue
            signal_id = signal["signal_id"]
            prior = state.setdefault("signals", {}).get(signal_id)
            if prior:
                log.info("%s: duplicate daily observation already recorded; skipped.", symbol)
                skipped += 1
                continue
            ok, reason = validate(signal, state)
            if not ok:
                log.info("%s: QA rejected daily observation: %s", symbol, reason)
                skipped += 1
                continue
            chart_path = render_chart(frame, signal)
            card_path = render_card(signal)
            analyst = analyze(signal)
            copy = build_copy(signal, analyst)
            copy["telegram_html"] = format_signal(signal, analyst)
            record = {
                "signal": signal, "analyst": analyst, "copy": copy,
                "chart_path": str(chart_path), "card_path": str(card_path),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "publishing": {}, "approval_status": "pending",
                "human_approval_required": True,
                "approval": {"required": True, "status": "pending", "mode": "human_review"},
                "content_type": "daily_index_observation", "status": "generated",
            }
            state["signals"][signal_id] = record
            save_state(state)
            generated += 1
            log.info("%s: %s %s observation generated (volume %.2fx).",
                     symbol, signal["setup_type"], signal["confidence"], signal["volume_ratio"])
        except Exception as exc:
            errors += 1
            log.exception("%s: daily analysis failed (%s); continuing.", symbol, type(exc).__name__)
    return generated, skipped, errors


def _publish_prepared(state: dict, dry_run: bool) -> tuple[int, int]:
    sent = errors = 0
    for signal_id, record in list(state.get("signals", {}).items()):
        signal = record.get("signal", {}) if isinstance(record, dict) else {}
        if signal.get("timeframe") != "1d" or record.get("status") not in {"generated", "publish_failed", "partial"}:
            continue
        try:
            card_path = Path(record.get("card_path", ""))
            if not card_path.is_file():
                log.warning("%s: prepared card missing; skipping.", signal_id)
                continue
            updated = publish(signal, record["copy"], card_path, record, dry_run=dry_run)
            state["signals"][signal_id] = updated
            save_state(state)
            sent += 1
        except Exception:
            errors += 1
            record["status"] = "publish_failed"
            record["last_error"] = "See GitHub Actions logs; credentials and response bodies are redacted."
            save_state(state)
            log.exception("%s: approval-draft delivery failed.", signal_id)
    return sent, errors


def main() -> int:
    dry_run = os.getenv("DRY_RUN", "1").strip().lower() in {"1", "true", "yes"}
    publish_only = os.getenv("PUBLISH_ONLY", "false").strip().lower() == "true"
    state = load_state()
    if publish_only:
        sent, errors = _publish_prepared(state, dry_run)
        log.info("Daily index publish phase: approval_drafts=%s errors=%s dry_run=%s", sent, errors, dry_run)
        return 1 if errors and sent == 0 else 0
    generated, skipped, errors = _generate(state)
    log.info("Daily index generation summary: generated=%s skipped=%s errors=%s dry_run=%s",
             generated, skipped, errors, dry_run)
    return 1 if errors and generated == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
