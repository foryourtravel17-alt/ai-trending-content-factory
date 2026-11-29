import unittest
from pathlib import Path
from unittest.mock import patch

from config.env import llm_settings


class LLMSettingsTests(unittest.TestCase):
    def test_ai_is_disabled_by_default_even_when_key_exists(self):
        with patch.dict("os.environ", {"LLM_API_KEY": "test-key"}, clear=True):
            settings = llm_settings()
        self.assertFalse(settings["enabled"])
        self.assertEqual(settings["api_key"], "test-key")

    def test_free_only_is_disabled_by_default(self):
        with patch.dict("os.environ", {}, clear=True):
            self.assertFalse(llm_settings()["free_only"])

    def test_free_only_can_be_enabled_explicitly(self):
        with patch.dict("os.environ", {"LLM_FREE_ONLY": "true"}, clear=True):
            self.assertTrue(llm_settings()["free_only"])

    def test_existing_provider_default_is_preserved(self):
        with patch.dict("os.environ", {"LLM_ENABLED": "true", "LLM_API_KEY": "test-key"}, clear=True):
            settings = llm_settings()
        self.assertEqual(settings["base_url"], "https://api.venice.ai/api/v1")
        self.assertEqual(settings["model"], "llama-3.3-70b")

    def test_muapi_requires_explicit_model_id(self):
        with patch.dict("os.environ", {
            "LLM_ENABLED": "true",
            "LLM_API_KEY": "test-key",
            "LLM_BASE": "https://api.muapi.ai/v1",
        }, clear=True):
            settings = llm_settings()
        self.assertEqual(settings["base_url"], "https://api.muapi.ai/v1")
        self.assertEqual(settings["model"], "")

    def test_muapi_model_is_selected_explicitly(self):
        with patch.dict("os.environ", {
            "LLM_ENABLED": "true",
            "LLM_API_KEY": "test-key",
            "LLM_BASE": "https://api.muapi.ai/v1",
            "LLM_MODEL": "test-model",
        }, clear=True):
            settings = llm_settings()
        self.assertEqual(settings["model"], "test-model")

    def test_market_workflow_defaults_llm_off_and_free_only(self):
        workflow = Path(".github/workflows/market_content.yml").read_text(encoding="utf-8")
        self.assertIn("LLM_ENABLED: ${{ vars.LLM_ENABLED || 'false' }}", workflow)
        self.assertIn('LLM_FREE_ONLY: "true"', workflow)
        self.assertIn('LLM_BASE: "https://openrouter.ai/api/v1"', workflow)
        self.assertIn('LLM_MODEL: "google/gemma-4-26b-a4b-it:free"', workflow)
        self.assertIn("secrets.OPENROUTER_API_KEY", workflow)
        self.assertNotIn("secrets.LLM_API_KEY", workflow)


if __name__ == "__main__":
    unittest.main()
