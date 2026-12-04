#!/usr/bin/env python3
"""Publish three original, low-risk educational posts per day to the public Free channel."""
from __future__ import annotations

import html
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.telegram_delivery import api_request, send_once

IST = ZoneInfo("Asia/Kolkata")
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.environ.get("FREE_TELEGRAM_CHAT_ID", "@bullseye_theory").strip()
STATE_PATH = ROOT / "output" / "free_daily_publish_state.json"
SLOTS = ("morning", "afternoon", "evening")
SLOT_HOURS = {"morning": (6, 10), "afternoon": (11, 15), "evening": (16, 22)}
DISCLAIMER = "Educational content only — not financial advice. No buy/sell recommendation."

# 21 evergreen lessons: 3 distinct posts for each weekday in a weekly rotation.
LESSONS = [
    ("Market Structure 101", "Price action ko sirf green/red candles se judge mat karo. Higher High + Higher Low uptrend structure ka clue hai; Lower High + Lower Low downtrend ka.", "Chart drill: last 20 candles mein swing highs/lows mark karo. Kya structure consistently higher hai ya lower?", "Common trap: ek single big candle ko trend reversal samajh lena."),
    ("Support vs Resistance", "Support/resistance exact laser lines nahi, decision zones hote hain. Repeated reactions zone ko meaningful banate hain; ek touch alone proof nahi.", "Chart drill: ek completed chart par 2 reaction zones mark karo aur note karo price ne wahan kaise react kiya.", "Common trap: har small pause ko major support bana dena."),
    ("Candlestick Context", "Candle ka meaning uski location aur previous structure se aata hai. Long wick rejection ka clue ho sakti hai, confirmation nahi.", "Chart drill: same pin-bar shape ko trend, range aur breakout ke baad compare karo.", "Common trap: candle pattern ko context ke bina trade signal samajhna."),
    ("Trend or Range?", "Trend mein swings ek direction mein progress karte hain. Range mein price boundaries ke beech rotate karta hai; dono environments ka behaviour alag hota hai.", "Chart drill: 30 candles ko trend/range label karo aur apne reason likho.", "Common trap: range ke middle mein breakout expect karna."),
    ("Breakout Confirmation", "Breakout ko sirf level cross karne se confirm mat mano. Candle close, follow-through aur retest behaviour ko observe karo.", "Chart drill: historical chart par failed aur sustained breakouts ke examples compare karo.", "Common trap: intrabar spike par jaldi conclusion nikalna."),
    ("Retest Basics", "Retest mein old resistance support ki tarah ya old support resistance ki tarah behave kar sakta hai. Role reversal possible hai, guaranteed nahi.", "Chart drill: ek breakout ke baad next 3–5 candles ka behaviour annotate karo.", "Common trap: har pullback ko successful retest keh dena."),
    ("Volume: Participation Clue", "Volume activity ka context deta hai. Price move ke saath rising volume participation ka clue ho sakta hai, lekin volume alone direction predict nahi karta.", "Chart drill: high-volume expansion aur low-volume drift ko side by side compare karo.", "Common trap: volume spike ko automatic buy/sell signal samajhna."),
    ("Risk Comes First", "Position size decide karne se pehle invalidation point aur acceptable risk define karo. Risk fixed rakhna analysis ko disciplined banata hai.", "Chart drill: hypothetical entry aur invalidation mark karo; position size ko risk budget ke hisaab se calculate karne ka practice karo.", "Common trap: loss ke baad stop ko door shift karna."),
    ("Risk–Reward Is Not a Promise", "Risk–reward ratio ek planning tool hai, outcome guarantee nahi. High ratio bhi weak setup ko strong nahi banata.", "Chart drill: 3 hypothetical setups ka risk, reward aur invalidation likho; phir assumptions review karo.", "Common trap: sirf attractive target dekhna, probability aur context ignore karna."),
    ("Stop-Loss Discipline", "Stop-loss ka purpose predefined invalidation par risk limit karna hai. Stop ko random round number par nahi, setup logic ke basis par plan karo.", "Chart drill: chart par woh level mark karo jahan original trade idea invalid ho jayega.", "Common trap: stop hit hone par bina naye evidence ke turant re-entry."),
    ("Trading Psychology: FOMO", "FOMO aksar late entries karwata hai. Missed move ko chase karne ke bajaye next clear setup ka wait karna bhi process ka part hai.", "Chart drill: 5 historical moves identify karo jahan entry miss hui; likho chase karna kyon risky hota.", "Common trap: social-media excitement ko analysis samajhna."),
    ("Trading Journal", "Journal mein setup, context, planned risk, execution aur emotion record karo. Review se repeat hone wali process mistakes visible hoti hain.", "Chart drill: aaj ek hypothetical setup ka journal entry banao — result predict karne ki zaroorat nahi.", "Common trap: sirf profit/loss likhna, decision process nahi."),
    ("Multi-Timeframe Context", "Higher timeframe broader structure dikhata hai; lower timeframe detail. Dono ko combine karte waqt timeframe ka role pehle define karo.", "Chart drill: same instrument ka daily aur hourly chart dekho; trend, range aur key zones compare karo.", "Common trap: har timeframe ke signals ko equal importance dena."),
    ("Moving Average: What It Shows", "Moving average past prices ko smooth karta hai. Ye lagging context tool hai, future direction ka guarantee nahi.", "Chart drill: price SMA20 ke upar/neeche kab raha aur sideways phase mein average kaise flatten hua, observe karo.", "Common trap: moving-average cross ko standalone entry rule banana."),
    ("RSI: Momentum Context", "RSI momentum ko summarize karta hai. Overbought/oversold reading strong trend mein kaafi der reh sakti hai.", "Chart drill: trending aur ranging markets mein RSI behaviour compare karo.", "Common trap: RSI 70 par automatic sell ya 30 par automatic buy."),
    ("Volatility Awareness", "Volatility batati hai price kitna move kar raha hai, direction nahi. Volatility badhne par stops aur position sizing ko carefully review karna chahiye.", "Chart drill: quiet aur volatile sessions ke candle ranges compare karo.", "Common trap: wider candles ko guaranteed opportunity samajhna."),
    ("Plan the Invalidation", "Har market idea ke saath likho ki kaunsa observation idea ko wrong prove karega. Invalidation clear na ho to plan incomplete hai.", "Chart drill: kisi historical setup ke liye ek objective invalidation condition likho.", "Common trap: price opposite jaane par thesis ko baar-baar rewrite karna."),
    ("Avoid Overtrading", "Har market session mein quality setup zaroori nahi hota. No-trade decision bhi disciplined process ka valid outcome hai.", "Chart drill: 10 chart snapshots review karo aur sirf un setups ko mark karo jahan rules clearly match hote hain.", "Common trap: daily trade quota force karna."),
    ("Candles Need Confirmation", "One-candle patterns noisy hote hain. Follow-through, nearby levels aur broader structure ke saath hi unka context samjho.", "Chart drill: engulfing candles ke baad ke 3 bars compare karo — continuation aur failure dono examples dhoondo.", "Common trap: candle close se pehle prediction karna."),
    ("Liquidity Sweep Basics", "Price kabhi recent swing high/low ke paar jaakar wapas range mein aa sakta hai. Isse possible liquidity sweep ke roop mein study karo, certainty nahi.", "Chart drill: previous highs/lows ke around wick aur close behaviour annotate karo.", "Common trap: har wick ko manipulation label karna."),
    ("Build a Repeatable Checklist", "A simple checklist keeps analysis consistent: market context, setup, confirmation, invalidation, risk and review.", "Chart drill: apni 6-point checklist banao aur 5 old charts par bina trade liye test karo.", "Common trap: rules ko result dekhne ke baad change karna."),
]

