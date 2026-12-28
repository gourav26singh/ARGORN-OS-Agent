"""
Tests for AURIC Desktop UI Modules and Theme Configuration.
"""

import sys
import unittest
from pathlib import Path

# Ensure root directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


class TestDesktopUITheme(unittest.TestCase):
    """Test UI theme constants and CSS generation."""

    def test_theme_constants(self):
        from desktop.styles import theme
        self.assertEqual(theme.BACKGROUND, '#0a0e1a')
        self.assertEqual(theme.SURFACE, '#0d1117')
        self.assertEqual(theme.CARD, '#1a1f2e')
        self.assertEqual(theme.ACCENT_CYAN, '#00d4ff')
        self.assertEqual(theme.ACCENT_BLUE, '#0066ff')
        self.assertEqual(theme.ACCENT_GREEN, '#00ff88')
        self.assertIn("QMainWindow", theme.DARK_THEME)
        self.assertIn("QPushButton", theme.DARK_THEME)
        self.assertIn("QProgressBar", theme.DARK_THEME)
        self.assertIn("QTableWidget", theme.DARK_THEME)

    def test_main_entrypoint(self):
        import main
        self.assertTrue(hasattr(main, "verify_python_version"))
        self.assertTrue(hasattr(main, "main"))
        self.assertIn("ARGORN", main.AURIC_BANNER)

    def test_voice_directives(self):
        from core.voice_commands import match_voice_directive
        self.assertTrue(
            match_voice_directive("wake-up ARGORN")["response"].startswith(("Good Morning, Boss!", "Good Afternoon, Boss!", "Good Evening, Boss!"))
        )
        self.assertTrue(
            match_voice_directive("hello")["response"].startswith(("Good Morning, Boss!", "Good Afternoon, Boss!", "Good Evening, Boss!"))
        )
        self.assertIn(
            "me apke ke hamesa ready hu boss",
            match_voice_directive("ARGORN jaago")["response"],
        )
        self.assertIn(
            "me apke ke hamesa ready hu boss",
            match_voice_directive("utho ARGORN")["response"],
        )
        self.assertEqual(
            match_voice_directive("stop")["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("stop ARGORN")["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("please stop talking now", speaking=True)["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("ruk jao")["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("rook jao")["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("ruk jao ARGRON")["response"],
            "ok boss i am waiting for your next command",
        )
        self.assertEqual(
            match_voice_directive("ARGORN", standby=True)["kind"],
            "wake",
        )

    def test_ui_navigation_and_content_detection(self):
        from core.voice_commands import match_ui_navigation, is_content_generation_request
        self.assertEqual(match_ui_navigation("open AI chat")["page_index"], 1)
        self.assertEqual(match_ui_navigation("open memory store")["page_index"], 4)
        self.assertEqual(match_ui_navigation("open task history")["page_index"], 3)
        self.assertEqual(match_ui_navigation("open agent skills")["page_index"], 2)
        self.assertEqual(match_ui_navigation("open activity logs")["page_index"], 5)
        self.assertEqual(match_ui_navigation("open settings")["page_index"], 6)
        self.assertEqual(match_ui_navigation("open command center")["page_index"], 0)
        self.assertIsNone(match_ui_navigation("open Chrome"))

        self.assertTrue(is_content_generation_request("write a poem about space"))
        self.assertTrue(is_content_generation_request("generate python code for sorting"))
        self.assertFalse(is_content_generation_request("check RAM"))
        self.assertFalse(is_content_generation_request("create a folder named test"))

    def test_youtube_play_and_chrome_website_routing(self):
        from core.orchestrator import Orchestrator
        orch = Orchestrator(persistence_enabled=False)

        c1 = orch._classify_intent("open YouTube and play the song Mere Rang Mein rangne wali")
        self.assertEqual(c1["intent"], "PLAY_YOUTUBE")
        p1 = orch.router.route(c1["intent"], "open YouTube and play the song Mere Rang Mein rangne wali", c1["confidence"])["plan"]
        self.assertEqual(p1["action"], "play_youtube")
        self.assertEqual(p1["params"]["query"], "Mere Rang Mein rangne wali")

        c2 = orch._classify_intent("youtube par tum hi ho chalao")
        self.assertEqual(c2["intent"], "PLAY_YOUTUBE")
        p2 = orch.router.route(c2["intent"], "youtube par tum hi ho chalao", c2["confidence"])["plan"]
        self.assertEqual(p2["params"]["query"], "tum hi ho")

        c3 = orch._classify_intent("chrome par jao aur github.com open karo")
        self.assertEqual(c3["intent"], "OPEN_WEBSITE")
        p3 = orch.router.route(c3["intent"], "chrome par jao aur github.com open karo", c3["confidence"])["plan"]
        self.assertEqual(p3["action"], "open_website")
        self.assertEqual(p3["params"]["url"], "github.com")
        self.assertEqual(p3["params"].get("browser"), "chrome")

    def test_fuzzy_correction_uwp_apps_and_self_learning(self):
        from core.fuzzy_corrector import normalize_voice_command
        from core.orchestrator import Orchestrator
        from operations.app_controller import AppController
        from memory.self_learning import SelfLearner
        import tempfile
        from pathlib import Path

        self.assertEqual(normalize_voice_command("open chat gpt in crome"), "open chatgpt in chrome")
        self.assertEqual(normalize_voice_command("open claude ai in chrome"), "open claude in chrome")
        self.assertEqual(normalize_voice_command("open instragm"), "open instagram")
        self.assertEqual(normalize_voice_command("ms store open karo"), "microsoft store open karo")

        orch = Orchestrator(persistence_enabled=False)

        # ChatGPT & Claude in Chrome
        c_gpt = orch._classify_intent(normalize_voice_command("open chat gpt in chrome"))
        self.assertEqual(c_gpt["intent"], "OPEN_WEBSITE")
        p_gpt = orch.router.route(c_gpt["intent"], normalize_voice_command("open chat gpt in chrome"), 1.0)["plan"]
        self.assertEqual(p_gpt["params"]["url"], "chatgpt.com")
        self.assertEqual(p_gpt["params"].get("browser"), "chrome")

        c_claude = orch._classify_intent(normalize_voice_command("open claude ai in chrome"))
        self.assertEqual(c_claude["intent"], "OPEN_WEBSITE")
        p_claude = orch.router.route(c_claude["intent"], normalize_voice_command("open claude ai in chrome"), 1.0)["plan"]
        self.assertEqual(p_claude["params"]["url"], "claude.ai")
        self.assertEqual(p_claude["params"].get("browser"), "chrome")

        # Installed UWP apps (MS Store, Instagram, WhatsApp)
        ac = AppController()
        self.assertIsNotNone(ac._resolve_app("ms store"))
        self.assertIsNotNone(ac._resolve_app("microsoft store"))
        self.assertIsNotNone(ac._resolve_app("instagram"))
        self.assertIsNotNone(ac._resolve_app("whatsapp"))

        # Closing an unrunning UWP app should say ARGORN/not running, never AURIC
        close_res = ac.close_app("instagram")
        self.assertNotIn("AURIC", close_res["message"])

        # Open any folder in VS Code (e.g. "open Data Analytics folder in vs code")
        norm_vsc = normalize_voice_command("open Data Analytics folder in vs code")
        c_vsc = orch._classify_intent(norm_vsc)
        self.assertEqual(c_vsc["intent"], "OPEN_FOLDER")
        p_vsc = orch.router.route(c_vsc["intent"], norm_vsc, 1.0)["plan"]
        self.assertEqual(p_vsc["action"], "open_folder")
        self.assertEqual(p_vsc["params"]["folder_path"], "Data Analytics")
        self.assertEqual(p_vsc["params"].get("open_with"), "vscode")

        # "open instagram" without browser -> OPEN_APP (since Instagram app is installed)
        c_ig = orch._classify_intent("open instagram")
        self.assertEqual(c_ig["intent"], "OPEN_APP")
        # "open instagram in chrome" -> OPEN_WEBSITE
        c_ig_web = orch._classify_intent("open instagram in chrome")
        self.assertEqual(c_ig_web["intent"], "OPEN_WEBSITE")

        # Self-learning loop
        with tempfile.TemporaryDirectory() as tmp:
            learner = SelfLearner(db_path=Path(tmp) / "learn.db")
            learner.record_outcome("open ms store", "OPEN_APP", "open_app", {"app_name": "microsoft store"}, True)
            learned = learner.lookup("open ms store")
            self.assertIsNotNone(learned)
            self.assertEqual(learned["action"], "open_app")
            self.assertEqual(learned["params"]["app_name"], "microsoft store")

    def test_time_based_greetings(self):
        from core.voice_commands import get_time_greeting, get_time_transition_message, get_unique_time_greeting
        from voice.speech_to_text import SpeechToText
        import struct
        from unittest.mock import Mock

        self.assertEqual(get_time_greeting(hour=9), "Good Morning")
        self.assertEqual(get_time_greeting(hour=14), "Good Afternoon")
        self.assertEqual(get_time_greeting(hour=18), "Good Evening")
        self.assertEqual(get_time_greeting(hour=22, closing=True), "Good Night")
        self.assertEqual(get_time_greeting(hour=1, closing=True), "Good Night")

        self.assertTrue(get_unique_time_greeting(hour=9).startswith("Good Morning, Boss!"))
        self.assertTrue(get_unique_time_greeting(hour=14).startswith("Good Afternoon, Boss!"))
        for night_hr in (20, 21, 22, 23):
            self.assertTrue(get_unique_time_greeting(hour=night_hr).startswith("Good Evening, Boss!"))

        # Verify clap impulse detection (including 1.2s+ padded audio & quieter mics)
        samples = [0] * 19200
        samples[6400] = 3500
        samples[6401] = -3100
        samples[6402] = 1800
        clap_audio = Mock(get_raw_data=Mock(return_value=struct.pack(f"<{len(samples)}h", *samples)))
        self.assertTrue(SpeechToText._is_clap_audio(clap_audio))

        hum = [300] * 3200
        hum_audio = Mock(get_raw_data=Mock(return_value=struct.pack(f"<{len(hum)}h", *hum)))
        self.assertFalse(SpeechToText._is_clap_audio(hum_audio))

        self.assertEqual(get_time_transition_message(hour=9)[0], "morning")
        self.assertEqual(get_time_transition_message(hour=14)[0], "afternoon")
        self.assertEqual(get_time_transition_message(hour=18)[0], "evening")
        self.assertEqual(get_time_transition_message(hour=22)[0], "night")

    def test_echo_filter_and_barge_in(self):
        from desktop.app import AURICApp
        from unittest.mock import Mock

        app = AURICApp.__new__(AURICApp)
        app._last_spoken_text = "CPU Load is 15 percent across 4 cores and processor is running cool and steady."
        app._voice_state = "speaking"
        app._voice_standby = False
        app._awaiting_wake = False
        app.voice = Mock()
        app.window = Mock()
        app.config = Mock(VOICE_ENABLED=True)

        # Speaker echo should be ignored
        self.assertTrue(app._is_tts_echo("processor is running cool and steady"))
        app.on_voice_text("processor is running cool and steady")
        app.window._handle_command.assert_not_called()

        # New command while speaking should barge-in: stop speaking + execute immediately
        self.assertFalse(app._is_tts_echo("open chrome"))
        app.on_voice_text("open chrome")
        app.voice.stop_speaking.assert_called_once()
        app.window._handle_command.assert_called_once_with("open chrome")


if __name__ == "__main__":
    unittest.main()
