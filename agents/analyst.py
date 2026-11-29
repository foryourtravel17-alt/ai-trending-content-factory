"""Write a transparent trader-view using optional, sandbox-safe AI commentary."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from agents.llm_provider import chat_completion
from config.env import llm_settings

log = logging.getLogger(__name__)


def _voice() -> str:
    path = Path("prompts/voice.txt")
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return "Write concise first-person trading education. Never promise returns or certainty."


def _fallback(signal: dict) -> dict:
    if signal.get("region") == "INDIA":
        return {
            "view": (
                f"Main {signal['label']} par {signal['direction'].lower()} scenario dekh raha hoon. "
                f"EMA20 EMA50 ke {'upar' if signal['ema20'] > signal['ema50'] else 'neeche'} hai; "
                f"RSI(14) {signal['rsi14']:.1f} hai. Structure hold nahi hua toh setup invalid ho sakta hai."
            ),
            "hook": "Structure first. Risk always.",
            "caveat": "Setup fail ho sakta hai; levels guarantee nahi hain. Yeh education hai, financial advice nahi.",
        }
    return {
        "view": (
            f"I’m watching {signal['label']} through structure, momentum, and defined risk. "
            f"EMA20 is {'above' if signal['ema20'] > signal['ema50'] else 'below'} EMA50, "
            f"while RSI(14) is {signal['rsi14']:.1f}. The scenario is invalid if structure fails."
        ),
        "hook": "Structure first. Risk always.",
        "caveat": "This rule-based screen is not a prediction; price can invalidate the scenario.",
    }


def _validated_result(raw: str, fallback: dict) -> dict:
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("LLM response must be a JSON object")
    view = result.get("view")
    if not isinstance(view, str) or not view.strip():
        raise ValueError("LLM response missing view")
    hook = result.get("hook", fallback["hook"])
    caveat = result.get("caveat", fallback["caveat"])
    if not isinstance(hook, str) or not isinstance(caveat, str):
        raise ValueError("LLM output fields must be strings")
    return {
        "view": view.strip()[:260],
        "hook": hook.strip()[:100] or fallback["hook"],
        "caveat": caveat.strip()[:130] or fallback["caveat"],
    }


def analyze(signal: dict) -> dict:
    fallback = _fallback(signal)
    settings = llm_settings()
    # Explicit opt-in is mandatory. A configured key alone never triggers a request.
    if not settings["enabled"] or not settings["api_key"]:
        return fallback

    system = _voice().replace("{CHANNEL}", os.getenv("CHANNEL", "Bullseye Theory"))
    system += (
        "\nReturn JSON with keys view, hook, caveat. Use only supplied fields; "
        "do not claim a live news catalyst or guarantee a target. "
        "Do not calculate or modify entry, stop-loss, targets, risk/reward, or indicators. "
        "For signal.language='Hinglish', write view and caveat in natural Roman-script Hinglish "
        "mixed with common English trading terms. For English, write natural English. "
        "The hook must be a short simple English line understood by both Indian and global audiences."
    )
    # Send only the minimum explanatory context. Price levels, targets, and
    # stop-loss values remain inside Bullseye QA/rendering and are not sent to LLM.
    ai_context = {
        key: signal[key]
        for key in ("region", "label", "direction", "ema20", "ema50", "rsi14", "language")
        if key in signal
    }
    try:
        raw = chat_completion(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(ai_context, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
        )
        return _validated_result(raw, fallback)
    except Exception as exc:
        # Never log prompt, response body, credentials, or provider headers.
        log.warning("LLM analysis failed; using deterministic fallback (%s).", type(exc).__name__)
        return fallback