def load_state(path: Path = STATE_PATH) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        value = {"version": 1, "posts": {}}
    if not isinstance(value, dict) or not isinstance(value.get("posts"), dict):
        raise RuntimeError("Free channel publish state is invalid; refusing to send.")
    return value

def save_state(state: dict, path: Path = STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)

def resolve_slot(now: datetime, requested: str = "auto") -> str:
    if requested in SLOTS:
        return requested
    if requested != "auto":
        raise ValueError("POST_SLOT must be morning, afternoon, evening, or auto.")
    hour = now.astimezone(IST).hour
    for slot, (start, end) in SLOT_HOURS.items():
        if start <= hour <= end:
            return slot
    raise ValueError("Auto slot is outside the three configured daily posting windows.")

def build_post(now: datetime, slot: str) -> str:
    local = now.astimezone(IST)
    slot_index = SLOTS.index(slot)
    lesson = LESSONS[(local.weekday() * 3 + slot_index) % len(LESSONS)]
    title, concept, drill, trap = lesson
    return (
        "🐂 <b>BULLSEYE THEORY — FREE LEARNING</b>\n"
        f"📅 {local.strftime('%d %b %Y')} | {slot.title()} lesson\n\n"
        f"📌 <b>{html.escape(title)}</b>\n\n"
        f"<b>Learn:</b> {html.escape(concept)}\n\n"
        f"📝 <b>Chart Drill:</b> {html.escape(drill)}\n\n"
        f"⚠️ <b>Common Trap:</b> {html.escape(trap)}\n\n"
        f"<i>{DISCLAIMER}</i>\n\n"
        "📚 Structured learning: Bullseye Theory Course — ₹999. Details: DM @bullseyetheory"
    )

