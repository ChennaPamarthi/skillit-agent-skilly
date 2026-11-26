from types import SimpleNamespace
import time
from unittest.mock import Mock, patch

from django.test import SimpleTestCase, override_settings

from chatbot.services import llm_manager


class LLMFallbackTests(SimpleTestCase):
    def setUp(self):
        with llm_manager._cooldown_lock:
            llm_manager._cooldowns.clear()

    def tearDown(self):
        with llm_manager._cooldown_lock:
            llm_manager._cooldowns.clear()

    @staticmethod
    def config(slot, provider, model):
        return {"slot": str(slot), "provider": provider, "model": model,
                "api_key": f"test-key-{slot}", "base_url": f"https://{provider}.example/v1"}

    @staticmethod
    def successful_client(answer):
        client = Mock()
        client.with_options.return_value.chat.completions.create.return_value = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=answer))]
        )
        return client

    def test_rate_limit_falls_through_in_configured_order(self):
        groq = self.config(1, "groq", "groq-model")
        google = self.config(2, "google", "gemini-model")
        first, second = Mock(), self.successful_client(" Gemini answer ")
        class RateLimitError(Exception):
            status_code = 429
            response = SimpleNamespace(status_code=429, headers={"retry-after": "45"})
        first.with_options.return_value.chat.completions.create.side_effect = RateLimitError("rate limited")

        with patch.object(llm_manager, "_provider_chain", return_value=[groq, google]), \
             patch.object(llm_manager, "_client", side_effect=[first, second]) as client_factory:
            self.assertEqual(llm_manager.generate_response([{"role": "user", "content": "hi"}]), "Gemini answer")

        self.assertEqual(client_factory.call_args_list[0].args, (groq["api_key"], groq["base_url"]))
        self.assertEqual(client_factory.call_args_list[1].args, (google["api_key"], google["base_url"]))
        first.with_options.return_value.chat.completions.create.assert_called_once()
        second.with_options.return_value.chat.completions.create.assert_called_once()
        self.assertGreater(llm_manager._cooldown_remaining(groq, time.monotonic())[0], 0)

    def test_cooled_down_groq_is_skipped_until_reset_then_gets_priority_again(self):
        groq = self.config(1, "groq", "groq-model")
        google = self.config(2, "google", "gemini-model")
        llm_manager._set_cooldown(groq, 60, "rate limited")
        google_client = self.successful_client("fallback")
        with patch.object(llm_manager, "_provider_chain", return_value=[groq, google]), \
             patch.object(llm_manager, "_client", return_value=google_client) as client_factory:
            self.assertEqual(llm_manager.generate_response([{"role": "user", "content": "hi"}]), "fallback")
        self.assertEqual(client_factory.call_args.args, (google["api_key"], google["base_url"]))

        with llm_manager._cooldown_lock:
            llm_manager._cooldowns.clear()
        groq_client = self.successful_client("primary again")
        with patch.object(llm_manager, "_provider_chain", return_value=[groq, google]), \
             patch.object(llm_manager, "_client", return_value=groq_client) as client_factory:
            self.assertEqual(llm_manager.generate_response([{"role": "user", "content": "hi"}]), "primary again")
        self.assertEqual(client_factory.call_args.args, (groq["api_key"], groq["base_url"]))

    def test_request_timeout_is_bounded_by_total_budget(self):
        groq = self.config(1, "groq", "groq-model")
        client = self.successful_client("fast answer")
        with override_settings(LLM_REQUEST_TIMEOUT_SECONDS=10, LLM_TOTAL_TIMEOUT_SECONDS=3), \
             patch.object(llm_manager, "_provider_chain", return_value=[groq]), \
             patch.object(llm_manager, "_client", return_value=client):
            self.assertEqual(llm_manager.generate_response([{"role": "user", "content": "hi"}]), "fast answer")
        self.assertLessEqual(client.with_options.call_args.kwargs["timeout"], 3)

    def test_missing_provider_chain_has_actionable_message(self):
        with patch.object(llm_manager, "_provider_chain", return_value=[]):
            with self.assertRaisesRegex(RuntimeError, "LLM_PROVIDER_n.*LLM_MODEL_n.*LLM_API_KEY_n"):
                llm_manager.generate_response([{"role": "user", "content": "hi"}])

    def test_provider_errors_explain_credential_credit_and_model_problems(self):
        class ProviderError(Exception):
            def __init__(self, status):
                self.status_code = status

        self.assertIn("API key", llm_manager._cooldown_for_failure(ProviderError(401))[1])
        self.assertIn("credits", llm_manager._cooldown_for_failure(ProviderError(402))[1])
        self.assertIn("model or endpoint", llm_manager._cooldown_for_failure(ProviderError(404))[1])
