"""Windows SAPI text-to-speech with a dedicated COM-owning worker thread."""

from __future__ import annotations

import gc
import logging
import queue
import threading
from collections import deque
from typing import Callable

logger = logging.getLogger(__name__)

try:
    from config import config
    _DEFAULT_RATE = int(config.VOICE_RATE)
    _DEFAULT_VOLUME = float(config.VOICE_VOLUME)
except Exception:
    _DEFAULT_RATE = 175
    _DEFAULT_VOLUME = 0.9


class TextToSpeech:
    """Owns a selected Windows SAPI voice and all COM calls on one thread."""

    _SVS_FLAGS_ASYNC = 1
    _SVS_PURGE_BEFORE_SPEAK = 2

    def __init__(self, rate: int = _DEFAULT_RATE, volume: float = _DEFAULT_VOLUME) -> None:
        self.available = False
        self.last_error: str | None = None
        self._rate = int(rate)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._voices: list[str] = []
        self._commands: queue.Queue = queue.Queue()
        self._ready = threading.Event()
        self._stop_event = threading.Event()
        self._closed = False
        self._thread = threading.Thread(target=self._engine_loop, name="AURIC-TTS", daemon=True)
        self._thread.start()
        if not self._ready.wait(8):
            self.last_error = "Windows speech engine initialization timed out."
            logger.error(self.last_error)

    def _engine_loop(self) -> None:
        pythoncom = None
        engine = None
        voices = None
        selected_voice = None
        speech_queue: deque[tuple[str, Callable[[], None] | None]] = deque()
        active_callback = None
        speaking = False

        def finish(callback) -> None:
            if callback:
                try:
                    callback()
                except Exception:
                    logger.exception("TextToSpeech completion callback failed.")

        def cancel_pending() -> None:
            nonlocal active_callback, speaking
            if speaking:
                try:
                    # Skip remaining sentences and purge SAPI queue immediately
                    engine.Skip("Sentence", 10000)
                except Exception:
                    pass
                try:
                    # Purge current and queued SAPI requests before an empty
                    # asynchronous request. SAPI's async queue stays responsive.
                    engine.Speak("", self._SVS_FLAGS_ASYNC | self._SVS_PURGE_BEFORE_SPEAK)
                except Exception:
                    logger.debug("TextToSpeech could not purge the active speech request.", exc_info=True)
            speaking = False
            finish(active_callback)
            active_callback = None
            while speech_queue:
                _, callback = speech_queue.popleft()
                finish(callback)

        try:
            import pythoncom as _pythoncom
            import win32com.client

            pythoncom = _pythoncom
            pythoncom.CoInitialize()
            engine = win32com.client.Dispatch("SAPI.SpVoice")
            voices = engine.GetVoices()
            voice_count = int(voices.Count)
            if voice_count < 1:
                raise RuntimeError("Windows has no installed SAPI desktop voices.")

            # pyttsx3 fails on systems whose SAPI default voice token is unset,
            # even when usable desktop voices are installed. Select one explicitly.
            selected_voice = voices.Item(0)
            engine.Voice = selected_voice
            self._voices = [str(voices.Item(index).GetDescription()) for index in range(voice_count)]
            engine.Rate = self._sapi_rate(self._rate)
            engine.Volume = round(self._volume * 100)
            self.available = True
            logger.info("TextToSpeech initialized with Windows voice: %s", self._voices[0])
        except Exception as exc:
            self.last_error = self._describe_initialization_error(exc)
            logger.error("TextToSpeech engine initialization failed: %s", self.last_error)
        finally:
            self._ready.set()

        if not self.available or engine is None:
            selected_voice = None
            voices = None
            engine = None
            gc.collect()
            if pythoncom:
                try:
                    pythoncom.CoUninitialize()
                except Exception:
                    pass
            return

        try:
            while True:
                if self._stop_event.is_set():
                    self._stop_event.clear()
                    cancel_pending()

                if not speaking and speech_queue:
                    text, active_callback = speech_queue.popleft()
                    try:
                        engine.Speak(text, self._SVS_FLAGS_ASYNC)
                        speaking = True
                    except Exception as exc:
                        self._mark_playback_failed(exc)
                        finish(active_callback)
                        active_callback = None

                try:
                    command, value, callback = self._commands.get(timeout=0.02)
                except queue.Empty:
                    command = None
                    value = callback = None

                if command == "close":
                    cancel_pending()
                    break
                if command == "speak" and value:
                    speech_queue.append((value, callback))
                elif command == "stop":
                    cancel_pending()
                elif command == "rate":
                    try:
                        engine.Rate = self._sapi_rate(value)
                    except Exception as exc:
                        self._mark_playback_failed(exc)
                elif command == "volume":
                    try:
                        engine.Volume = round(value * 100)
                    except Exception as exc:
                        self._mark_playback_failed(exc)

                if speaking:
                    try:
                        if bool(engine.WaitUntilDone(20)):
                            speaking = False
                            finish(active_callback)
                            active_callback = None
                    except Exception as exc:
                        self._mark_playback_failed(exc)
                        speaking = False
                        finish(active_callback)
                        active_callback = None
                        while speech_queue:
                            _, pending_callback = speech_queue.popleft()
                            finish(pending_callback)
        finally:
            cancel_pending()
            try:
                engine = None
                selected_voice = None
                voices = None
                gc.collect()
            finally:
                self.available = False
                if pythoncom:
                    try:
                        pythoncom.CoUninitialize()
                    except Exception:
                        pass

    @staticmethod
    def _sapi_rate(words_per_minute: int) -> int:
        """Map the existing words-per-minute setting to SAPI's -10..10 scale."""
        return max(-10, min(10, round((int(words_per_minute) - 175) / 15)))

    def _mark_playback_failed(self, exc: Exception) -> None:
        self.available = False
        self.last_error = self._describe_initialization_error(exc)
        logger.error("TextToSpeech playback failed: %s", self.last_error)

    def speak(self, text: str) -> None:
        """Queue speech and wait for completion (for synchronous callers)."""
        if not self.is_available() or not text:
            return
        done = threading.Event()
        self.speak_async(text, on_finished=done.set)
        done.wait(timeout=max(20.0, len(text) / 8.0))

    def speak_async(self, text: str, on_finished=None) -> None:
        """Queue speech without blocking the UI thread."""
        if self.is_available() and text and not self._closed:
            self._stop_event.clear()
            self._commands.put(("speak", text, on_finished))

    def set_rate(self, rate: int) -> None:
        self._rate = int(rate)
        if self.is_available():
            self._commands.put(("rate", self._rate, None))

    def set_volume(self, volume: float) -> None:
        self._volume = max(0.0, min(1.0, float(volume)))
        if self.is_available():
            self._commands.put(("volume", self._volume, None))

    def get_voices(self) -> list[str]:
        return list(self._voices)

    def get_error(self) -> str | None:
        return self.last_error

    @staticmethod
    def _describe_initialization_error(exc: Exception) -> str:
        """Return an actionable, non-sensitive explanation for Windows SAPI errors."""
        candidates = [getattr(exc, "hresult", None)]

        def collect_hresult(value):
            if isinstance(value, int) and (value & 0xFFFFFFFF) >= 0x80000000:
                candidates.append(value)
            elif isinstance(value, (tuple, list)):
                for item in value:
                    collect_hresult(item)

        collect_hresult(getattr(exc, "args", ()))
        for hresult in candidates:
            if hresult is not None and (hresult & 0xFFFFFFFF) in {0x80045040, 0x8004503A}:
                code = hresult & 0xFFFFFFFF
                detail = "Windows SAPI rejected a speech registry entry"
                if code == 0x8004503A:
                    detail = "Windows SAPI could not find the requested voice or speech setting"
                return f"{detail} (SAPI error 0x{code:08X})."
        return f"Windows speech could not initialize ({type(exc).__name__})."

    def is_available(self) -> bool:
        return self.available and self._thread.is_alive()

    def stop(self) -> None:
        if self.is_available():
            self._stop_event.set()
            # Drain any queued speak commands so stop takes effect immediately
            drained = []
            while True:
                try:
                    cmd = self._commands.get_nowait()
                    if cmd[0] != "speak":
                        drained.append(cmd)
                except queue.Empty:
                    break
            for cmd in drained:
                self._commands.put(cmd)
            self._commands.put(("stop", None, None))

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._thread.is_alive():
            self._commands.put(("close", None, None))
            self._thread.join(timeout=2.0)
