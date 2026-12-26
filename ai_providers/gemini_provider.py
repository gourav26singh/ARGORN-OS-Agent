"""
Google Gemini AI Provider for AURIC
Uses Google Generative AI with verified active model: gemini-3.5-flash-lite.
Supports both official google-generativeai SDK and direct REST fallback via requests.
"""

import os
import logging
from typing import Optional

logger = logging.getLogger("AURIC.GeminiProvider")

try:
    import google.generativeai as genai
    from google.api_core.exceptions import GoogleAPIError, ResourceExhausted
    GEMINI_SDK_INSTALLED = True
except ImportError:
    GEMINI_SDK_INSTALLED = False
    genai = None
    GoogleAPIError = Exception
    ResourceExhausted = Exception

try:
    import requests
    REQUESTS_INSTALLED = True
except ImportError:
    REQUESTS_INSTALLED = False


class GeminiProvider:
    """Provider implementing inference via Google Gemini API."""

    MODEL_NAME = "gemini-3.5-flash-lite"
    API_URL_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
    REQUEST_TIMEOUT_SECONDS = 12

    def __init__(self, api_key: Optional[str] = None):
        if not api_key:
            try:
                from config import config
                api_key = config.GEMINI_API_KEY
            except Exception:
                pass
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self._configured = False
        if self.api_key and GEMINI_SDK_INSTALLED:
            try:
                genai.configure(api_key=self.api_key)
                self._configured = True
            except Exception as e:
                logger.error(f"Failed to configure Gemini SDK: {e}")
                self._configured = False

    def is_available(self) -> bool:
        """Return True if an API key is configured and either SDK or requests is available."""
        if not (GEMINI_SDK_INSTALLED or REQUESTS_INSTALLED):
            return False
        if not self.api_key or self.api_key.strip() in ("", "your_gemini_api_key_here"):
            return False
        return True

    def generate(self, prompt: str, system_prompt: str = "") -> str:
        """
        Generate completion using gemini-3.5-flash-lite with optional system prompt.
        Handles errors gracefully, returns error message as a string without raising.
        """
        if not self.is_available():
            return "[Gemini unavailable: No valid GEMINI_API_KEY configured. Please set your key in Settings or .env file.]"

        # Try official SDK first if available
        if GEMINI_SDK_INSTALLED:
            try:
                if not self._configured:
                    genai.configure(api_key=self.api_key)
                    self._configured = True

                model = genai.GenerativeModel(
                    model_name=self.MODEL_NAME,
                    system_instruction=system_prompt if system_prompt else None,
                )

                response = model.generate_content(
                    prompt,
                    generation_config=genai.types.GenerationConfig(
                        temperature=0.7,
                        max_output_tokens=1024,
                    ),
                    request_options={"timeout": self.REQUEST_TIMEOUT_SECONDS},
                )

                if response and hasattr(response, "text") and response.text:
                    return response.text.strip()
                return "[Gemini returned an empty response.]"

            except ResourceExhausted as e:
                logger.warning("Gemini quota / rate limit reached (%s).", type(e).__name__)
                return "[Gemini quota exceeded or rate limited (429).]"
            except GoogleAPIError as e:
                logger.warning("Gemini API request failed (%s).", type(e).__name__)
                return "[Gemini API error: request failed.]"
            except Exception as e:
                logger.exception("Unexpected Gemini SDK error (%s).", type(e).__name__)
                return "[Gemini API error: request failed.]"

        # Direct REST API fallback via requests
        if REQUESTS_INSTALLED:
            try:
                url = f"{self.API_URL_BASE}/{self.MODEL_NAME}:generateContent?key={self.api_key}"
                contents = []
                if system_prompt:
                    contents.append({
                        "role": "user",
                        "parts": [{"text": f"System Instruction: {system_prompt}\n\nUser: {prompt}"}]
                    })
                else:
                    contents.append({
                        "parts": [{"text": prompt}]
                    })

                resp = requests.post(
                    url,
                    headers={"Content-Type": "application/json"},
                    json={
                        "contents": contents,
                        "generationConfig": {
                            "temperature": 0.7,
                            "maxOutputTokens": 1024,
                        }
                    },
                    timeout=(4, self.REQUEST_TIMEOUT_SECONDS),
                )

                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            return parts[0].get("text", "").strip()
                    return "[Gemini returned an empty response.]"
                elif resp.status_code == 429:
                    return "[Gemini quota exceeded or rate limited (429).]"
                else:
                    return f"[Gemini API error {resp.status_code}: request failed.]"

            except Exception as e:
                logger.error("Gemini REST request failed (%s).", type(e).__name__)
                return "[Gemini connection error: request failed; check network and provider configuration.]"

        return "[Error: Neither google-generativeai SDK nor requests package is available.]"
