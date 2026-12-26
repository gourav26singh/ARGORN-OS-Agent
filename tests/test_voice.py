import unittest
from voice.text_to_speech import TextToSpeech
from voice.speech_to_text import SpeechToText
from voice.voice_controller import VoiceController


class TestVoiceSystem(unittest.TestCase):
    def test_text_to_speech_graceful_degradation(self):
        tts = TextToSpeech()
        self.assertIsInstance(tts.is_available(), bool)
        self.assertIsInstance(tts.get_voices(), list)
        tts.speak("")
        tts.speak_async("")
        tts.stop()

    def test_speech_to_text_graceful_degradation(self):
        stt = SpeechToText()
        self.assertIsInstance(stt.is_available(), bool)
        self.assertIsInstance(stt.is_microphone_available(), bool)
        res = stt.listen_once(timeout=1)
        self.assertEqual(res, "")
        stt.stop_listening()

    def test_voice_controller_integration(self):
        vc = VoiceController()
        status = vc.get_status()
        self.assertIsInstance(status, dict)
        self.assertIn("tts_available", status)
        self.assertIn("stt_available", status)
        self.assertIn("mic_available", status)
        self.assertIn("listening", status)
        self.assertIn("voices", status)

        vc.speak("Test voice message")
        vc.stop_speaking()
        self.assertEqual(vc.listen(timeout=1), "")


if __name__ == "__main__":
    unittest.main()
