"""
Intent Router for AURIC
Dispatches classified intents to task execution or AI reasoning.
"""

import logging
from typing import Dict, Any, Callable, Optional

from config import config
from core.task_planner import TaskPlanner

logger = logging.getLogger("AURIC.IntentRouter")


class IntentRouter:
    """Routes user commands based on intent label and classification confidence."""

    def __init__(self, confidence_threshold: Optional[float] = None):
        self.threshold = (
            confidence_threshold
            if confidence_threshold is not None
            else getattr(config, "CONFIDENCE_THRESHOLD", 0.65)
        )
        self.planner = TaskPlanner()
        self._handlers: Dict[str, Callable] = {}
        self._register_default_handlers()

    def register_handler(self, intent: str, handler: Callable):
        """Register a custom handler function for a specific intent."""
        self._handlers[intent.upper()] = handler

    def _register_default_handlers(self):
        """Register the 18 standard intent categories."""
        intents = [
            "OPEN_APP",
            "CLOSE_APP",
            "SEARCH_FILE",
            "OPEN_FOLDER",
            "CREATE_FOLDER",
            "DELETE_FILE",
            "COPY_FILE",
            "MOVE_FILE",
            "SYSTEM_STATUS",
            "CHECK_RAM",
            "CHECK_CPU",
            "CHECK_DISK",
            "WEB_SEARCH",
            "OPEN_WEBSITE",
            "PLAY_YOUTUBE",
            "SEND_MESSAGE",
            "SET_REMINDER",
            "GET_TIME",
            "CHAT",
            "EXIT_APP",
            "UNKNOWN",
        ]
        for intent in intents:
            # Default dispatch handler generates a planned task
            self._handlers[intent] = self._default_plan_handler

    def _default_plan_handler(self, intent: str, user_input: str) -> Dict[str, Any]:
        return self.planner.plan_task(intent, user_input)

    def route(self, intent: str, user_input: str, confidence: float) -> Dict[str, Any]:
        """
        Route classified input:
        If confidence < threshold or intent in ('UNKNOWN', 'CHAT'): routes to AI reasoning.
        Otherwise, routes to task execution.
        """
        intent_upper = (intent or "UNKNOWN").upper().strip()

        # Check confidence and unknown/chat status
        if confidence < self.threshold or intent_upper in ("UNKNOWN", "CHAT"):
            logger.info(
                f"Routing to AI reasoning: intent={intent_upper}, "
                f"confidence={confidence:.2f} (threshold={self.threshold})"
            )
            return {
                "route_type": "ai_reasoning",
                "intent": intent_upper,
                "confidence": confidence,
                "plan": {
                    "action": "reason",
                    "params": {"user_input": user_input},
                    "requires_confirmation": False,
                },
                "reason": "low_confidence_or_conversational" if confidence < self.threshold else "chat_intent",
            }

        # Otherwise, route to task execution
        handler = self._handlers.get(intent_upper, self._default_plan_handler)
        plan = handler(intent_upper, user_input)

        logger.info(f"Routing to task execution: intent={intent_upper}, action={plan.get('action')}")
        return {
            "route_type": "task",
            "intent": intent_upper,
            "confidence": confidence,
            "plan": plan,
        }
