#!/usr/bin/env python3
"""Create a branded, simulated educational chart and publish it to Premium Telegram.

Safe by default: publishing requires DRY_RUN=false and
PREMIUM_TELEGRAM_AUTOPUBLISH=true. All chart candles are deterministic synthetic
examples. This module never fetches market prices or news.
"""
from __future__ import annotations

import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

# When invoked as `python scripts/premium_telegram.py`, Python puts only the
# scripts/ directory at sys.path[0]. Add the repository root so the shared
# src.telegram_delivery package resolves the same way as it does in tests.
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.telegram_delivery import TelegramDeliveryRejected, TelegramDeliveryUnknown, send_once

BRAND = "BULLSEYE THEORY"
DISCLAIMER = (
    "EDUCATIONAL ONLY • SIMULATED CHART • NOT LIVE MARKET DATA • "
    "NOT INVESTMENT ADVICE"
)
LESSONS: list[dict[str, str]] = [
    {
        "pillar": "MARKET STRUCTURE",
        "title": "Breakout, Retest or Bull Trap?",
        "thesis": "A wick beyond resistance is only a test. Stronger evidence is a close beyond the range, follow-through and a retest that holds.",
        "observe": "1) Mark the prior range.  2) Wait for a candle close.  3) Check follow-through.  4) Study the retest and broader timeframe.",
        "confirm": "Acceptance: closes remain outside the range and the retest does not immediately fail.",
        "invalidate": "Failure: price returns inside the old range and cannot reclaim the breakout area.",
        "mistake": "Treating one large candle or one wick as confirmation.",
        "drill": "On the simulated chart, mark the range high, breakout close, retest and the exact point where the breakout idea is wrong.",
        "tag": "STRUCTURE LAB",
    },
    {
        "pillar": "RISK MANAGEMENT",
        "title": "Risk First. Position Size Second.",
        "thesis": "Position size should be derived from a pre-defined loss limit and the distance to the invalidation point—not from excitement about a setup.",
        "observe": "1) Define a hypothetical risk budget.  2) Locate invalidation.  3) Calculate stop distance.  4) Include fees, slippage and contract multipliers.",
        "confirm": "The planned size remains within the pre-set risk budget under realistic cost assumptions.",
        "invalidate": "If the stop is unclear, too wide, or the size breaches the risk budget, the plan is not valid.",
        "mistake": "Moving a stop farther away to avoid accepting a planned loss.",
        "drill": "Use fictional values only: calculate a sample position size, then stress-test a gap and slippage scenario.",
        "tag": "RISK LAB",
    },
    {
        "pillar": "TRADING PSYCHOLOGY",
        "title": "A Checklist Beats Impulse",
        "thesis": "A repeatable process separates a good decision from a lucky outcome. A no-trade decision can be the correct result.",
        "observe": "1) State the market structure.  2) Write the setup.  3) Define invalidation.  4) Set risk.  5) Name the reason to stand aside.",
        "confirm": "Every checklist item is specific and written before the hypothetical outcome is known.",
        "invalidate": "If the thesis changes after entry or the risk rule is unclear, stop and review the process.",
        "mistake": "Chasing a large candle or trying to recover a loss immediately.",
        "drill": "Write a five-line pre-trade plan in a journal before looking at the next candle.",
        "tag": "DISCIPLINE LAB",
    },
    {
        "pillar": "VOLUME & PRICE",
        "title": "Read Participation, Not Just Candle Colour",
        "thesis": "Volume is context. Compare it with a meaningful baseline and read it alongside location, candle spread and follow-through.",
        "observe": "1) Compare volume with its recent average.  2) Note where expansion occurs.  3) Check whether price follows through.  4) Avoid isolated readings.",
        "confirm": "Participation expands near a meaningful level and price action sustains the move rather than immediately fading.",
        "invalidate": "High volume with no progress can signal absorption or two-sided activity; it does not prove direction.",
        "mistake": "Calling every volume spike bullish or bearish without context.",
        "drill": "On the illustrative bars, compare the breakout bar's volume with the preceding average and describe what price did next.",
        "tag": "VOLUME LAB",
    },
    {
        "pillar": "MULTI-TIMEFRAME",
        "title": "Higher Timeframe Sets the Context",
        "thesis": "A lower-timeframe pattern is easier to interpret when it is aligned with the larger structure and a clearly defined decision area.",
        "observe": "1) Map higher-timeframe swings.  2) Mark range boundaries.  3) Drop to the execution timeframe.  4) Wait for evidence at the area.",
        "confirm": "The lower-timeframe setup has a clear location and does not contradict the broader structure without a reason.",
        "invalidate": "The higher-timeframe level fails or the lower-timeframe structure breaks before confirmation.",
        "mistake": "Treating every small timeframe signal as independent of the larger trend.",
        "drill": "Describe the same simulated structure in two timeframes and list what additional evidence the lower timeframe provides.",
        "tag": "TIMEFRAME LAB",
    },
]


