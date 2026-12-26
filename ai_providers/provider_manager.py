"""
AI Provider Manager for AURIC
Coordinates Primary and Fallback LLM providers with automatic failover.
"""

import os
import logging
from typing import Optional, Dict, Any

logger = logging.getLogger("AURIC.ProviderManager")


class ProviderManager:
    """Manages primary and fallback AI providers with seamless fallback."""

    _instance: Optional["ProviderManager"] = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, primary: Optional[str] = None, fallback: Optional[str] = None):
        try:
            from config import config
            self.primary_name = (primary or config.PRIMARY_PROVIDER).lower().strip()
            self.fallback_name = (fallback or config.FALLBACK_PROVIDER).lower().strip()
            groq_key = config.GROQ_API_KEY
            gemini_key = config.GEMINI_API_KEY
        except Exception:
            self.primary_name = (primary or os.getenv("AURIC_PRIMARY_PROVIDER", "groq")).lower().strip()
            self.fallback_name = (fallback or os.getenv("AURIC_FALLBACK_PROVIDER", "gemini")).lower().strip()
            groq_key = os.getenv("GROQ_API_KEY", "")
            gemini_key = os.getenv("GEMINI_API_KEY", "")

        self._keys = {"groq": groq_key, "gemini": gemini_key}
        self._providers = {}
        self._initialized = True

    def _load_configured_providers(self):
        """Forget provider instances after credentials have changed."""
        self._providers = {}

    def reload_keys(self):
        """Reload providers after environment or settings updates."""
        try:
            from config import config
            self.primary_name = config.PRIMARY_PROVIDER.lower().strip()
            self.fallback_name = config.FALLBACK_PROVIDER.lower().strip()
            groq_key = config.GROQ_API_KEY
            gemini_key = config.GEMINI_API_KEY
        except Exception:
            self.primary_name = os.getenv("AURIC_PRIMARY_PROVIDER", "groq").lower().strip()
            self.fallback_name = os.getenv("AURIC_FALLBACK_PROVIDER", "gemini").lower().strip()
            groq_key = os.getenv("GROQ_API_KEY", "")
            gemini_key = os.getenv("GEMINI_API_KEY", "")

        self._keys = {"groq": groq_key, "gemini": gemini_key}
        self._load_configured_providers()

    def get_provider(self, name: str):
        """Retrieve provider by name ('groq' or 'gemini')."""
        return self._providers.get(name.lower().strip())

    def get_status(self) -> Dict[str, Any]:
        """
        Return status dictionary indicating provider readiness and availability.
        """
        groq = self._providers.get("groq")
        gemini = self._providers.get("gemini")

        return {
            "primary": self.primary_name,
            "fallback": self.fallback_name,
            "groq": {
                "name": "Groq",
                "model": "qwen/qwen3.8-27b",
                "configured": self._key_configured("groq"),
                "available": None,
                "client_loaded": "groq" in self._providers,
            },
            "gemini": {
                "name": "Google Gemini",
                "model": "gemini-3.5-flash-lite",
                "configured": self._key_configured("gemini"),
                "available": None,
                "client_loaded": "gemini" in self._providers,
            },
        }

    def get_response(self, prompt: str, system_prompt: str = "") -> str:
        """
        Get response from primary provider; falls back automatically if primary is unavailable or fails.
        """
        primary = self._provider(self.primary_name)
        fallback = self._provider(self.fallback_name)
        errors = []

        # 1. Try Primary Provider if available
        if primary and primary.is_available():
            logger.info(f"Generating response using primary provider: {self.primary_name}")
            resp = primary.generate(prompt, system_prompt=system_prompt)
            # Check if resp indicates an internal error or rate limit
            if not self._is_provider_error(resp):
                return resp
            errors.append(f"{self.primary_name}: {resp}")
            logger.warning("Primary provider %s failed; attempting fallback.", self.primary_name)

        # 2. Try Fallback Provider
        if fallback and fallback.is_available() and self.fallback_name != self.primary_name:
            logger.info(f"Generating response using fallback provider: {self.fallback_name}")
            resp = fallback.generate(prompt, system_prompt=system_prompt)
            if not self._is_provider_error(resp):
                return resp
            errors.append(f"{self.fallback_name}: {resp}")
            logger.warning("Fallback provider %s failed.", self.fallback_name)

        # 3. If neither worked cleanly, check if any other provider is available
        for name in ("groq", "gemini"):
            provider = self._provider(name)
            if provider is None:
                continue
            if name not in (self.primary_name, self.fallback_name) and provider.is_available():
                logger.info(f"Trying alternative provider: {name}")
                resp = provider.generate(prompt, system_prompt=system_prompt)
                if not self._is_provider_error(resp):
                    return resp
                errors.append(f"{name}: {resp}")

        # 4. If all fail, return helpful diagnostic message
        status = self.get_status()
        if not status["groq"]["configured"] and not status["gemini"]["configured"]:
            return "AI provider error: neither Groq nor Gemini is configured. Add a key in Settings to enable cloud chat."
        return "AI provider error: " + ("; ".join(errors) or "all configured providers are unavailable.")

    @staticmethod
    def _is_provider_error(response: str) -> bool:
        value = (response or "").strip().lower()
        return value.startswith(("[error", "[groq", "[gemini", "[google", "ai provider error:")) or "unavailable:" in value or "quota exceeded" in value or "rate limit exceeded" in value or "connection error:" in value

    def _provider(self, name: str):
        provider = self._providers.get(name)
        key = self._keys.get(name, "")
        if provider is None and self._key_configured(name):
            if name == "groq":
                from ai_providers.groq_provider import GroqProvider
                provider = GroqProvider(api_key=key)
            elif name == "gemini":
                from ai_providers.gemini_provider import GeminiProvider
                provider = GeminiProvider(api_key=key)
            if provider is not None:
                self._providers[name] = provider
        return provider

    def _key_configured(self, name: str) -> bool:
        key = self._keys.get(name, "")
        return bool(key and key.strip() and not key.startswith("your_"))


# Singleton module instance
provider_manager = ProviderManager()
