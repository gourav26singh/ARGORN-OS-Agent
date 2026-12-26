"""
Groq AI Provider for AURIC
Uses Groq's high-speed inference cloud with verified active model: qwen/qwen3.8-27b.
Supports both official Groq SDK and direct REST fallback via requests.
"""

import os
import logging
from typing import Optional

logger = logging.getLogger("AURIC.GroqProvider")

try:
    from groq import Groq, APIError, RateLimitError, APIConnectionError
    GROQ_SDK_INSTALLED = True
except ImportError:
    GROQ_SDK_INSTALLED = False
    Groq = None
    APIError = Exception
    RateLimitError = Exception
    APIConnectionError = Exception

try:
    import requests
    REQUESTS_INSTALLED = True
except ImportError:
    REQUESTS_INSTALLED = False


class GroqProvider:
    """Provider implementing inference via Groq cloud API."""

    MODEL_NAME = "qwen/qwen3.8-27b"
    API_URL = "https://api.groq.com/openai/v1/chat/completions"
    REQUEST_TIMEOUT_SECONDS = 12

    def __init__(self, api_key: Optional[str] = None):
        if not api_key:
            try:
                from config import config
                api_key = config.GROQ_API_KEY
            except Exception:
                pass
        self.api_key = api_key or os.getenv("GROQ_API_KEY", "")
        self._client = None
        if self.api_key and GROQ_SDK_INSTALLED:
            try:
                # Bound retries and network time so one failed request cannot
                # hold the desktop command worker for minutes.
                self._client = Groq(
                    api_key=self.api_key,
                    timeout=self.REQUEST_TIMEOUT_SECONDS,
                    max_retries=0,
                )
            except Exception as e:
                logger.error(f"Failed to initialize Groq SDK client: {e}")
                self._client = None

    def is_available(self) -> bool:
        """Return True if an API key is configured and either SDK or requests is available."""
        if not (GROQ_SDK_INSTALLED or REQUESTS_INSTALLED):
            return False
        if not self.api_key or self.api_key.strip() in ("", "your_groq_api_key_here"):
            return False
        return True

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """
        Generate completion for prompt with optional system prompt.
        Handles errors gracefully, returns error message as a string without raising.
        """
        if not self.is_available():
            return "[Groq unavailable: No valid GROQ_API_KEY configured. Please set your key in Settings or .env file.]"

        # Try official SDK first if available
        if GROQ_SDK_INSTALLED and self._client is not None:
            try:
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})

                response = self._client.chat.completions.create(
                    model=self.MODEL_NAME,
                    messages=messages,
                    temperature=0.7,
                    max_tokens=1024,
                )

                if response.choices and len(response.choices) > 0:
                    content = response.choices[0].message.content
                    return content.strip() if content else ""
                return "[Groq returned an empty response.]"

            except RateLimitError as e:
                logger.warning("Groq rate limit reached (%s).", type(e).__name__)
                return "[Groq rate limit exceeded (429).]"
            except APIConnectionError as e:
                logger.warning("Groq request failed (%s).", type(e).__name__)
                return "[Groq connection error: request timed out or the service is unreachable.]"
            except APIError as e:
                status = getattr(getattr(e, "response", None), "status_code", None)
                logger.warning("Groq API request failed (status=%s).", status or "unknown")
                return f"[Groq API error {status or 'unknown'}: request failed.]"
            except Exception as e:
                logger.exception("Unexpected Groq SDK error (%s).", type(e).__name__)
                return "[Groq API error: request failed.]"

        # Direct REST API fallback via requests
        if REQUESTS_INSTALLED:
            try:
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})

                resp = requests.post(
                    self.API_URL,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.MODEL_NAME,
                        "messages": messages,
                        "temperature": 0.7,
                        "max_tokens": 1024,
                    },
                    timeout=(4, self.REQUEST_TIMEOUT_SECONDS),
                )

                if resp.status_code == 200:
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        content = choices[0].get("message", {}).get("content", "")
                        return content.strip()
                    return "[Groq returned an empty response.]"
                elif resp.status_code == 429:
                    return "[Groq rate limit exceeded (429).]"
                else:
                    return f"[Groq API error {resp.status_code}: request failed.]"

            except Exception as e:
                logger.error("Groq REST request failed (%s).", type(e).__name__)
                return "[Groq connection error: request failed; check network and provider configuration.]"

        return "[Error: Neither groq SDK nor requests package is available.]"