def lesson_for(index: int = 0) -> dict[str, str]:
    return LESSONS[index % len(LESSONS)]


def build_post(index: int = 0) -> str:
    lesson = lesson_for(index)
    day = datetime.now(timezone.utc).strftime("%d %b %Y UTC")
    post = (
        f"🎯 {BRAND} | PREMIUM RESEARCH NOTE\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"{lesson['tag']} • {lesson['pillar']}\n"
        f"📌 {lesson['title']}\n\n"
        f"🔎 CORE READ\n{lesson['thesis']}\n\n"
        f"📊 WHAT TO STUDY\n{lesson['observe']}\n\n"
        f"✅ CONFIRMATION\n{lesson['confirm']}\n\n"
        f"⚠️ INVALIDATION\n{lesson['invalidate']}\n\n"
        f"🧠 COMMON TRAP\n{lesson['mistake']}\n\n"
        f"✍️ CHART DRILL\n{lesson['drill']}\n\n"
        f"{DISCLAIMER}\n"
        f"Prepared: {day}\n"
        f"#BullseyeTheory #TradingEducation #ChartStudy"
    )
    # Telegram photo captions are limited to 1024 characters. Keep the
    # complete disclaimer and hashtags; compact spacing first, then shorten
    # only the final drill text if a lesson still exceeds the platform limit.
    if len(post) > 1024:
        post = post.replace("\\n\\n", "\\n")
    if len(post) > 1024:
        footer = f"\\n{DISCLAIMER}\\n#BullseyeTheory #TradingEducation #ChartStudy"
        body = post.split(f"\\n{DISCLAIMER}\\n", 1)[0]
        budget = 1024 - len(footer)
        body = body[:budget].rsplit(" ", 1)[0].rstrip()
        post = body + footer
    if len(post) > 1024:
        raise ValueError(f"Telegram photo caption exceeds 1024 characters after safe compaction: {len(post)}")
    return post


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def build_chart(index: int = 0, output_path: str = "/tmp/bullseye-premium-chart.png") -> str:
    """Render a 1080x1350 branded chart with synthetic candles and volume."""
    lesson = lesson_for(index)
    width, height = 1080, 1350
    image = Image.new("RGB", (width, height), "#07110f")
    draw = ImageDraw.Draw(image)
    # Subtle panel structure.
    draw.rounded_rectangle((38, 38, 1042, 1312), radius=34, fill="#0c1c18", outline="#1c4938", width=3)
    draw.text((82, 78), BRAND, font=_font(40, True), fill="#f0f7f1")
    draw.text((84, 136), "PREMIUM CHART STUDY  /  " + lesson["pillar"], font=_font(21, True), fill="#71d69a")
    draw.text((84, 190), lesson["title"], font=_font(36, True), fill="#ffffff")
    draw.text((84, 246), "ILLUSTRATIVE PRICE ACTION  •  NOT LIVE MARKET DATA", font=_font(19, True), fill="#ffc96b")

    # Synthetic OHLC path: intentionally fictional and repeatable.
    closes = []
    value = 100.0
    for i in range(36):
        drift = 0.38 if 13 <= i <= 23 else (0.08 if i < 13 else -0.02)
        value += drift + math.sin(i * 1.17) * 0.72 + math.cos(i * 0.43) * 0.24
        closes.append(value)
    opens = [closes[0] - 0.55] + closes[:-1]
    highs = [max(o, c) + 0.45 + abs(math.sin(i)) * 0.35 for i, (o, c) in enumerate(zip(opens, closes))]
    lows = [min(o, c) - 0.42 - abs(math.cos(i)) * 0.32 for i, (o, c) in enumerate(zip(opens, closes))]
    volumes = [26 + int(abs(math.sin(i * 0.81)) * 30) for i in range(36)]
    volumes[22] = 88
    volumes[23] = 74

    left, right, top, bottom = 104, 976, 340, 930
    vtop, vbottom = 984, 1128
    pmin, pmax = min(lows) - 1, max(highs) + 1
    def yprice(v: float) -> float:
        return bottom - (v - pmin) / (pmax - pmin) * (bottom - top)

    # Grid and price-area labels.
    for j in range(6):
        y = top + j * (bottom - top) / 5
        draw.line((left, y, right, y), fill="#1b382f", width=2)
    candle_gap = (right - left) / len(closes)
    for i, (o, h, l, c) in enumerate(zip(opens, highs, lows, closes)):
        x = left + (i + 0.5) * candle_gap
        up = c >= o
        fill = "#42d392" if up else "#f06f70"
        draw.line((x, yprice(h), x, yprice(l)), fill=fill, width=4)
        y1, y2 = sorted((yprice(o), yprice(c)))
        draw.rectangle((x - 7, y1, x + 7, max(y1 + 3, y2)), fill=fill)
        vh = volumes[i] / max(volumes) * (vbottom - vtop)
        draw.rectangle((x - 7, vbottom - vh, x + 7, vbottom), fill="#286c50" if up else "#7b3e43")

    # 7-period moving average line.
    ma = []
    for i in range(len(closes)):
        start = max(0, i - 6)
        ma.append(sum(closes[start:i + 1]) / len(closes[start:i + 1]))
    points = [(left + (i + 0.5) * candle_gap, yprice(v)) for i, v in enumerate(ma)]
    draw.line(points, fill="#f5c76b", width=5, joint="curve")

    # Highlight a breakout/retest teaching zone.
    zone_y = yprice(max(highs[8:14]))
    draw.line((left, zone_y, right, zone_y), fill="#8e9f99", width=2)
    draw.rounded_rectangle((left + 300, zone_y - 42, left + 590, zone_y - 8), radius=10, fill="#173d2d")
    draw.text((left + 314, zone_y - 38), "PRIOR RANGE HIGH", font=_font(17, True), fill="#b8f2cf")

    # Mark breakout and retest areas.
    bx = left + (22 + 0.5) * candle_gap
    rx = left + (27 + 0.5) * candle_gap
    by = yprice(closes[22])
    ry = yprice(lows[27])
    draw.ellipse((bx - 12, by - 12, bx + 12, by + 12), outline="#f5c76b", width=4)
    draw.ellipse((rx - 12, ry - 12, rx + 12, ry + 12), outline="#71d69a", width=4)
    draw.text((left + 390, top + 18), "BREAKOUT TEST", font=_font(17, True), fill="#f5c76b")
    draw.text((left + 610, bottom - 52), "RETEST AREA", font=_font(17, True), fill="#71d69a")

    draw.text((84, 1154), "GREEN / RED = SYNTHETIC CANDLES     GOLD = 7-BAR AVERAGE", font=_font(17, True), fill="#b8cfc3")
    draw.text((84, 1196), "Use the caption for confirmation, invalidation and the learning drill.", font=_font(18), fill="#d9e8df")
    draw.text((84, 1254), "BULLSEYE THEORY  •  EDUCATION FIRST  •  RISK AWARENESS", font=_font(17, True), fill="#71d69a")

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True)
    return str(path)