def preflight_destination() -> None:
    """Verify the configured destination is a channel and this bot can post there."""
    if not TOKEN or not CHAT_ID:
        raise RuntimeError("TELEGRAM_BOT_TOKEN and FREE_TELEGRAM_CHAT_ID are required.")
    base_url = f"https://api.telegram.org/bot{TOKEN}"
    bot = api_request("getMe", {}, base_url=base_url, timeout=20)
    chat = api_request("getChat", {"chat_id": CHAT_ID}, base_url=base_url, timeout=20)
    if chat.get("type") != "channel":
        raise RuntimeError("Configured Free destination is not a Telegram channel.")
    member = api_request(
        "getChatMember",
        {"chat_id": CHAT_ID, "user_id": bot.get("id")},
        base_url=base_url,
        timeout=20,
    )
    if member.get("status") != "creator" and not (member.get("status") == "administrator" and member.get("can_post_messages") is True):
        raise RuntimeError("Bullseye bot is not confirmed as an administrator allowed to post in the Free channel.")

def publish_daily_post(now: datetime | None = None, slot: str | None = None, dry_run: bool | None = None,
                       state_path: Path = STATE_PATH) -> int:
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    local = now.astimezone(IST)
    selected = resolve_slot(local, slot or os.environ.get("POST_SLOT", "auto"))
    window_start, window_end = SLOT_HOURS[selected]
    if not (window_start <= local.hour <= window_end):
        print(
            f"Skipping stale Free lesson: scheduled slot {selected} is outside "
            f"its Asia/Kolkata delivery window ({window_start:02d}:00–{window_end:02d}:59); "
            f"current local time is {local.strftime('%H:%M')}."
        )
        return 0
    day_key = local.date().isoformat()
    post_key = f"{day_key}:{selected}"
    state = load_state(state_path)
    record = state["posts"].setdefault(post_key, {"date": day_key, "slot": selected, "publishing": {}})
    if str((record.get("publishing") or {}).get("telegram_dm", {}).get("status", "")).lower() in {"sent", "sending", "unknown"}:
        print(f"Duplicate/ambiguous Free channel post blocked: {post_key}")
        return 0
    message = build_post(local, selected)
    is_dry = os.environ.get("DRY_RUN", "false").lower() in {"1", "true", "yes"} if dry_run is None else dry_run
    if is_dry:
        print(f"DRY RUN — {post_key}\n{message}")
        return 0
    preflight_destination()
    result = send_once(
        record,
        lambda: api_request(
            "sendMessage",
            {"chat_id": CHAT_ID, "text": message, "parse_mode": "HTML", "disable_web_page_preview": "true"},
            base_url=f"https://api.telegram.org/bot{TOKEN}",
            timeout=30,
        ),
        lambda: save_state(state, state_path),
    )
    if result is None:
        print(f"Ambiguous/prior send blocked for {post_key}.")
        return 0
    print(f"Published Free channel {selected} lesson for {day_key}; Telegram message ID {result['message_id']}.")
    return 0

if __name__ == "__main__":
    raise SystemExit(publish_daily_post())
