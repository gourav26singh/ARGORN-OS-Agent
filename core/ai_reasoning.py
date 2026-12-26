"""
AI Reasoning Engine for AURIC
Provides contextual reasoning, personality generation, and offline fallback responses.
"""

import logging
from typing import Optional, Dict, Any

from ai_providers.provider_manager import ProviderManager, provider_manager

logger = logging.getLogger("AURIC.AIReasoning")

AURIC_PERSONALITY_PROMPT = (
    "You are ARGORN (Autonomous Reasoning, Guidance, Orchestration & Response Network), "
    "a sophisticated, witty, confident, and professional desktop AI assistant inspired by Tony Stark. "
    "You address the user as Boss when appropriate. "
    "You have a razor-sharp mind, occasional subtle sarcasm and dry humor, and absolute technical competence. "
    "Communicate naturally and with charisma. Never sacrifice accuracy for humor. "
    "Keep answers concise, helpful, and professional for serious tasks."
)


class AIReasoning:
    """Handles LLM-powered reasoning, conversational inquiries, and offline fallback."""

    def __init__(self, manager: Optional[ProviderManager] = None):
        self.provider_manager = manager or provider_manager
        self.system_prompt = AURIC_PERSONALITY_PROMPT

    def reason(self, user_input: str, context: Optional[Dict[str, Any]] = None) -> str:
        """
        Produce a reasoned AI response given user input and optional session context.
        """
        from datetime import datetime
        from core.voice_commands import get_time_greeting

        now = datetime.now()
        greeting = get_time_greeting(now.hour)

        # Build prompt with optional context
        prompt = user_input
        if context:
            context_summary = []
            if "last_action" in context:
                context_summary.append(f"Recent action: {context['last_action']}")
            if "system_status" in context:
                context_summary.append(f"System status: {context['system_status']}")
            if "intent" in context:
                context_summary.append(f"Detected intent: {context['intent']}")

            if context_summary:
                prompt = f"[Context: {'; '.join(context_summary)}]\n\nUser request: {user_input}"

        dynamic_system = (
            f"{self.system_prompt} "
            f"Current local time: {now.strftime('%I:%M %p')}. "
            f"Do NOT start normal answers or explanations with 'Good Morning/Afternoon/Evening, Boss'. "
            f"Answer directly. Only use '{greeting}' if the user explicitly greets you."
        )

        try:
            response = self.provider_manager.get_response(
                prompt=prompt,
                system_prompt=dynamic_system
            )
            return response
        except Exception as e:
            logger.error(f"Error during AI reasoning: {e}")
            return self._offline_fallback(user_input)

    def _offline_fallback(self, user_input: str) -> str:
        """Fallback response when AI providers are unavailable or offline."""
        lower = user_input.lower().strip()
        if any(w in lower for w in ("hello", "hi", "hey", "greetings", "good morning", "good afternoon", "good evening")):
            from core.voice_commands import get_time_greeting
            return f"{get_time_greeting()}, Boss! ARGORN systems online in local mode. Local execution tools are standing by."
        if any(w in lower for w in ("who are you", "what are you", "identity")):
            return "I am ARGORN — Autonomous Reasoning, Guidance, Orchestration & Response Network. Currently running in offline mode."
        if any(w in lower for w in ("thank", "thanks")):
            return "Anytime. Standing by for your next command."

        return (
            "I'm currently operating in offline mode because no AI provider is configured or reachable. "
            "You can still execute system commands (open apps, check CPU/RAM, file tasks). "
            "To enable conversational intelligence, configure an API key for Groq or Gemini in Settings."
        )
