import json
import unittest
from unittest.mock import patch

from agents.analyst import analyze


def sample_signal():
    return {
        "region": "INDIA",
        "label": "Nifty 50",
        "direction": "LONG",
        "ema20": 22000.0,
        "ema50": 21900.0,
        "rsi14": 58.0,
        "language": "Hinglish",
        "entry": 22100.0,
        "stop_loss": 21900.0,
        "tp1": 22300.0,
        "tp2": 22500.0,
    }


class AnalystTests(unittest.TestCase):
    def test_ai_disabled_uses_deterministic_fallback_without_provider_call(self):
        with patch.dict("os.environ", {"LLM_ENABLED": "false", "LLM_API_KEY": "test"}, clear=True):
            with patch("agents.analyst.chat_completion") as provider:
                result = analyze(sample_signal())
        provider.assert_not_called()
        self.assertIn("Nifty 50", result["view"])
        self.assertIn("education", result["caveat"].lower())

    def test_ai_enabled_returns_validated_json_fields(self):
        answer = {"view": "Market structure remains constructive.", "hook": "Structure first.", "caveat": "Scenario can fail."}
        with patch.dict("os.environ", {"LLM_ENABLED": "true", "LLM_API_KEY": "test", "LLM_MODEL": "test-model"}, clear=True):
            with patch("agents.analyst.chat_completion", return_value=json.dumps(answer)):
                result = analyze(sample_signal())
        self.assertEqual(result, answer)

    def test_ai_context_excludes_trade_levels(self):
        answer = {"view": "Market structure remains constructive.", "hook": "Structure first.", "caveat": "Scenario can fail."}
        with patch.dict("os.environ", {"LLM_ENABLED": "true", "LLM_API_KEY": "test", "LLM_MODEL": "test-model"}, clear=True):
            with patch("agents.analyst.chat_completion", return_value=json.dumps(answer)) as provider:
                analyze(sample_signal())
        messages = provider.call_args.args[0]
        user_payload = json.loads(messages[1]["content"])
        self.assertEqual(set(user_payload), {"region", "label", "direction", "ema20", "ema50", "rsi14", "language"})
        for field in ("entry", "stop_loss", "tp1", "tp2"):
            self.assertNotIn(field, user_payload)

    def test_invalid_ai_json_falls_back(self):
        with patch.dict("os.environ", {"LLM_ENABLED": "true", "LLM_API_KEY": "test", "LLM_MODEL": "test-model"}, clear=True):
            with patch("agents.analyst.chat_completion", return_value="not-json"):
                result = analyze(sample_signal())
        self.assertIn("Nifty 50", result["view"])
        self.assertIn("education", result["caveat"].lower())

    def test_provider_error_falls_back(self):
        with patch.dict("os.environ", {"LLM_ENABLED": "true", "LLM_API_KEY": "test", "LLM_MODEL": "test-model"}, clear=True):
            with patch("agents.analyst.chat_completion", side_effect=RuntimeError("provider down")):
                result = analyze(sample_signal())
        self.assertIn("Nifty 50", result["view"])


if __name__ == "__main__":
    unittest.main()
