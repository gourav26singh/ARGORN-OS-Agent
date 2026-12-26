"""
AURIC Core
Primary entry point and command coordinator for the AURIC assistant.
"""

import logging
from typing import Dict, Any, Optional

from config import config
from core.orchestrator import Orchestrator
from ai_providers.provider_manager import provider_manager

logger = logging.getLogger("AURIC.Core")

AURIC_SYSTEM_PROMPT = (
    "You are ARGORN (Autonomous Reasoning, Guidance, Orchestration & Response Network), "
    "an advanced personal OS AI assistant inspired by Tony Stark. "
    "You possess razor-sharp intellect, charming confidence, subtle wit, and occasional sarcasm, "
    "while remaining exceptionally competent and helpful. "
    "Deliver crisp, decisive, and accurate responses. Never sacrifice accuracy for humor."
)


class AURICCore:
    """Main command coordinator and lifecycle manager for AURIC."""

    def __init__(self, orchestrator: Optional[Orchestrator] = None):
        self.orchestrator = orchestrator or Orchestrator()
        self.provider_manager = provider_manager
        self.system_prompt = AURIC_SYSTEM_PROMPT
        logger.info("AURIC Core initialized.")

    def process_command(self, user_input: str) -> Dict[str, Any]:
        """
        Process a user input command through the full AURIC pipeline.

        Returns:
            dict containing:
                - response (str): AI or system response to present to user
                - intent (str): Detected intent name
                - confidence (float): Classification confidence score
                - action_taken (str): Action executed or 'ai_reasoning'
        """
        if not user_input or not user_input.strip():
            return {
                "response": "Standing by. Give me a command whenever you're ready.",
                "intent": "UNKNOWN",
                "confidence": 0.0,
                "action_taken": "none",
            }

        try:
            result = self.orchestrator.run(user_input)
            return {
                "response": result.get("response", ""),
                "intent": result.get("intent", "UNKNOWN"),
                "confidence": result.get("confidence", 0.0),
                "action_taken": result.get("action_taken", "none"),
                "status": result.get("status", "success"),
            }
        except Exception as exc:
            logger.error(f"Error processing command in AURICCore: {exc}")
            return {
                "response": f"Encountered an internal error processing your request: {exc}",
                "intent": "ERROR",
                "confidence": 0.0,
                "action_taken": "error",
                "status": "error",
            }

    def get_status(self) -> Dict[str, Any]:
        """Returns overall core operational status."""
        provider_status = self.provider_manager.get_status()
        return {
            "app_name": config.APP_NAME,
            "version": config.APP_VERSION,
            "providers": provider_status,
            "model_path": str(config.MODEL_PATH),
            "model_exists": config.MODEL_PATH.exists(),
        }