def telegram_photo_request(token: str, chat_id: str, caption: str, image_path: str) -> dict[str, Any]:
    """Send one photo with its educational caption using Telegram's multipart API."""
    boundary = "----BullseyeTelegramBoundary7MA4YWxkTrZu0gW"
    fields = {"chat_id": chat_id, "caption": caption}
    chunks: list[bytes] = []
    for key, value in fields.items():
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
            value.encode("utf-8"),
            b"\r\n",
        ])
    file_bytes = Path(image_path).read_bytes()
    chunks.extend([
        f"--{boundary}\r\n".encode(),
        b'Content-Disposition: form-data; name="photo"; filename="bullseye-premium-chart.png"\r\n',
        b"Content-Type: image/png\r\n\r\n",
        file_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendPhoto",
        data=b"".join(chunks),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=40) as response:
            body = response.read().decode("utf-8", errors="replace")
            data = json.loads(body)
            if response.status >= 400 or not data.get("ok"):
                raise TelegramDeliveryRejected(f"Telegram sendPhoto rejected: {data.get('description', 'sendPhoto failed')}")
            return data
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read().decode("utf-8", errors="replace")).get("description", "HTTP error")
        except Exception:
            detail = "HTTP error"
        if exc.code >= 500:
            raise TelegramDeliveryUnknown(f"Telegram sendPhoto returned HTTP {exc.code}; automatic resend is blocked.") from None
        raise TelegramDeliveryRejected(f"Telegram sendPhoto rejected with HTTP {exc.code}; {detail}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise TelegramDeliveryUnknown(f"Telegram sendPhoto network outcome is unknown ({type(exc).__name__}); automatic resend is blocked.") from None


STATE_PATH = Path(os.getenv("PREMIUM_PUBLISH_STATE_PATH", "output/premium_publish_state.json"))


def load_publish_state(path: Path = STATE_PATH) -> dict[str, Any]:
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state = {"version": 1, "posts": {}}
    if not isinstance(state, dict) or not isinstance(state.get("posts"), dict):
        raise RuntimeError("Premium publish state is invalid; refusing to send.")
    return state


def save_publish_state(state: dict[str, Any], path: Path = STATE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def main() -> int:
    dry_run = os.getenv("DRY_RUN", "true").strip().lower() not in {"0", "false", "no"}
    allow_publish = os.getenv("PREMIUM_TELEGRAM_AUTOPUBLISH", "false").strip().lower() in {"1", "true", "yes"}
    try:
        lesson_index = int(os.getenv("LESSON_INDEX", "0"))
        post = build_post(lesson_index)
        chart_path = build_chart(lesson_index, os.getenv("PREMIUM_CHART_PATH", "/tmp/bullseye-premium-chart.png"))
    except (ValueError, IndexError, OSError) as exc:
        print(f"CONTENT ERROR: {exc}", file=sys.stderr)
        return 2

    print("=== PREMIUM TELEGRAM VISUAL POST PREVIEW ===")
    print(post)
    print(f"Chart generated: {chart_path}")
    print("Chart data: deterministic synthetic candles only; no market feed or news request.")
    print("=== END PREVIEW ===")
    print(json.dumps({"dry_run": dry_run, "autopublish_enabled": allow_publish}, indent=2))

    if dry_run:
        print("DRY RUN: no Telegram API request made.")
        return 0
    if not allow_publish:
        print("SAFE STOP: both DRY_RUN=false and PREMIUM_TELEGRAM_AUTOPUBLISH=true are required.", file=sys.stderr)
        return 3

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.getenv("PREMIUM_TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("CONFIG ERROR: TELEGRAM_BOT_TOKEN and PREMIUM_TELEGRAM_CHAT_ID are required.", file=sys.stderr)
        return 2
    try:
        state_path = Path(os.getenv("PREMIUM_PUBLISH_STATE_PATH", str(STATE_PATH)))
        state = load_publish_state(state_path)
        publish_day = datetime.now(timezone.utc).date().isoformat()
        record = state["posts"].setdefault(
            publish_day,
            {"date": publish_day, "lesson_index": lesson_index, "publishing": {}},
        )

        def send_photo_once() -> dict[str, Any]:
            response = telegram_photo_request(token, chat_id, post, chart_path)
            message = response.get("result", {}) if isinstance(response, dict) else {}
            message_id = message.get("message_id") if isinstance(message, dict) else None
            if message_id is None:
                raise TelegramDeliveryUnknown("Telegram sendPhoto response has no message_id; automatic resend is blocked.")
            return {"message_id": message_id}

        delivery = send_once(record, send_photo_once, lambda: save_publish_state(state, state_path))
        if delivery is None:
            print(f"DUPLICATE BLOCKED: a Premium post for {publish_day} is already sent or has an ambiguous delivery state.")
            return 0
        print(json.dumps({"published": True, "media_type": "photo", "message_id": delivery["message_id"]}, indent=2))
        return 0
    except Exception as exc:
        print(f"PUBLISH ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
