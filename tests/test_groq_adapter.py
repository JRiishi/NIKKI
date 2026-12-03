import os
import unittest
from unittest.mock import Mock, patch
from src.adapters.groq_adapter import GroqAdapter
from src.service.model_service import LocalModelService
from config.settings import config

class TestGroqAdapter(unittest.TestCase):

    def test_01_adapter_initialization_without_key(self):
        """When GROQ_API_KEY is missing, adapter reports unavailable without crashing."""
        with patch.dict(os.environ, {}, clear=True):
            adapter = GroqAdapter(api_key=None)
            self.assertFalse(adapter.is_available())
            self.assertFalse(adapter.is_loaded())
            health = adapter.health_check()
            self.assertFalse(health["available"])
            self.assertFalse(health["has_api_key"])

    def test_02_adapter_initialization_with_key(self):
        """When GROQ_API_KEY is provided, adapter initializes and reports available."""
        mock_client = Mock()
        with patch("groq.Groq", return_value=mock_client):
            adapter = GroqAdapter(api_key="gsk_test_mock_key_12345", model_name="llama-3.3-70b-versatile")
            self.assertTrue(adapter.is_available())
            self.assertEqual(adapter.model_name, "llama-3.3-70b-versatile")
            resources = adapter.get_resource_usage()
            self.assertEqual(resources["provider"], "groq_cloud")
            self.assertEqual(resources["vram_mb"], 0.0)

    def test_03_mock_chat_generation(self):
        """Test chat completion dispatch and standardized schema return."""
        mock_choice = Mock()
        mock_choice.message.content = "def add(a, b): return a + b"
        mock_usage = Mock()
        mock_usage.prompt_tokens = 25
        mock_usage.completion_tokens = 10

        mock_completion = Mock()
        mock_completion.choices = [mock_choice]
        mock_completion.usage = mock_usage

        mock_client = Mock()
        mock_client.chat.completions.create.return_value = mock_completion

        with patch("groq.Groq", return_value=mock_client):
            adapter = GroqAdapter(api_key="gsk_test_key")
            result = adapter.generate(
                prompt="Write add function in Python",
                system="You are an expert coder.",
                temperature=0.2
            )

            self.assertEqual(result["model"], "llama-3.3-70b-versatile")
            self.assertEqual(result["provider"], "groq")
            self.assertIn("def add", result["response"])
            self.assertEqual(result["prompt_tokens"], 25)
            self.assertEqual(result["eval_tokens"], 10)
            self.assertGreaterEqual(result["total_duration_s"], 0.0)

    def test_04_model_service_routing_and_fallback(self):
        """Test LocalModelService dynamically routes to Groq when available, falls back to Qwen."""
        service = LocalModelService()

        # Without groq key, primary coding model is qwen_primary
        with patch.object(service, "is_groq_active", return_value=False):
            self.assertEqual(service.get_primary_coding_model(), "qwen_primary")

        # With groq key active, primary coding model is groq_primary
        with patch.object(service, "is_groq_active", return_value=True):
            self.assertEqual(service.get_primary_coding_model(), "groq_primary")

if __name__ == "__main__":
    unittest.main()

