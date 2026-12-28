"""
voice/speech_to_text.py
Speech-to-Text using the SpeechRecognition library with hot-swap resilience.

Recognition strategy (tried in order):
  1. Google Web Speech API — free, requires internet, no API key for basic use
  2. CMU Sphinx (pocketsphinx) — offline fallback if installed
  3. Graceful degradation — if neither works, is_available() returns False

Handles microphone connect/disconnect (e.g. plugging/unplugging earphones)
without crashing on PyAudio OSError (-9999 / -9988).
"""

import logging
import math
import struct
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class SpeechToText:
    """Speech-to-text front-end backed by SpeechRecognition."""

    def __init__(self) -> None:
        self.available: bool = False
        self._mic_available: bool = False
        self._recognizer = None
        self._listening: bool = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable[[str], None]] = None
        self._state_callback: Optional[Callable[[bool], None]] = None
        self._error_callback: Optional[Callable[[str], None]] = None
        self._is_speaking_fn: Optional[Callable[[], bool]] = None
        self._clap_callback: Optional[Callable[[], None]] = None
        self._awaiting_wake_fn: Optional[Callable[[], bool]] = None
        self._last_error_notice_at: float = 0.0

        try:
            import config
            self.device_index = config.VOICE_MIC_DEVICE
        except Exception:
            self.device_index = None

        try:
            import speech_recognition as sr  # type: ignore
            self._sr = sr
            self._recognizer = sr.Recognizer()
            # Keep dynamic threshold off after calibration so speaker output
            # does not raise threshold and block "stop" / "ruk jao".
            self._recognizer.dynamic_energy_threshold = False
            self._recognizer.energy_threshold = 200
            self._recognizer.pause_threshold = 0.9
            self._recognizer.non_speaking_duration = 0.5
            self.available = True
            logger.info("SpeechToText: SpeechRecognition library loaded.")
        except ImportError:
            logger.error(
                "SpeechToText: 'SpeechRecognition' not installed — STT disabled. "
                "Install with: pip install SpeechRecognition"
            )
            return

        try:
            import pyaudio  # type: ignore  # noqa: F401
            self._mic_available = self._probe_microphone()
            if self._mic_available:
                logger.info("SpeechToText: microphone available (device_index=%s).", self.device_index)
            else:
                logger.warning("SpeechToText: no active microphone endpoint found — waiting for mic.")
        except ImportError:
            logger.warning(
                "SpeechToText: PyAudio not installed — microphone unavailable."
            )
        except Exception as exc:
            logger.warning("SpeechToText: microphone check failed (%s) — mic disabled.", exc)

    def _can_open_and_read(self, device_index: int | None) -> bool:
        """Verify a microphone device can both open and read audio frames."""
        try:
            mic = self._sr.Microphone(device_index=device_index)
            with mic as source:
                if source.stream is not None:
                    source.stream.read(source.CHUNK)
            return True
        except Exception:
            return False

    def _probe_microphone(self) -> bool:
        """
        Find a working microphone endpoint (works with default mic, built-in
        mic, or connected earphones). Returns True if a live stream works.
        """
        candidates: list[int | None] = (
            [self.device_index] if self.device_index is not None else [None]
        )
        # Also probe MME/DirectSound default aliases if None fails
        if self.device_index is None:
            try:
                import pyaudio
                p = pyaudio.PyAudio()
                try:
                    for i in range(p.get_device_count()):
                        info = p.get_device_info_by_index(i)
                        if info.get("maxInputChannels", 0) > 0:
                            api_name = p.get_host_api_info_by_index(info["hostApi"])["name"]
                            if "WDM-KS" not in api_name and i not in candidates:
                                candidates.append(i)
                finally:
                    p.terminate()
            except Exception:
                pass

        for idx in candidates:
            if self._can_open_and_read(idx):
                self.device_index = idx
                return True
        return False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def listen_once(self, timeout: int = 5) -> str:
        """Listen for one utterance and return transcribed text."""
        if not self.available:
            return ""
        if not self._mic_available:
            self._mic_available = self._probe_microphone()
        if not self._mic_available:
            return ""
        try:
            with self._sr.Microphone(device_index=self.device_index) as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                logger.debug("STT: listening (timeout=%ss)…", timeout)
                audio = self._recognizer.listen(source, timeout=timeout)
            return self._recognise(audio)
        except self._sr.WaitTimeoutError:
            logger.debug("STT: listen_once timed out.")
            return ""
        except OSError as exc:
            logger.warning("STT.listen_once audio device error (%s) — marking mic disconnected.", exc)
            self._mic_available = False
            return ""
        except Exception as exc:
            logger.error("STT.listen_once error: %s", exc)
            return ""

    def listen_background(
        self,
        callback: Callable[[str], None],
        mic_state_callback: Optional[Callable[[bool], None]] = None,
        error_callback: Optional[Callable[[str], None]] = None,
        is_speaking_fn: Optional[Callable[[], bool]] = None,
        clap_callback: Optional[Callable[[], None]] = None,
        awaiting_wake_fn: Optional[Callable[[], bool]] = None,
    ) -> None:
        """
        Start resilient background listening.
        Automatically recovers if earphones/mics are plugged or unplugged.
        """
        if not self.available:
            logger.warning("STT.listen_background: SpeechRecognition not available.")
            return
        if self._listening:
            return

        self._callback = callback
        self._state_callback = mic_state_callback
        self._error_callback = error_callback
        self._is_speaking_fn = is_speaking_fn
        self._clap_callback = clap_callback
        self._awaiting_wake_fn = awaiting_wake_fn
        self._stop_event.clear()
        self._listening = True
        self._thread = threading.Thread(
            target=self._listen_loop,
            name="ARGORN-STT",
            daemon=True,
        )
        self._thread.start()
        logger.info("STT: resilient background listening started.")

    def _listen_loop(self) -> None:
        """Resilient capture loop that survives audio endpoint disconnect/hot-swap."""
        while not self._stop_event.is_set():
            if not self._mic_available:
                found = self._probe_microphone()
                if found != self._mic_available:
                    self._mic_available = found
                    if self._state_callback:
                        try:
                            self._state_callback(found)
                        except Exception:
                            pass
                if not self._mic_available:
                    self._stop_event.wait(2.0)
                    continue

            try:
                mic = self._sr.Microphone(device_index=self.device_index)
                with mic as source:
                    self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    if self._recognizer.energy_threshold > 250:
                        self._recognizer.energy_threshold = 250

                    while not self._stop_event.is_set():
                        awaiting_wake = bool(self._awaiting_wake_fn and self._awaiting_wake_fn())
                        if awaiting_wake and self._clap_callback and source.stream is not None:
                            if self._listen_wake_or_clap(source):
                                continue
                            break

                        speaking_now = bool(self._is_speaking_fn and self._is_speaking_fn())
                        self._recognizer.phrase_threshold = 0.3
                        self._recognizer.pause_threshold = 0.45 if speaking_now else 0.65
                        self._recognizer.non_speaking_duration = 0.25 if speaking_now else 0.4
                        limit = 3.0 if speaking_now else 9.0
                        try:
                            audio = self._recognizer.listen(
                                source,
                                timeout=1.0,
                                phrase_time_limit=limit,
                            )
                        except self._sr.WaitTimeoutError:
                            continue

                        threading.Thread(
                            target=self._process_audio,
                            args=(audio,),
                            daemon=True,
                        ).start()
            except OSError as exc:
                logger.warning("STT: microphone disconnected or host error (%s); waiting to reconnect.", exc)
                self._mic_available = False
                if self._state_callback:
                    try:
                        self._state_callback(False)
                    except Exception:
                        pass
                self._stop_event.wait(1.5)
            except Exception as exc:
                logger.warning("STT: listener error (%s); retrying.", exc)
                self._stop_event.wait(1.5)

    def _listen_wake_or_clap(self, source) -> bool:
        """
        Monitor raw 23ms audio chunks while awaiting wake-up so a 10-30ms clap
        is detected immediately without being discarded by SpeechRecognition's
        phrase_threshold, while also capturing spoken wake-words ("hello", "wake up").
        """
        from collections import deque
        chunk_secs = float(source.CHUNK) / float(source.SAMPLE_RATE or 44100)
        pre_roll: deque[bytes] = deque(maxlen=max(4, int(0.35 / chunk_secs)))
        threshold = max(120.0, float(self._recognizer.energy_threshold))

        while (
            not self._stop_event.is_set()
            and self._awaiting_wake_fn
            and self._awaiting_wake_fn()
        ):
            buf = source.stream.read(source.CHUNK)
            if not buf:
                return False
            n = len(buf) // 2
            if n <= 0:
                continue
            samples = struct.unpack(f"<{n}h", buf)
            peak = max(abs(s) for s in samples)
            rms = math.sqrt(sum(s * s for s in samples) / n)
            crest = peak / max(1.0, rms)

            # Sharp percussive clap detection (high peak + high crest factor)
            if peak >= 3200 and crest >= 3.2:
                logger.info("STT: clap impulse detected (peak=%d, rms=%.1f, crest=%.2f).", peak, rms, crest)
                try:
                    self._clap_callback()
                except Exception as exc:
                    logger.error("STT clap callback error: %s", exc)
                # Brief cooldown so echo of the clap doesn't re-trigger
                self._stop_event.wait(0.4)
                return True

            # Sustained speech ("hello", "wake up", etc.)
            if rms > threshold:
                frames = list(pre_roll) + [buf]
                silence_chunks = 0
                max_silence = max(5, int(0.65 / chunk_secs))
                max_chunks = int(5.0 / chunk_secs)
                while not self._stop_event.is_set() and len(frames) < max_chunks:
                    nxt = source.stream.read(source.CHUNK)
                    if not nxt:
                        break
                    frames.append(nxt)
                    ns = len(nxt) // 2
                    s_nxt = struct.unpack(f"<{ns}h", nxt)
                    n_peak = max(abs(s) for s in s_nxt)
                    n_rms = math.sqrt(sum(s * s for s in s_nxt) / ns)
                    if n_peak >= 3200 and (n_peak / max(1.0, n_rms)) >= 3.4 and len(frames) <= int(0.45 / chunk_secs) + len(pre_roll):
                        logger.info("STT: clap impulse detected (peak=%d, crest=%.2f).", n_peak, n_peak / max(1.0, n_rms))
                        self._clap_callback()
                        return True
                    if n_rms <= threshold:
                        silence_chunks += 1
                        if silence_chunks >= max_silence:
                            break
                    else:
                        silence_chunks = 0
                audio = self._sr.AudioData(b"".join(frames), source.SAMPLE_RATE, source.SAMPLE_WIDTH)
                threading.Thread(target=self._process_audio, args=(audio,), daemon=True).start()
                return True

            pre_roll.append(buf)
        return True

    @staticmethod
    def _is_clap_audio(audio) -> bool:
        """
        Detect a sharp percussive clap impulse even when SpeechRecognition pads
        leading/trailing silence (0.4s + 0.65s) around the sound.
        """
        try:
            raw = audio.get_raw_data(convert_rate=16000, convert_width=2)
            n_samples = len(raw) // 2
            if n_samples < 640 or n_samples > 40000:  # up to 2.5s padded
                return False
            samples = struct.unpack(f"<{n_samples}h", raw)
            peak = max(abs(s) for s in samples)
            if peak < 2200:
                return False
            rms = math.sqrt(sum(s * s for s in samples) / n_samples)
            if rms <= 0:
                return False
            crest = peak / rms
            # Count active burst samples above 15% of peak (claps are brief transients)
            thresh = peak * 0.15
            active_samples = sum(1 for s in samples if abs(s) > thresh)
            logger.info(
                "STT clap check: n=%d peak=%d rms=%.1f crest=%.2f active=%d",
                n_samples, peak, rms, crest, active_samples,
            )
            return crest >= 3.5 and active_samples <= 4000
        except Exception:
            return False

    def _process_audio(self, audio) -> None:
        if (
            self._clap_callback
            and (self._awaiting_wake_fn is None or self._awaiting_wake_fn())
            and self._is_clap_audio(audio)
        ):
            logger.info("STT: clap impulse detected.")
            try:
                self._clap_callback()
            except Exception as exc:
                logger.error("STT clap callback error: %s", exc)
            return

        text = self._recognise(audio)
        if text and self._callback and not self._stop_event.is_set():
            try:
                self._callback(text)
            except Exception as exc:
                logger.error("STT background callback error: %s", exc)

    def stop_listening(self) -> None:
        """Stop background listening."""
        if self._listening:
            self._stop_event.set()
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=2.5)
            self._listening = False
            logger.info("STT: background listening stopped.")

    def is_available(self) -> bool:
        """Return True if SpeechRecognition was imported successfully."""
        return self.available

    def is_microphone_available(self) -> bool:
        """Return True if PyAudio and a working microphone are accessible."""
        return self._mic_available

    def is_listening(self) -> bool:
        return self._listening

    @staticmethod
    def list_microphones() -> list[tuple[int, str]]:
        """Return available Windows microphone device indexes and names."""
        try:
            import speech_recognition as sr
            return list(enumerate(sr.Microphone.list_microphone_names()))
        except Exception as exc:
            logger.warning("Could not enumerate microphone devices (%s).", type(exc).__name__)
            return []

    def set_device_index(self, device_index: int | None) -> bool:
        """Select an input device and verify that it can be opened."""
        was_listening = self._listening
        if was_listening:
            self.stop_listening()
        self.device_index = device_index
        self._mic_available = self._can_open_and_read(device_index)
        if was_listening and self._callback:
            self.listen_background(self._callback, self._state_callback)
        return self._mic_available

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _recognise(self, audio) -> str:
        """Try recognition engines in order; return text or empty string."""
        for lang in ("en-IN", "en-US"):
            try:
                text = self._recognizer.recognize_google(audio, language=lang)
                logger.info("STT (Google/%s): %r", lang, text)
                return text
            except self._sr.UnknownValueError:
                logger.debug("STT (Google/%s): could not understand audio.", lang)
                return ""
            except self._sr.RequestError as exc:
                logger.warning("STT (Google/%s) request failed (%s); trying fallback…", lang, exc)
                break

        try:
            text = self._recognizer.recognize_sphinx(audio)
            logger.debug("STT (Sphinx): %r", text)
            return text
        except self._sr.UnknownValueError:
            logger.debug("STT (Sphinx): could not understand audio.")
            return ""
        except (self._sr.RequestError, AttributeError) as exc:
            logger.warning("STT (Sphinx) unavailable: %s", exc)

        logger.error("STT: all recognition engines failed.")
        now = time.monotonic()
        if self._error_callback and (now - self._last_error_notice_at) > 30.0:
            self._last_error_notice_at = now
            try:
                self._error_callback("Speech recognition failed. Please check your internet or repeat.")
            except Exception:
                pass
        return ""
