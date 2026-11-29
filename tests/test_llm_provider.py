import unittest
from unittest.mock import Mock, patch

from agents.llm_provider import LLMProviderError, chat_completion


class LLMProviderTests(unittest.TestCase):
    def settings(self, **overrides):
        values = {
            "LLM_ENABLED": "true",
            "LLM_API_KEY": "test-only-key",
            "LLM_BASE": "https://api.muapi.ai/v1",
            "LLM_MODEL": "test-model",
            "LLM_TIMEOUT": "12",
            "LLM_MAX_OUTPUT_TOKENS": "300",
        }
        values.update(overrides)
        return patch.dict("os.environ", values, clear=True)

    @patch("agents.llm_provider.requests.post")
    def test_sends_openai_compatible_mocked_request(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": '{"view":"Test view"}'}}]
        }
        post.return_value = response
        with self.settings():
            content = chat_completion(
                [{"role": "user", "content": "synthetic prompt"}],
                response_format={"type": "json_object"},
            )
        self.assertEqual(content, '{"view":"Test view"}')
        args, kwargs = post.call_args
        self.assertEqual(args[0], "https://api.muapi.ai/v1/chat/completions")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer test-only-key")
        self.assertEqual(kwargs["json"]["model"], "test-model")
        self.assertEqual(kwargs["json"]["max_tokens"], 300)
        self.assertEqual(kwargs["timeout"], 12)
        self.assertEqual(kwargs["json"]["response_format"], {"type": "json_object"})

    @patch("agents.llm_provider.requests.post")
    def test_disabled_means_no_network_request(self, post):
        with self.settings(LLM_ENABLED="false"):
            with self.assertRaises(LLMProviderError):
                chat_completion([{"role": "user", "content": "test"}])
        post.assert_not_called()

    @patch("agents.llm_provider.requests.post")
    def test_missing_key_means_no_network_request(self, post):
        with self.settings(LLM_API_KEY=""):
            with self.assertRaises(LLMProviderError):
                chat_completion([{"role": "user", "content": "test"}])
        post.assert_not_called()

    @patch("agents.llm_provider.requests.post")
    def test_http_base_url_is_rejected_before_sending_credentials(self, post):
        with self.settings(LLM_BASE="http://api.muapi.ai/v1"):
            with self.assertRaisesRegex(LLMProviderError, "HTTPS"):
                chat_completion([{"role": "user", "content": "test"}])
        post.assert_not_called()

    @patch("agents.llm_provider.requests.post")
    def test_free_only_accepts_allowlisted_openrouter_model(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": '{"view":"Free response"}'}}]}
        post.return_value = response
        with self.settings(
            LLM_FREE_ONLY="true",
            LLM_BASE="https://openrouter.ai/api/v1",
            LLM_MODEL="google/gemma-4-26b-a4b-it:free",
        ):
            result = chat_completion([{"role": "user", "content": "test"}])
        self.assertEqual(result, '{"view":"Free response"}')
        self.assertEqual(post.call_args.args[0], "https://openrouter.ai/api/v1/chat/completions")

    @patch("agents.llm_provider.requests.post")
    def test_free_only_rejects_paid_model_before_request(self, post):
        with self.settings(
            LLM_FREE_ONLY="true",
            LLM_BASE="https://openrouter.ai/api/v1",
            LLM_MODEL="google/gemma-4-26b-a4b-it",
        ):
            with self.assertRaisesRegex(LLMProviderError, "zero-price"):
                chat_completion([{"role": "user", "content": "test"}])
        post.assert_not_called()

    @patch("agents.llm_provider.requests.post")
    def test_free_only_rejects_other_provider_before_request(self, post):
        with self.settings(
            LLM_FREE_ONLY="true",
            LLM_BASE="https://api.muapi.ai/v1",
            LLM_MODEL="google/gemma-4-26b-a4b-it:free",
        ):
            with self.assertRaisesRegex(LLMProviderError, "OpenRouter"):
                chat_completion([{"role": "user", "content": "test"}])
        post.assert_not_called()

    @patch("agents.llm_provider.requests.post")
    def test_http_failure_is_sanitized(self, post):
        import requests
        post.side_effect = requests.Timeout("private provider detail")
        with self.settings():
            with self.assertRaisesRegex(LLMProviderError, "request failed"):
                chat_completion([{"role": "user", "content": "test"}])

    @patch("agents.llm_provider.requests.post")
    def test_empty_content_is_rejected(self, post):
        response = Mock()
        response.json.return_value = {"choices": [{"message": {"content": " "}}]}
        post.return_value = response
        with self.settings():
            with self.assertRaisesRegex(LLMProviderError, "empty"):
                chat_completion([{"role": "user", "content": "test"}])


if __name__ == "__main__":
    unittest.main()
