import os
import time
from typing import Dict, Any, Optional, List
from src.adapters.base import BaseModelAdapter

class GroqAdapter(BaseModelAdapter):
    """
    Adapter for cloud-accelerated LLMs via Groq (e.g. Llama-3.3-70B-Versatile).
    Delivers 300+ tokens/second inference for coding, architecture, and verification.
    Provides graceful offline fallback when API key is missing or offline mode is forced.
    """

    def __init__(
        self,
        model_name: str = "llama-3.3-70b-versatile",
        api_key: Optional[str] = None,
        default_temperature: float = 0.2,
        max_tokens: int = 8192
    ):
        self.model_name = model_name
        self.api_key = api_key or os.environ.get("GROQ_API_KEY")
        self.default_temperature = default_temperature
        self.max_tokens = max_tokens
        self._client = None
        self._init_client()

    def _init_client(self) -> None:
        if self.api_key:
            try:
                from groq import Groq
                self._client = Groq(api_key=self.api_key)
            except Exception as e:
                self._client = None

    def is_available(self) -> bool:
        """Check if Groq client is configured with a valid API key."""
        return self._client is not None and bool(self.api_key)

    def load(self) -> None:
        """Cloud model: verify client connectivity or re-initialize if needed."""
        if not self._client:
            self._init_client()

    def unload(self) -> None:
        """Cloud model: no local VRAM allocated."""
        pass

    def is_loaded(self) -> bool:
        return self.is_available()

    def get_resource_usage(self) -> Dict[str, Any]:
        return {
            "loaded": self.is_loaded(),
            "model": self.model_name,
            "provider": "groq_cloud",
            "vram_mb": 0.0,
            "cloud_hosted": True
        }

    def health_check(self) -> Dict[str, Any]:
        return {
            "model": self.model_name,
            "provider": "groq",
            "available": self.is_available(),
            "has_api_key": bool(self.api_key)
        }

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        context_length: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute completion via Groq chat completions API.
        Returns a standardized dictionary matching OllamaAdapter output schema.
        """
        if not self.is_available():
            raise RuntimeError("GroqAdapter is not available: GROQ_API_KEY is not set or client initialization failed.")

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        return self.chat(
            messages=messages,
            temperature=temperature,
            context_length=context_length
        )

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        context_length: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Execute multi-turn chat completion via Groq.
        """
        if not self.is_available():
            raise RuntimeError("GroqAdapter is not available: GROQ_API_KEY is not set or client initialization failed.")

        temp = temperature if temperature is not None else self.default_temperature
        max_tok = context_length or self.max_tokens

        t0 = time.perf_counter()
        try:
            chat_completion = self._client.chat.completions.create(
                messages=messages,
                model=self.model_name,
                temperature=temp,
                max_tokens=max_tok
            )
            elapsed_s = time.perf_counter() - t0

            choice = chat_completion.choices[0]
            response_text = choice.message.content or ""
            usage = chat_completion.usage

            prompt_tokens = usage.prompt_tokens if usage else 0
            completion_tokens = usage.completion_tokens if usage else 0
            tok_per_sec = (completion_tokens / elapsed_s) if elapsed_s > 0 else 0.0

            return {
                "model": self.model_name,
                "provider": "groq",
                "response": response_text,
                "message": {"role": "assistant", "content": response_text},
                "prompt_tokens": prompt_tokens,
                "eval_tokens": completion_tokens,
                "tokens_per_second": round(tok_per_sec, 1),
                "total_duration_s": round(elapsed_s, 3)
            }
        except Exception as e:
            elapsed_s = time.perf_counter() - t0
            raise ConnectionError(f"Groq API call failed: {e}")

