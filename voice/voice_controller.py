"""
voice/voice_controller.py
Coordinates TTS (TextToSpeech) and STT (SpeechToText) for AURIC.

Provides a single entry-point that the rest of the application uses so
that callers never have to interact with TTS/STT modules directly.
"""

import logging
from typing import Callable

from voice.text_to_speech import TextToSpeech
from voice.speech_to_text import SpeechToText

logger = logging.getLogger(__name__)


class VoiceController:
    """High-level coordinator for voice input/output."""

    def __init__(self) -> None:
        logger.info("VoiceController: initialising…")
        self._tts = TextToSpeech()
        self._stt = SpeechToText()
        self._listening: bool = False
        self.state_callback = None
        logger.info("VoiceController ready. Status: %s", self.get_status())

    # ------------------------------------------------------------------
    # Output
    # ------------------------------------------------------------------

    def speak(self, text: str) -> bool:
        """
        Speak *text* asynchronously so the UI stays responsive.
        Returns False and logs the initialization error if TTS is unavailable.
        """
        if not text:
            return False
        if self._tts.is_available():
            if self.state_callback:
                self.state_callback("speaking")
            self._tts.speak_async(text, on_finished=lambda: self.state_callback and self.state_callback("idle"))
            return True
        else:
            logger.warning("Voice output is unavailable: %s", self._tts.get_error() or "no speech engine is ready")
            return False

    def speak_sync(self, text: str) -> None:
        """Speak *text* synchronously (useful for shutdown messages)."""
        if text and self._tts.is_available():
            self._tts.speak(text)

    def stop_speaking(self) -> None:
        """Stop any in-progress speech."""
        self._tts.stop()
        if self.state_callback:
            self.state_callback("idle")

    def shutdown(self) -> None:
        """Release the speech engine worker during application shutdown."""
        self._tts.shutdown()
        self._stt.stop_listening()

    # ------------------------------------------------------------------
    # Input
    # ------------------------------------------------------------------

    def listen(self, timeout: int = 5) -> str:
        """
        Listen for one utterance and return transcribed text.
        Returns an empty string when STT/microphone is unavailable.
        """
        return self._stt.listen_once(timeout=timeout)

    def toggle_listening(
        self,
        callback: Callable[[str], None] | None = None,
        error_callback: Callable[[str], None] | None = None,
        is_speaking_fn: Callable[[], bool] | None = None,
        clap_callback: Callable[[], None] | None = None,
        awaiting_wake_fn: Callable[[], bool] | None = None,
    ) -> bool:
        """
        Start or stop continuous background listening.

        When starting, *callback* is called with the transcribed text of
        each recognised utterance.  If *callback* is None a default no-op
        logger is used.

        Returns the new listening state (True = now listening).
        """
        if self._listening:
            self._stt.stop_listening()
            self._listening = False
            logger.info("VoiceController: background listening stopped.")
            if self.state_callback:
                self.state_callback("idle")
        else:
            if not self._stt.is_available():
                logger.warning("VoiceController: cannot start listening — SpeechRecognition unavailable.")
                return False
            _cb = callback if callback is not None else self._default_callback
            def _on_mic_state(available: bool) -> None:
                if self.state_callback and self._listening:
                    self.state_callback("listening" if available else "error")

            self._stt.listen_background(
                _cb,
                mic_state_callback=_on_mic_state,
                error_callback=error_callback,
                is_speaking_fn=is_speaking_fn,
                clap_callback=clap_callback,
                awaiting_wake_fn=awaiting_wake_fn,
            )
            if not self._stt.is_listening():
                return False
            self._listening = True
            logger.info("VoiceController: background listening started.")
            if self.state_callback:
                self.state_callback("listening" if self._stt.is_microphone_available() else "error")
        return self._listening

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def get_status(self) -> dict:
        """Return a status dict summarising TTS/STT availability."""
        return {
            "tts_available": self._tts.is_available(),
            "stt_available": self._stt.is_available(),
            "mic_available": self._stt.is_microphone_available(),
            "listening":     self._listening,
            "voices":        self._tts.get_voices(),
            "tts_error":     self._tts.get_error(),
        }

    # ------------------------------------------------------------------
    # Convenience helpers
    # ------------------------------------------------------------------

    def set_tts_rate(self, rate: int) -> None:
        self._tts.set_rate(rate)

    def set_tts_volume(self, volume: float) -> None:
        self._tts.set_volume(volume)

    def set_microphone_device(self, device_index: int | None) -> bool:
        available = self._stt.set_device_index(device_index)
        self._listening = self._stt.is_listening()
        return available

    def get_voices(self) -> list:
        return self._tts.get_voices()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    @staticmethod
    def _default_callback(text: str) -> None:
        logger.info("VoiceController [heard]: %s", text)
