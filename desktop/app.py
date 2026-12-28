"""
AURIC Desktop Application Lifecycle & Controller
Initializes backend services, starts QApplication, creates MainWindow,
and bridges UI interactions with async backend execution.
"""

import sys
import logging
from typing import Dict, Any, Optional

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, QThread, Signal, Slot

        # Setup module logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("AURIC.App")


class CommandWorker(QObject):
    """
    Worker thread task for executing commands via Orchestrator
    without freezing or blocking the PySide6 UI event loop.
    """
    finished = Signal(dict)
    error = Signal(str)

    def __init__(self, orchestrator, command_text: str, voice_controller=None):
        super().__init__()
        self.orchestrator = orchestrator
        self.command_text = command_text
        self.voice = voice_controller

    @Slot()
    def process(self):
        try:
            if self.orchestrator:
                result = self.orchestrator.run(self.command_text)
            else:
                result = {
                    "response": f"[Backend Offline] Received: '{self.command_text}'",
                    "intent": "UNKNOWN",
                    "confidence": 0.0,
                    "action_taken": "none",
                    "status": "backend_unavailable"
                }

            self.finished.emit(result)
        except Exception as e:
            logger.error(f"Error processing command in worker thread: {e}", exc_info=True)
            self.error.emit(str(e))


class AURICApp(QObject):
    """
    Main AURIC Desktop Application controller.
    Initializes backend services in sequence and boots the UI.
    """

    def __init__(self):
        super().__init__()
        self.app = None
        self.window = None
        self.services: Dict[str, Any] = {}
        self._active_threads = []
        # Keep Python wrappers alive until the native QThread has stopped.
        # A worker created as a local in _start_next_command can otherwise be
        # collected while its thread is still running, leaving the UI busy.
        self._active_workers = {}
        self._command_active = False
        self._pending_commands = []
        self._max_pending_commands = 5
        self._voice_state = "idle"
        self._voice_standby = False
        self._awaiting_wake = True
        self._last_spoken_text = ""
        self._last_time_period = None
        self._time_check_timer = None

        # Backend service references
        self.config = None
        self.database = None
        self.memory = None
        self.monitor = None
        self.voice = None
        self.provider_mgr = None
        self.orchestrator = None

        self._init_backend()

    def _init_backend(self):
        """
        Initialize backend subsystems in strict required order:
        1. Config
        2. Database
        3. ConversationMemory
        4. SystemMonitor
        5. VoiceController
        6. ProviderManager
        7. Orchestrator
        """
        logger.info("Initializing AURIC Backend Services...")

        # 1. Config
        try:
            import config
            self.config = getattr(config, "config", config)
            self.services["config"] = self.config
            logger.info("✓ Config initialized")
        except Exception as e:
            logger.warning(f"Config initialization warning: {e}")

        # 2. Database
        try:
            from memory.database import Database
            self.database = Database()
            self.database.initialize()
            self.services["database"] = self.database
            logger.info("MySQL database initialized")
        except Exception as e:
            logger.warning(f"Database initialization warning: {e}")
            self.database = None

        # 3. ConversationMemory
        try:
            from memory.conversation_memory import ConversationMemory
            self.memory = ConversationMemory(db=self.database)
            self.services["memory"] = self.memory
            logger.info("✓ Conversation Memory initialized")
        except Exception as e:
            logger.warning(f"ConversationMemory initialization warning: {e}")

        # 4. SystemMonitor
        try:
            from operations.system_monitor import SystemMonitor
            self.monitor = SystemMonitor()
            self.services["monitor"] = self.monitor
            logger.info("✓ System Monitor initialized")
        except Exception as e:
            logger.warning(f"SystemMonitor initialization warning: {e}")

        # 5. VoiceController
        try:
            from voice.voice_controller import VoiceController
            self.voice = VoiceController()
            self.services["voice"] = self.voice
            logger.info("✓ Voice Controller initialized")
        except Exception as e:
            logger.warning(f"VoiceController initialization warning: {e}")

        # 6. ProviderManager
        try:
            from ai_providers.provider_manager import ProviderManager
            self.provider_mgr = ProviderManager()
            self.services["provider_manager"] = self.provider_mgr
            logger.info("✓ AI Provider Manager initialized")
        except Exception as e:
            logger.warning(f"ProviderManager initialization warning: {e}")

        # 7. Orchestrator
        try:
            from core.orchestrator import Orchestrator
            self.orchestrator = Orchestrator(database=self.database, persistence_enabled=bool(self.database))
            self.services["orchestrator"] = self.orchestrator
            logger.info("✓ Orchestrator initialized")
        except Exception as e:
            logger.warning(f"Orchestrator initialization warning: {e}")

    def run(self) -> int:
        """
        Start the Qt event loop and present MainWindow.
        """
        # Ensure a QApplication exists
        self.app = QApplication.instance()
        if not self.app:
            self.app = QApplication(sys.argv)

        self.app.setApplicationName("ARGORN Command Center")
        self.app.setOrganizationName("ARGORN AI")
        self.app.aboutToQuit.connect(self._shutdown)

        # Import MainWindow here to ensure PySide6 and classes are ready
        from desktop.main_window import MainWindow
        self.window = MainWindow(backend_services=self.services)
        self.orchestrator.event_callback = lambda event, message: self.window.activity_event.emit(
            message, "error" if event == "tool_failed" else "warning" if event == "guardian_required" else "success" if event == "tool_completed" else "info"
        ) if self.orchestrator else None
        self.window.voice_toggle_requested.connect(self.toggle_voice)
        self.window.voice_text_received.connect(self.on_voice_text)
        if self.voice:
            self.voice.state_callback = self._on_voice_state
        self.window.page_settings.settings_saved.connect(self.apply_settings)

        # Wire up command requests to async worker
        self.window.command_requested.connect(self.on_command_requested)

        # Update initial status cards based on loaded services
        cmd_page = self.window.page_cmd
        cmd_page.update_service_status(
            "ai_core",
            "online" if self.orchestrator else "warning",
            "Ready" if self.orchestrator else "Degraded"
        )
        cmd_page.update_service_status(
            "memory",
            "online" if self.database else "offline",
            "MySQL Connected" if self.database else "MySQL Unavailable"
        )
        voice_status = self.voice.get_status() if self.voice else {}
        if voice_status.get("tts_available"):
            voice_message = "Speech output ready" + ("; microphone ready" if voice_status.get("mic_available") else "; microphone unavailable")
            voice_state = "online"
        else:
            reason = voice_status.get("tts_error") or "No Windows speech engine is available."
            voice_message = f"Speech output unavailable: {reason}"
            voice_state = "warning"
        cmd_page.update_service_status("voice", voice_state, voice_message)
        provider_configured = bool(self.config and (getattr(self.config, "GROQ_API_KEY", "") or getattr(self.config, "GEMINI_API_KEY", "")))
        cmd_page.update_service_status(
            "provider",
            "online" if self.provider_mgr and provider_configured else "warning",
            f"{getattr(self.config, 'PRIMARY_PROVIDER', 'groq').title()} configured" if provider_configured else "No provider key configured"
        )

        cmd_page.log_activity("ARGORN Desktop UI launched successfully", activity_type="success")

        self.window.show()
        from PySide6.QtCore import QTimer
        QTimer.singleShot(400, self._auto_start_voice)
        self._time_check_timer = QTimer(self)
        self._time_check_timer.timeout.connect(self._check_time_transition)
        self._time_check_timer.start(60000)  # Check every 60s for Morning -> Afternoon -> Evening -> Night
        return self.app.exec()

    def on_command_requested(self, command_text: str):
        """
        Queue commands and process them one at a time on background QThreads.
        """
        from core.voice_commands import match_voice_directive, match_ui_navigation
        directive = match_voice_directive(
            command_text,
            standby=self._voice_standby,
            speaking=(self._voice_state == "speaking"),
        )
        if directive and directive["kind"] == "stop":
            self._voice_standby = False
            self._pending_commands.clear()
            if self.voice:
                self.voice.stop_speaking()
            reply = directive["response"]
            if self.window:
                self.window.post_auric_response(reply)
                self.window.set_voice_state("listening")
                self.window.page_cmd.log_activity("Voice stopped by Boss", activity_type="warning")
            if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                self.voice.speak(reply)
            return

        nav = match_ui_navigation(command_text)
        if nav and self.window:
            page_idx = nav["page_index"]
            page_name = nav["page_name"]
            reply = f"Opening {page_name}, Boss."
            self.window.navigate_to(page_idx)
            self.window.post_auric_response(reply)
            self.window.page_cmd.log_activity(f"Navigated to {page_name}", activity_type="info")
            if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                self.voice.speak(reply)
            return

        if self._command_active and len(self._pending_commands) >= self._max_pending_commands:
            message = "ARGORN's command queue is full. Wait for a response before sending another command."
            if self.window:
                self.window.page_chat.append_auric_message(message)
                self.window.statusBar.showMessage(message)
            return
        self._pending_commands.append(command_text)
        if self._command_active:
            if self.window:
                self.window.statusBar.showMessage(
                    f"Queued command ({len(self._pending_commands)} waiting)."
                )
                self.window.page_cmd.log_activity(
                    f"Command queued: {command_text[:80]}", activity_type="info"
                )
            return
        self._start_next_command()

    def _start_next_command(self):
        if self._command_active or not self._pending_commands:
            return
        command_text = self._pending_commands.pop(0)
        self._command_active = True
        if self.window:
            self.window.statusBar.showMessage(f"Processing command: {command_text[:40]}...")
            self.window.page_chat.chat_widget.set_processing(True)
        thread = QThread()
        worker = CommandWorker(
            orchestrator=self.orchestrator,
            command_text=command_text,
            voice_controller=self.voice if getattr(self.config, "VOICE_ENABLED", True) else None
        )
        worker.moveToThread(thread)

        from PySide6.QtCore import Qt as _Qt
        thread.started.connect(worker.process)
        # Use QueuedConnection so UI updates run on the main thread
        worker.finished.connect(self._on_worker_finished, _Qt.QueuedConnection)
        worker.error.connect(self._on_worker_error, _Qt.QueuedConnection)

        # Cleanup from a QObject-bound slot so Qt delivers it on this
        # controller's (UI) thread.
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        worker.error.connect(thread.quit)
        worker.error.connect(worker.deleteLater)
        thread.finished.connect(self._cleanup_finished_thread, _Qt.QueuedConnection)
        thread.finished.connect(thread.deleteLater)

        self._active_threads.append(thread)
        self._active_workers[thread] = worker

        thread.start()

    @Slot()
    def _cleanup_finished_thread(self):
        thread = self.sender()
        if thread in self._active_threads:
            self._active_threads.remove(thread)
        if thread is not None:
            self._active_workers.pop(thread, None)

    @Slot(dict)
    def _on_worker_finished(self, result: dict):
        response = result.get("response", "Command processed.")
        logger.info(f"Worker finished. Response preview: {response[:80]}")
        if self.window:
            if result.get("status") in {"error", "failed"} or response.lower().startswith("ai provider error:"):
                self.window.post_command_error(response)
            else:
                self.window.post_auric_response(response)
                self.window.page_cmd.log_activity("AI response generated", activity_type="success")
        # Speech is optional and has its own audio thread. Start it only after
        # the chat result is visible, so TTS/COM startup cannot hold the reply.
        if self.voice and response and getattr(self.config, "VOICE_ENABLED", True):
            try:
                self._last_spoken_text = response
                if not self.voice.speak(response) and self.window:
                    reason = self.voice.get_status().get("tts_error") or "no Windows speech engine is available"
                    self.window.statusBar.showMessage(f"Speech output unavailable: {reason}", 10000)
            except Exception as speech_error:
                logger.warning("Voice playback could not start (%s).", type(speech_error).__name__)
        self._complete_command()

    @Slot(str)
    def _on_worker_error(self, err_msg: str):
        if self.window:
            self.window.post_command_error(f"Execution error: {err_msg}")
            self.window.statusBar.showMessage(f"Error: {err_msg[:60]}")
            self.window.page_cmd.log_activity(f"Error executing command: {err_msg}", activity_type="error")
        self._complete_command()

    def _complete_command(self):
        self._command_active = False
        if self._pending_commands:
            self._start_next_command()

    def _greet_on_launch(self):
        """Greet Boss once on launch based on the current local time."""
        from core.voice_commands import get_time_transition_message
        period, message = get_time_transition_message()
        self._last_time_period = period
        if self.window:
            self.window.page_cmd.set_response_preview(message)
            self.window.page_cmd.log_activity(f"Launch greeting ({period})", activity_type="info")
        if self.voice and getattr(self.config, "VOICE_ENABLED", True):
            self._last_spoken_text = message
            self.voice.speak(message)

    def _check_time_transition(self):
        """Automatically greet Boss with a sweet message when time-of-day shifts."""
        from core.voice_commands import get_time_transition_message
        period, message = get_time_transition_message()
        if self._last_time_period is None:
            self._last_time_period = period
            return
        if period != self._last_time_period:
            self._last_time_period = period
            if self.window:
                self.window.post_auric_response(message)
                self.window.page_cmd.log_activity(f"Time transition greeting ({period})", activity_type="info")
            if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                self._last_spoken_text = message
                self.voice.speak(message)

    def _auto_start_voice(self):
        """Start background wake-word listening (or mic hot-plug watch) on launch."""
        if not self.voice or not self.window:
            return
        if not getattr(self.config, "VOICE_ENABLED", True):
            return
        status = self.voice.get_status()
        if status.get("stt_available") and not status.get("listening"):
            listening = self.voice.toggle_listening(
                callback=lambda text: self.window.voice_text_received.emit(text),
                error_callback=self._on_stt_error,
                is_speaking_fn=lambda: self._voice_state == "speaking",
                clap_callback=lambda: self.window.voice_text_received.emit("__CLAP__"),
                awaiting_wake_fn=lambda: self._awaiting_wake,
            )
            if listening:
                self.window.set_voice_state("standby" if self._awaiting_wake else ("listening" if status.get("mic_available") else "error"))

    def _on_stt_error(self, msg: str):
        if self.voice and getattr(self.config, "VOICE_ENABLED", True) and self._voice_state != "speaking":
            self._last_spoken_text = msg
            self.voice.speak(msg)

    def _is_tts_echo(self, heard_text: str) -> bool:
        """Return True if *heard_text* is likely speaker-to-mic echo of ARGORN's own speech."""
        if not self._last_spoken_text or not heard_text:
            return False
        import re
        heard_clean = re.sub(r"[^\w\s]", " ", heard_text.lower()).strip()
        heard_clean = re.sub(r"\s+", " ", heard_clean)
        spoken_clean = re.sub(r"[^\w\s]", " ", self._last_spoken_text.lower()).strip()
        spoken_clean = re.sub(r"\s+", " ", spoken_clean)
        if not heard_clean or not spoken_clean:
            return False
        # Never treat explicit command starters or confirmation words as echo
        if re.match(r"^(?:open|close|stop|ruk|ruko|chup|check|play|wake|search|show|create|delete|what|yes|yeah|yep|ya|haan|ha|han|ji|ok|okay|no|cancel|confirm|send)\b", heard_clean):
            return False
        # During confirmation, never drop a phrase containing an affirmative word
        if getattr(getattr(self, "orchestrator", None), "_pending_message", None) is not None:
            if re.search(r"\b(?:yes|yeah|yep|ya|haan|confirm)\b", heard_clean):
                return False
        if len(heard_clean) >= 6 and heard_clean in spoken_clean:
            return True
        heard_words = set(heard_clean.split())
        spoken_words = set(spoken_clean.split())
        if len(heard_words) >= 2 and len(heard_words & spoken_words) / len(heard_words) >= 0.75:
            return True
        return False

    @Slot(str)
    def on_voice_text(self, text: str):
        """Handle transcribed voice input, including wake-up, clap, and stop directives."""
        if not self.window or not text:
            return

        if text == "__CLAP__":
            if not self._awaiting_wake:
                return
            from core.voice_commands import get_unique_time_greeting, get_time_transition_message
            self._awaiting_wake = False
            self._voice_standby = False
            self._last_time_period = get_time_transition_message()[0]
            reply = get_unique_time_greeting()
            self.window.page_chat.append_user_message("[Clap]")
            self.window.post_auric_response(reply)
            self.window.set_voice_state("listening")
            self.window.page_cmd.log_activity("ARGORN woken up by clap", activity_type="success")
            if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                self._last_spoken_text = reply
                self.voice.speak(reply)
            return

        logger.info("Voice input received (state=%s, standby=%s): %r", self._voice_state, self._voice_standby, text)
        from core.voice_commands import match_voice_directive
        directive = match_voice_directive(
            text,
            standby=(self._voice_standby or self._awaiting_wake),
            speaking=(self._voice_state == "speaking"),
        )

        if directive:
            kind = directive["kind"]
            reply = directive["response"]
            self.window.page_chat.append_user_message(text)

            if kind == "stop":
                self._voice_standby = False
                self._pending_commands.clear()
                if self.voice:
                    self.voice.stop_speaking()
                self.window.post_auric_response(reply)
                self.window.set_voice_state("listening")
                self.window.page_cmd.log_activity("Voice stopped by Boss", activity_type="warning")
                if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                    self.voice.speak(reply)
                return

            if kind == "wake":
                from core.voice_commands import get_time_transition_message
                self._voice_standby = False
                self._awaiting_wake = False
                self._last_time_period = get_time_transition_message()[0]
                self.window.post_auric_response(reply)
                self.window.set_voice_state("listening")
                self.window.page_cmd.log_activity("ARGORN woken up by voice", activity_type="success")
                if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                    self._last_spoken_text = reply
                    self.voice.speak(reply)
                return

        if self._awaiting_wake:
            # Stay silent on launch until user says hello / wake up / claps
            return

        if self._voice_standby:
            # Ignore ambient speech until user says "ARGORN" or a wake-up command
            return

        if self._voice_state == "speaking":
            if self._is_tts_echo(text):
                logger.debug("Ignored speaker-to-mic echo: %r", text)
                return
            # Barge-in: user issued a new command while ARGORN was speaking -> stop speaking immediately!
            logger.info("Voice barge-in detected; interrupting speech for command: %r", text)
            if self.voice:
                self.voice.stop_speaking()

        from core.voice_commands import match_ui_navigation
        nav = match_ui_navigation(text)
        if nav:
            page_idx = nav["page_index"]
            page_name = nav["page_name"]
            reply = f"Opening {page_name}, Boss."
            self.window.page_chat.append_user_message(text)
            self.window.navigate_to(page_idx)
            self.window.post_auric_response(reply)
            self.window.page_cmd.log_activity(f"Navigated to {page_name}", activity_type="info")
            if self.voice and getattr(self.config, "VOICE_ENABLED", True):
                self.voice.speak(reply)
            return

        self.window.page_cmd.set_voice_state("processing", transcript=text)
        self.window.page_chat.chat_widget.set_voice_state("processing")
        self.window.page_chat.chat_widget.add_user_message(text)
        self.window._handle_command(text)

    def toggle_voice(self):
        if not self.voice or not self.window:
            if self.window:
                self.window.set_voice_state("error")
                self.window.post_command_error("Voice input is unavailable. Check SpeechRecognition, microphone permissions, and the selected input device.")
            return
        try:
            if self._voice_state == "speaking":
                self.voice.stop_speaking()
                return
            self._voice_standby = False
            self._awaiting_wake = False
            listening = self.voice.toggle_listening(
                callback=lambda text: self.window.voice_text_received.emit(text),
                error_callback=self._on_stt_error,
                is_speaking_fn=lambda: self._voice_state == "speaking",
                clap_callback=lambda: self.window.voice_text_received.emit("__CLAP__"),
                awaiting_wake_fn=lambda: self._awaiting_wake,
            )
            state = "listening" if listening else "idle"
            self.window.set_voice_state(state)
            if not listening and not self.voice.get_status().get("mic_available"):
                self.window.set_voice_state("error")
                self.window.page_cmd.log_activity("Voice listening could not start", activity_type="error")
        except Exception as exc:
            logger.exception("Failed to toggle voice input")
            self.window.set_voice_state("error")
            self.window.post_command_error(f"Voice input error: {exc}")

    def _on_voice_state(self, state: str):
        if self.window:
            self.window.voice_state_changed.emit(state)
            if state == "listening" and self._voice_state != "listening":
                self.window.activity_event.emit("Voice listening started", "info")
            elif state == "speaking" and self._voice_state != "speaking":
                self.window.activity_event.emit("Voice started", "info")
            elif state == "idle" and self._voice_state in ("listening", "speaking"):
                self.window.activity_event.emit("Voice stopped", "info")
        self._voice_state = state

    def apply_settings(self, settings: dict):
        """Apply live voice and directory settings to existing services."""
        if self.voice:
            self.voice.set_tts_rate(int(settings.get("VOICE_RATE", 175)))
            self.voice.set_tts_volume(float(settings.get("VOICE_VOLUME", 0.9)))
            if settings.get("VOICE_ENABLED") and not self.voice.set_microphone_device(settings.get("VOICE_MIC_DEVICE")):
                self.window.set_voice_state("error")
            elif not settings.get("VOICE_ENABLED"):
                self.voice.stop_speaking()
                if self.voice.get_status().get("listening"):
                    self.voice.toggle_listening()
        if self.orchestrator:
            executor = self.orchestrator.executor
            if executor:
                import os
                executor._files.allowed_dirs = [os.path.normcase(os.path.realpath(path)) for path in settings.get("ALLOWED_DIRS", [])]
                executor._permissions._allowed = list(executor._files.allowed_dirs)
        logger.info("Live settings applied (voice enabled=%s, rate=%s WPM).", settings.get("VOICE_ENABLED"), settings.get("VOICE_RATE"))

    def _shutdown(self):
        """Stop microphone/audio work and drain command/database threads."""
        if self.voice:
            try:
                if self.voice.get_status().get("listening"):
                    self.voice.toggle_listening()
                self.voice.stop_speaking()
                if getattr(self.config, "VOICE_ENABLED", True):
                    from datetime import datetime
                    hour = datetime.now().hour
                    if hour >= 20 or hour < 5:
                        self.voice.speak_sync("Good Night, Boss.")
                self.voice.shutdown()
            except Exception:
                logger.exception("Voice cleanup failed")
        for thread in tuple(self._active_threads):
            if thread.isRunning():
                thread.quit()
                thread.wait(30000)
        try:
            from desktop.workers.database_worker import DatabaseWorker
            DatabaseWorker.wait_for_all()
        except Exception:
            logger.exception("Database worker cleanup failed")
        if self.database:
            self.database.close()
