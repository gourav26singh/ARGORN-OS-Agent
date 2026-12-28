"""
AURIC Orchestrator
Central pipeline connecting ML predictor, intent router, AI reasoning, task executor, and memory.
"""

import logging
import re
from datetime import datetime
from typing import Dict, Any, Optional

from config import config
from core.intent_router import IntentRouter
from core.ai_reasoning import AIReasoning

logger = logging.getLogger("AURIC.Orchestrator")


class Orchestrator:
    """End-to-end command orchestration pipeline for AURIC."""

    def __init__(
        self,
        intent_router: Optional[IntentRouter] = None,
        ai_reasoning: Optional[AIReasoning] = None,
        database=None,
        persistence_enabled: bool = True,
        event_callback=None,
    ):
        self.router = intent_router or IntentRouter()
        self.ai = ai_reasoning or AIReasoning()
        self.database = database
        self.persistence_enabled = persistence_enabled and database is not None
        self.event_callback = event_callback

        # Lazy load executor, memory, self-learner, contacts, and messaging
        self._executor = None
        self._memory = None
        self._task_history = None
        self._self_learner = None
        self._contacts = None
        self._messaging = None
        self._pending_message: Optional[Dict[str, Any]] = None

    @property
    def executor(self):
        if self._executor is None:
            try:
                from operations.task_executor import TaskExecutor
                self._executor = TaskExecutor(allowed_dirs=config.ALLOWED_DIRS)
            except Exception as e:
                logger.error(f"Failed to initialize TaskExecutor: {e}")
                self._executor = None
        return self._executor

    @property
    def memory(self):
        if self._memory is None:
            try:
                from memory.conversation_memory import ConversationMemory
                self._memory = ConversationMemory(db=self.database) if self.persistence_enabled else None
            except Exception as e:
                logger.error(f"Failed to initialize ConversationMemory: {e}")
                self._memory = None
        return self._memory

    @property
    def self_learner(self):
        if self._self_learner is None:
            try:
                from memory.self_learning import SelfLearner
                self._self_learner = SelfLearner()
            except Exception as e:
                logger.debug(f"SelfLearner not available: {e}")
                self._self_learner = None
        return self._self_learner

    @property
    def contacts(self):
        if self._contacts is None:
            try:
                from memory.contacts import ContactsManager
                self._contacts = ContactsManager()
            except Exception as e:
                logger.debug(f"ContactsManager not available: {e}")
                self._contacts = None
        return self._contacts

    @property
    def messaging(self):
        if self._messaging is None:
            try:
                from operations.messaging_controller import MessagingController
                self._messaging = MessagingController()
            except Exception as e:
                logger.debug(f"MessagingController not available: {e}")
                self._messaging = None
        return self._messaging

    @property
    def task_history(self):
        if self._task_history is None:
            try:
                from memory.task_history import TaskHistory
                self._task_history = TaskHistory(db=self.database) if self.persistence_enabled else None
            except Exception as e:
                logger.debug(f"TaskHistory not available: {e}")
                self._task_history = None
        return self._task_history

    def _classify_intent(self, user_input: str, allow_sequence: bool = True) -> Dict[str, Any]:
        """Use cheap deterministic routing for common commands, then local ML."""
        clean = re.sub(r"\b(go\s+to)(?:\s+go\s+to)+\b", "go to", user_input.strip().lower())
        planner = self.router.planner
        command_parts = self._split_multi_command(clean)

        # Keep browser choice attached to compound searches instead of letting
        # the trailing action become part of an application name.
        starts_browser = bool(
            re.match(r"^(?:please\s+)?(?:open|launch|start)\s+", clean)
            and planner._extract_requested_browser(clean)
        )
        starts_search = re.match(r"^(?:search|look\s+up|google)(?:\s+the\s+web)?\b", clean)
        if (starts_browser and re.search(r"\b(?:search|look\s+up|google)\b", clean)) or starts_search:
            return {"intent": "WEB_SEARCH", "confidence": 1.0, "raw_intent": "WEB_SEARCH"}

        # Spoken drive navigation and folder paths are filesystem operations,
        # even when speech recognition repeats filler words such as "go to".
        opens_folder = re.search(r"\b(?:open|show|browse|explore|navigate|go\s+to|kholo)\b", clean)
        opens_in_vscode = bool(
            re.search(r"\b(?:in|with|on|using)\s+(?:visual\s+studio\s+code|vs\s*code|vscode)\b|\b(?:vs\s*code|vscode)\s+(?:me|mein)\b", clean)
        )
        drive_navigation = re.search(
            r"\b(?:[a-z]\s+drive|drive\s+[a-z]|the\s+drive)\b.*\b(?:open|show|browse|explore)\b",
            clean,
        )
        drive_root_request = re.search(r"\b(?:[a-z]\s+drive|drive\s+[a-z]|the\s+drive)\b", clean)
        common_folder = re.search(
            r"\b(?:downloads|documents|desktop|pictures|music|videos)\b(?:\s+folder)?\b",
            clean,
        )
        folder_path = re.search(r"\b[a-z]:\\", clean)
        if opens_folder and (
            opens_in_vscode
            or drive_navigation
            or drive_root_request
            or (len(command_parts) <= 1 and (re.search(r"\b(?:folder|directory)\b", clean) or common_folder or folder_path))
        ):
            return {"intent": "OPEN_FOLDER", "confidence": 1.0, "raw_intent": "OPEN_FOLDER"}

        # YouTube song/video playback (English + Hinglish)
        if re.search(r"\byoutube\b", clean) and re.search(
            r"\b(?:play|listen|chalao|bajao|sunao|lagao)\b", clean
        ):
            return {"intent": "PLAY_YOUTUBE", "confidence": 1.0, "raw_intent": "PLAY_YOUTUBE"}

        website_url = planner._extract_website_url(clean)
        requested_browser = planner._extract_requested_browser(clean)
        explicit_url = bool(re.search(r"https?://|\b[a-z0-9-]+\.[a-z]{2,}\b", clean))
        website_command = re.match(r"^(?:please\s+)?(?:(?:can|could)\s+you\s+)?(?:open|visit|go\s+to|browse\s+to)\b", clean)
        hinglish_website_command = bool(
            re.search(r"\b(?:open|kholo|chalao|visit|go\s+to)\b", clean)
            and re.search(r"\b(?:par|pe|me|mein|jao|aur|and|karo|open)\b", clean)
        )
        browser_site_pair = bool(starts_browser and website_url and len(command_parts) == 2)
        if website_url and (
            (website_command and (len(command_parts) <= 1 or browser_site_pair))
            or hinglish_website_command
        ):
            # If user said "open instagram" / "open whatsapp" without mentioning a browser or .com,
            # prefer launching the installed desktop/UWP app if one exists.
            if not requested_browser and not explicit_url:
                try:
                    from operations.app_controller import AppController
                    app_candidate = planner._extract_app_name(
                        clean, prefixes=["open", "launch", "start", "run"]
                    )
                    if app_candidate and AppController()._resolve_app(app_candidate) is not None:
                        return {"intent": "OPEN_APP", "confidence": 1.0, "raw_intent": "OPEN_APP"}
                except Exception:
                    pass
            return {"intent": "OPEN_WEBSITE", "confidence": 1.0, "raw_intent": "OPEN_WEBSITE"}

        if allow_sequence and len(command_parts) > 1 and len(command_parts) <= 5:
            steps = []
            active_browser = None
            for part in command_parts:
                part_classification = self._classify_intent(part, allow_sequence=False)
                if part_classification["intent"] in {"CHAT", "UNKNOWN"}:
                    steps = []
                    break
                routed = self.router.route(
                    part_classification["intent"], part, part_classification["confidence"]
                )
                if routed.get("route_type") != "task":
                    steps = []
                    break
                step = routed["plan"]
                params = step.setdefault("params", {})
                requested_browser = params.get("browser")
                if not requested_browser and step.get("action") == "open_app":
                    requested_browser = planner._extract_requested_browser(part)
                if requested_browser:
                    active_browser = requested_browser
                elif active_browser and step.get("action") in {"web_search", "open_website"}:
                    params["browser"] = active_browser
                steps.append(step)
            if steps:
                if (
                    len(steps) > 1
                    and steps[0].get("action") == "open_app"
                    and planner._extract_requested_browser(command_parts[0])
                    and all(step.get("action") in {"web_search", "open_website"} for step in steps[1:])
                ):
                    steps.pop(0)
                return {
                    "intent": "SEQUENCE", "confidence": 1.0,
                    "raw_intent": "SEQUENCE", "steps": steps,
                }

        rules = (
            (r"\b(what time|current time|time is it)\b", "GET_TIME"),
            (r"\b(check|show|get|how much).*(ram|memory)\b|\bram usage\b", "CHECK_RAM"),
            (r"\b(check|show|get|how much).*(cpu|processor)\b|\bcpu usage\b", "CHECK_CPU"),
            (r"\b(check|show|get|how much).*(disk|storage)\b|\bdisk usage\b", "CHECK_DISK"),
            (r"\b(system status|status report|system health)\b", "SYSTEM_STATUS"),
        )
        for pattern, intent_name in rules:
            if re.search(pattern, clean):
                return {"intent": intent_name, "confidence": 1.0, "raw_intent": intent_name}

        # Route all explicit open/launch requests (English + Hinglish) to the installed-app resolver;
        # the resolver reports a useful error if Windows has no matching app.
        if re.match(r"^(?:please\s+)?(?:(?:can|could)\s+you\s+)?(?:open|launch|start|run)\s+.+", clean) or re.search(
            r"\b(?:open\s+karo|kholo)\s*$", clean
        ):
            return {"intent": "OPEN_APP", "confidence": 1.0, "raw_intent": "OPEN_APP"}
        if re.search(r"\b(hello|hi|hey)\b", clean) or clean.startswith(("explain what you can do", "what can you do")):
            return {"intent": "CHAT", "confidence": 1.0, "raw_intent": "CHAT"}
        try:
            from neural_engine.predict import predict
            result = predict(user_input, threshold=config.CONFIDENCE_THRESHOLD)
            return {
                "intent": result.get("intent", "UNKNOWN"),
                "confidence": result.get("confidence", 0.0),
                "raw_intent": result.get("raw_intent", result.get("intent", "UNKNOWN")),
            }
        except Exception as e:
            logger.warning(f"ML intent prediction bypassed/unavailable: {e}")
            # Fallback heuristic for basic greetings or queries
            clean = user_input.strip().lower()
            if any(clean.startswith(w) for w in ["open", "launch", "start"]):
                return {"intent": "OPEN_APP", "confidence": 0.85, "raw_intent": "OPEN_APP"}
            if any(clean.startswith(w) for w in ["close", "quit", "exit"]):
                return {"intent": "CLOSE_APP", "confidence": 0.85, "raw_intent": "CLOSE_APP"}
            if "status" in clean or "system" in clean:
                return {"intent": "SYSTEM_STATUS", "confidence": 0.80, "raw_intent": "SYSTEM_STATUS"}
            if "cpu" in clean:
                return {"intent": "CHECK_CPU", "confidence": 0.80, "raw_intent": "CHECK_CPU"}
            if "ram" in clean or "memory" in clean:
                return {"intent": "CHECK_RAM", "confidence": 0.80, "raw_intent": "CHECK_RAM"}
            return {"intent": "UNKNOWN", "confidence": 0.0, "raw_intent": "UNKNOWN"}

    @staticmethod
    def _split_multi_command(text: str) -> list[str]:
        """Split only at conjunctions that clearly introduce another command."""
        command = r"(?:please\s+)?(?:open|launch|start|run|close|quit|search|look\s+up|visit|browse|go\s+to|check|show|get|system\s+status|what\s+time)\b"
        parts = re.split(rf"\s+(?:and\s+then|then|and)\s+(?={command})", text, flags=re.IGNORECASE)
        return [part.strip(" ,.") for part in parts if part.strip(" ,.")]

    def run(self, user_input: str) -> Dict[str, Any]:
        """
        Execute full pipeline:
        1. Classify intent
        2. Validate confidence & route
        3. Execute tool or invoke AI reasoning
        4. Save to conversation memory
        5. Return structured result
        """
        clean_input = (user_input or "").strip()
        if not clean_input:
            return {
                "response": "I didn't catch that. What would you like me to do?",
                "intent": "UNKNOWN",
                "confidence": 0.0,
                "action_taken": "none",
                "status": "empty_input",
            }

        # Normalize STT mispronunciations / spacing quirks before classification
        from core.fuzzy_corrector import normalize_voice_command
        clean_input = normalize_voice_command(clean_input)

        # 0. Voice wake-up / stop directives (English & Hindi/Hinglish)
        from core.voice_commands import match_voice_directive
        directive = match_voice_directive(clean_input)
        if directive:
            if directive["kind"] == "stop":
                self._pending_message = None
            return {
                "response": directive["response"],
                "intent": "VOICE_DIRECTIVE",
                "confidence": 1.0,
                "action_taken": directive["kind"],
                "status": "success",
            }

        # 0.5 Pending messaging confirmation / clarification gate
        if self._pending_message is not None:
            return self._handle_pending_message(clean_input)

        # 0.6 WhatsApp / Instagram messaging & call intent parser
        from core.messaging_parser import parse_messaging_intent
        known_contacts = self.contacts.load_contacts() if self.contacts else []
        msg_intent = parse_messaging_intent(clean_input, contacts=known_contacts)
        if msg_intent is not None:
            return self._handle_messaging_intent(msg_intent)

        # 1. Check Self-Learning memory first, then classify intent
        learned = self.self_learner.lookup(clean_input) if self.self_learner else None
        if learned:
            intent = learned["intent"]
            confidence = 1.0
            route_info = {
                "route_type": "task",
                "intent": intent,
                "confidence": confidence,
                "plan": {
                    "action": learned["action"],
                    "params": learned["params"],
                    "requires_confirmation": False,
                },
            }
            self._emit("intent_detected", f"Learned rule applied: {intent} ({learned['action']})")
        else:
            classification = self._classify_intent(clean_input)
            intent = classification["intent"]
            confidence = classification["confidence"]
            self._emit("intent_detected", f"Intent detected: {intent} ({confidence:.2f})")

            # 2. Route
            if classification.get("steps"):
                route_info = {
                    "route_type": "task",
                    "intent": intent,
                    "confidence": confidence,
                    "plan": {"action": "run_sequence", "params": {"steps": classification["steps"]}},
                }
            else:
                route_info = self.router.route(intent, clean_input, confidence)
        route_type = route_info.get("route_type", "ai_reasoning")
        plan = route_info.get("plan", {})
        action = plan.get("action", "reason")
        self._emit("task_planned", f"Task planned: {action}")
        if plan.get("requires_confirmation"):
            self._emit("guardian_required", f"Guardian approval required: {action}")

        response_text = ""
        command_status = "success"
        action_taken = action
        raw_result = None

        # 3. Execute or Reason
        if route_type == "task" and self.executor is not None:
            try:
                self._emit("tool_started", f"Tool execution started: {action}")
                exec_result = self.executor.execute(plan)
                raw_result = exec_result

                # Check if message is directly usable
                if isinstance(exec_result, dict):
                    msg = exec_result.get("message")
                    if msg:
                        response_text = msg
                    elif exec_result.get("success") is True:
                        response_text = f"Action '{action}' executed successfully."
                    elif exec_result.get("success") is False:
                        response_text = f"Unable to complete '{action}': {exec_result.get('error', 'Unknown issue')}."
                    else:
                        response_text = str(exec_result)
                else:
                    response_text = str(exec_result)
                if isinstance(exec_result, dict) and exec_result.get("success") is False:
                    command_status = "failed"
                    self._emit("tool_failed", f"Tool execution failed: {action}")
                else:
                    self._emit("tool_completed", f"Tool execution completed: {action}")

                # Record in Self-Learning Loop
                if self.self_learner:
                    self.self_learner.record_outcome(
                        raw_text=clean_input,
                        intent=intent,
                        action=action,
                        params=plan.get("params", {}),
                        success=(command_status == "success"),
                        error_message=response_text if command_status != "success" else "",
                    )

                # Record in TaskHistory if available
                if self.task_history:
                    try:
                        self.task_history.log_task(
                            task_type=action,
                            params=plan.get("params", {}),
                            status="success" if exec_result.get("success", True) else "failed",
                            result=response_text,
                        )
                    except Exception as th_err:
                        logger.warning("Failed to log task history (%s).", type(th_err).__name__)

            except Exception as exc:
                logger.error(f"Task execution exception for '{action}': {exc}")
                response_text = f"Encountered a problem while executing {action}: {exc}"
                command_status = "failed"
                self._emit("tool_failed", f"Tool execution failed: {action}")
        elif route_type == "task":
            response_text = f"Unable to run '{action}': the tool executor is unavailable."
            command_status = "failed"
            self._emit("tool_failed", f"Tool execution failed: {action} (executor unavailable)")
        else:
            # Route to AI Reasoning
            action_taken = "ai_reasoning"
            context = {
                "intent": intent,
                "confidence": confidence,
            }
            response_text = self.ai.reason(clean_input, context=context)

        # 4. Save to Memory
        if self.memory:
            try:
                self.memory.add_exchange(
                    user_input=clean_input,
                    response=response_text,
                    intent=intent,
                    confidence=confidence,
                )
            except Exception as mem_err:
                logger.warning("Failed to record exchange in MySQL memory (%s).", type(mem_err).__name__)

        # 5. Return structured result
        return {
            "response": response_text,
            "intent": intent,
            "confidence": confidence,
            "action_taken": action_taken,
            "status": command_status,
            "raw_result": raw_result,
        }

    def _emit(self, event_type: str, message: str):
        if self.event_callback:
            try:
                self.event_callback(event_type, message)
            except Exception:
                logger.exception("Activity event callback failed")

    def _build_confirmation_prompt(self, app: str, contact: Dict[str, Any], text: str) -> str:
        app_title = app.title()
        name = contact.get("name", "Unknown")
        detail = contact.get("phone") if app == "whatsapp" else f"@{str(contact.get('instagram', '')).lstrip('@')}"
        return (
            f"Send {app_title} message to {name} ({detail}): "
            f"\"{text}\". Say yes to confirm."
        )

    def _handle_messaging_intent(self, parsed: Dict[str, Optional[str]]) -> Dict[str, Any]:
        import time
        action = parsed.get("action")
        app = parsed.get("app") or ""
        name = parsed.get("name")
        text = parsed.get("text")

        if action == "unsupported":
            return {
                "response": parsed.get("reply") or "This action is not supported.",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "unsupported",
                "status": "unsupported",
                "parsed_intent": parsed,
            }

        if action == "open":
            res = self.messaging.open_app(app) if self.messaging else {"success": False, "message": "Messaging unavailable."}
            return {
                "response": res.get("message", parsed.get("reply") or f"Opened {app.title()}."),
                "intent": "OPEN_APP",
                "confidence": 1.0,
                "action_taken": "open_app",
                "status": "success" if res.get("success") else "failed",
                "parsed_intent": parsed,
            }

        if not app:
            return {
                "response": "Which app should I use — WhatsApp or Instagram?",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "clarify",
                "status": "needs_clarification",
                "parsed_intent": parsed,
            }

        if not name:
            self._pending_message = {
                "stage": "need_name",
                "app": app,
                "name": None,
                "text": text,
                "expires_at": time.monotonic() + 60.0,
            }
            return {
                "response": f"Who would you like to message on {app.title()}?",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "clarify",
                "status": "needs_clarification",
                "parsed_intent": parsed,
            }

        lookup = self.contacts.find_contact(name) if self.contacts else {"status": "not_found", "message": "Contacts unavailable."}
        # If user omitted "that" (e.g. "send WhatsApp message to Siddharth what are you doing"),
        # check if the leading 1-2 words uniquely match a contact and move the rest to text.
        if lookup["status"] == "not_found" and self.contacts and len(name.split()) >= 2:
            name_words = name.split()
            for prefix_len in (2, 1):
                if len(name_words) > prefix_len:
                    candidate_name = " ".join(name_words[:prefix_len])
                    candidate_lookup = self.contacts.find_contact(candidate_name)
                    if candidate_lookup["status"] == "found":
                        trailing = " ".join(name_words[prefix_len:]).strip()
                        trailing = re.sub(
                            r"^(?:(?:on|via|in)\s+)?(?:whatsapp|instagram|insta)\s+",
                            "",
                            trailing,
                            flags=re.IGNORECASE,
                        ).strip()
                        text = f"{trailing} {text}".strip() if text else trailing
                        lookup = candidate_lookup
                        break

        if lookup["status"] in {"not_found", "ambiguous"}:
            self._pending_message = {
                "stage": "choose_contact" if lookup["status"] == "ambiguous" else "need_name",
                "app": app,
                "name": name,
                "text": text,
                "expires_at": time.monotonic() + 60.0,
            }
            return {
                "response": lookup["message"],
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "clarify",
                "status": "needs_clarification",
                "parsed_intent": parsed,
            }

        contact = lookup["contact"]
        if action == "call":
            self._pending_message = {
                "stage": "confirm",
                "kind": "call",
                "app": "whatsapp",
                "contact": contact,
                "text": None,
                "expires_at": time.monotonic() + 45.0,
            }
            return {
                "response": f"Should I call {contact['name']} on WhatsApp? Say yes to confirm.",
                "intent": "CALL_WHATSAPP",
                "confidence": 1.0,
                "action_taken": "awaiting_confirmation",
                "status": "awaiting_confirmation",
                "parsed_intent": parsed,
            }

        if not text:
            self._pending_message = {
                "stage": "need_text",
                "app": app,
                "contact": contact,
                "text": None,
                "expires_at": time.monotonic() + 60.0,
            }
            return {
                "response": f"What message should I send to {contact['name']} on {app.title()}?",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "clarify",
                "status": "needs_clarification",
                "parsed_intent": parsed,
            }

        # Ask for explicit "yes" confirmation before sending
        self._pending_message = {
            "stage": "confirm",
            "app": app,
            "contact": contact,
            "text": text,
            "expires_at": time.monotonic() + 45.0,
        }
        return {
            "response": self._build_confirmation_prompt(app, contact, text),
            "intent": "SEND_MESSAGE",
            "confidence": 1.0,
            "action_taken": "awaiting_confirmation",
            "status": "awaiting_confirmation",
            "parsed_intent": parsed,
        }

    def _handle_pending_message(self, user_input: str) -> Dict[str, Any]:
        import time
        pending = self._pending_message
        if pending is None or time.monotonic() > pending.get("expires_at", 0):
            self._pending_message = None
            return {
                "response": "Message cancelled due to timeout.",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "cancelled",
                "status": "cancelled",
            }

        clean = re.sub(r"[^\w\s]", " ", user_input.strip().lower())
        clean = re.sub(r"\s+", " ", clean).strip()
        stage = pending.get("stage")

        if stage == "confirm":
            self._pending_message = None
            words = set(clean.split())
            has_negative = bool(words & {"no", "not", "nope", "nah", "nahi", "nhi", "cancel", "stop", "mat", "dont", "don't", "wait", "maybe"})
            has_yes = (
                clean in {
                    "yes", "yeah", "yep", "ya", "yas", "haan", "ha", "han", "ji",
                    "ok", "okay", "confirm", "send", "send it", "ok yes",
                    "yes send", "yes boss", "haan ji", "haan bhejo", "kar do",
                }
                or (not has_negative and bool(words & {"yes", "yeah", "yep", "ya", "haan", "confirm"}) and len(words) <= 5)
            )
            if has_yes:
                if pending.get("kind") == "call":
                    plan = {
                        "action": "call_whatsapp",
                        "params": {"contact": pending["contact"]},
                    }
                    res = self.executor.execute(plan) if self.executor else self.messaging.call_whatsapp(
                        pending["contact"]
                    )
                    return {
                        "response": res.get("message", "Call processed."),
                        "intent": "CALL_WHATSAPP",
                        "confidence": 1.0,
                        "action_taken": "call_whatsapp",
                        "status": "success" if res.get("success") else "failed",
                        "raw_result": res,
                    }
                plan = {
                    "action": "send_message",
                    "params": {
                        "app": pending["app"],
                        "contact": pending["contact"],
                        "text": pending["text"],
                    },
                }
                res = self.executor.execute(plan) if self.executor else self.messaging.send_message(
                    pending["app"], pending["contact"], pending["text"]
                )
                return {
                    "response": res.get("message", "Message processed."),
                    "intent": "SEND_MESSAGE",
                    "confidence": 1.0,
                    "action_taken": "send_message",
                    "status": "success" if res.get("success") else "failed",
                    "raw_result": res,
                }
            # Any unclear reply or "no" cancels safely
            return {
                "response": "Message cancelled.",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "cancelled",
                "status": "cancelled",
            }

        if clean in {"cancel", "no", "stop", "nevermind", "mat bhejo"}:
            self._pending_message = None
            return {
                "response": "Message cancelled.",
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "cancelled",
                "status": "cancelled",
            }

        if stage in {"need_name", "choose_contact"}:
            from core.messaging_parser import parse_messaging_intent
            new_cmd = parse_messaging_intent(user_input, use_llm_fallback=False)
            if new_cmd is not None:
                self._pending_message = None
                return self._handle_messaging_intent(new_cmd)
            # If user spoke an app name ("on Instagram") or a non-name command, don't trap them
            if clean.startswith(("on ", "in ", "via ", "dm ", "send ", "open ", "check ")) or len(clean.split()) > 4:
                self._pending_message = None
                return self.run(user_input)
            lookup = self.contacts.find_contact(user_input) if self.contacts else {"status": "not_found", "message": "Contacts unavailable."}
            if lookup["status"] != "found":
                # Clear pending state after a failed lookup so the next command isn't trapped
                self._pending_message = None
                return {
                    "response": lookup["message"],
                    "intent": "SEND_MESSAGE",
                    "confidence": 1.0,
                    "action_taken": "clarify",
                    "status": "needs_clarification",
                }
            contact = lookup["contact"]
            if not pending.get("text"):
                self._pending_message = {
                    "stage": "need_text",
                    "app": pending["app"],
                    "contact": contact,
                    "text": None,
                    "expires_at": time.monotonic() + 60.0,
                }
                return {
                    "response": f"What message should I send to {contact['name']} on {pending['app'].title()}?",
                    "intent": "SEND_MESSAGE",
                    "confidence": 1.0,
                    "action_taken": "clarify",
                    "status": "needs_clarification",
                }
            self._pending_message = {
                "stage": "confirm",
                "app": pending["app"],
                "contact": contact,
                "text": pending["text"],
                "expires_at": time.monotonic() + 45.0,
            }
            return {
                "response": self._build_confirmation_prompt(pending["app"], contact, pending["text"]),
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "awaiting_confirmation",
                "status": "awaiting_confirmation",
            }

        if stage == "need_text":
            msg_text = user_input.strip()
            if not msg_text:
                return {
                    "response": "Please say the message text you want to send.",
                    "intent": "SEND_MESSAGE",
                    "confidence": 1.0,
                    "action_taken": "clarify",
                    "status": "needs_clarification",
                }
            self._pending_message = {
                "stage": "confirm",
                "app": pending["app"],
                "contact": pending["contact"],
                "text": msg_text,
                "expires_at": time.monotonic() + 45.0,
            }
            return {
                "response": self._build_confirmation_prompt(pending["app"], pending["contact"], msg_text),
                "intent": "SEND_MESSAGE",
                "confidence": 1.0,
                "action_taken": "awaiting_confirmation",
                "status": "awaiting_confirmation",
            }

        self._pending_message = None
        return {
            "response": "Message cancelled.",
            "intent": "SEND_MESSAGE",
            "confidence": 1.0,
            "action_taken": "cancelled",
            "status": "cancelled",
        }
