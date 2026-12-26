"""
AI Providers package for AURIC.
"""

__all__ = ["GroqProvider", "GeminiProvider", "ProviderManager", "provider_manager"]


def __getattr__(name):
    """Load an SDK wrapper only when a caller explicitly requests it."""
    if name == "GroqProvider":
        from ai_providers.groq_provider import GroqProvider
        return GroqProvider
    if name == "GeminiProvider":
        from ai_providers.gemini_provider import GeminiProvider
        return GeminiProvider
    if name in {"ProviderManager", "provider_manager"}:
        from ai_providers.provider_manager import ProviderManager, provider_manager
        return ProviderManager if name == "ProviderManager" else provider_manager
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
