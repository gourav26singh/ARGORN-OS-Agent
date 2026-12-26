"""
AURIC Settings Page
Configuration UI for AI providers, API keys, thresholds, voice settings,
and system directory permissions.
"""

import logging
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox,
    QSlider, QCheckBox, QPushButton, QGroupBox, QScrollArea, QMessageBox, QFrame
)
from PySide6.QtCore import Qt, Signal

logger = logging.getLogger("AURIC.Settings")

class SettingsPage(QWidget):
    settings_saved = Signal(dict)

    """
    AURIC Settings page allowing user to configure AI keys, engine parameters,
    and voice toggles.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.load_settings()

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # Header
        header = QHBoxLayout()
        title = QLabel("SYSTEM CONFIGURATION")
        title.setObjectName("sectionHeader")
        header.addWidget(title)
        header.addStretch()

        self.save_btn = QPushButton("Save Settings")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self.save_settings)
        header.addWidget(self.save_btn)
        main_layout.addLayout(header)

        # Scroll area for setting sections
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: transparent; border: none;")

        container = QWidget()
        container.setStyleSheet("background: transparent;")
        c_layout = QVBoxLayout(container)
        c_layout.setSpacing(16)

        # ── Group 1: AI Provider Settings ────────────────────────────
        ai_group = QGroupBox("AI PROVIDER CONFIGURATION")
        ai_layout = QVBoxLayout(ai_group)
        ai_layout.setSpacing(10)

        # Provider Selector
        row_prov = QHBoxLayout()
        lbl_prov = QLabel("Primary AI Provider:")
        lbl_prov.setFixedWidth(160)
        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["groq", "gemini"])
        row_prov.addWidget(lbl_prov)
        row_prov.addWidget(self.provider_combo)
        row_prov.addStretch()
        ai_layout.addLayout(row_prov)

        # Fallback Provider
        row_fall = QHBoxLayout()
        lbl_fall = QLabel("Fallback Provider:")
        lbl_fall.setFixedWidth(160)
        self.fallback_combo = QComboBox()
        self.fallback_combo.addItems(["gemini", "groq", "none"])
        row_fall.addWidget(lbl_fall)
        row_fall.addWidget(self.fallback_combo)
        row_fall.addStretch()
        ai_layout.addLayout(row_fall)

        # Groq API Key
        row_groq = QHBoxLayout()
        lbl_groq = QLabel("Groq API Key:")
        lbl_groq.setFixedWidth(160)
        self.groq_key_input = QLineEdit()
        self.groq_key_input.setEchoMode(QLineEdit.Password)
        self.groq_key_input.setPlaceholderText("gsk_...")
        row_groq.addWidget(lbl_groq)
        row_groq.addWidget(self.groq_key_input)
        ai_layout.addLayout(row_groq)

        # Gemini API Key
        row_gem = QHBoxLayout()
        lbl_gem = QLabel("Gemini API Key:")
        lbl_gem.setFixedWidth(160)
        self.gemini_key_input = QLineEdit()
        self.gemini_key_input.setEchoMode(QLineEdit.Password)
        self.gemini_key_input.setPlaceholderText("AIzaSy...")
        row_gem.addWidget(lbl_gem)
        row_gem.addWidget(self.gemini_key_input)
        ai_layout.addLayout(row_gem)

        c_layout.addWidget(ai_group)

        # ── Group 2: Neural Engine Parameters ────────────────────────
        engine_group = QGroupBox("NEURAL & REASONING ENGINE")
        engine_layout = QVBoxLayout(engine_group)
        engine_layout.setSpacing(10)

        row_thresh = QHBoxLayout()
        lbl_thresh = QLabel("Confidence Threshold:")
        lbl_thresh.setFixedWidth(160)
        self.thresh_label = QLabel("0.65")
        self.thresh_label.setFixedWidth(40)
        self.thresh_slider = QSlider(Qt.Horizontal)
        self.thresh_slider.setRange(40, 95)
        self.thresh_slider.setValue(65)
        self.thresh_slider.valueChanged.connect(
            lambda v: self.thresh_label.setText(f"{v / 100.0:.2f}")
        )
        row_thresh.addWidget(lbl_thresh)
        row_thresh.addWidget(self.thresh_slider)
        row_thresh.addWidget(self.thresh_label)
        engine_layout.addLayout(row_thresh)

        c_layout.addWidget(engine_group)

        # ── Group 3: Voice Feedback Settings ─────────────────────────
        voice_group = QGroupBox("VOICE CONTROLLER")
        voice_layout = QVBoxLayout(voice_group)
        voice_layout.setSpacing(10)

        self.voice_enabled_chk = QCheckBox("Enable Voice Feedback (TTS)")
        self.voice_enabled_chk.setChecked(True)
        voice_layout.addWidget(self.voice_enabled_chk)

        mic_row = QHBoxLayout()
        mic_lbl = QLabel("Microphone:")
        mic_lbl.setFixedWidth(160)
        self.microphone_combo = QComboBox()
        self.microphone_combo.addItem("System default", None)
        try:
            from voice.speech_to_text import SpeechToText
            for device_index, device_name in SpeechToText.list_microphones():
                self.microphone_combo.addItem(device_name, device_index)
        except Exception:
            logger.exception("Could not list microphone devices")
        mic_row.addWidget(mic_lbl)
        mic_row.addWidget(self.microphone_combo)
        voice_layout.addLayout(mic_row)

        row_rate = QHBoxLayout()
        lbl_rate = QLabel("Speech Rate:")
        lbl_rate.setFixedWidth(160)
        self.rate_label = QLabel("175 WPM")
        self.rate_label.setFixedWidth(60)
        self.rate_slider = QSlider(Qt.Horizontal)
        self.rate_slider.setRange(100, 250)
        self.rate_slider.setValue(175)
        self.rate_slider.valueChanged.connect(
            lambda v: self.rate_label.setText(f"{v} WPM")
        )
        row_rate.addWidget(lbl_rate)
        row_rate.addWidget(self.rate_slider)
        row_rate.addWidget(self.rate_label)
        voice_layout.addLayout(row_rate)

        c_layout.addWidget(voice_group)

        # ── Group 4: Security & File Permissions ─────────────────────
        sec_group = QGroupBox("SECURITY & ALLOWED DIRECTORIES")
        sec_layout = QVBoxLayout(sec_group)
        sec_layout.setSpacing(10)

        row_dirs = QHBoxLayout()
        lbl_dirs = QLabel("Allowed Directories:")
        lbl_dirs.setFixedWidth(160)
        self.allowed_dirs_input = QLineEdit()
        self.allowed_dirs_input.setText("C:\\Users, D:\\")
        row_dirs.addWidget(lbl_dirs)
        row_dirs.addWidget(self.allowed_dirs_input)
        sec_layout.addLayout(row_dirs)

        c_layout.addWidget(sec_group)
        c_layout.addStretch()

        scroll.setWidget(container)
        main_layout.addWidget(scroll, 1)

    def load_settings(self):
        """Read settings from config.py / .env."""
        try:
            import config
            self.provider_combo.setCurrentText(getattr(config, "PRIMARY_PROVIDER", "groq"))
            self.fallback_combo.setCurrentText(getattr(config, "FALLBACK_PROVIDER", "gemini"))
            self.groq_key_input.clear()
            self.groq_key_input.setPlaceholderText("Configured (leave blank to keep)" if getattr(config, "GROQ_API_KEY", "") else "Not configured")
            self.gemini_key_input.clear()
            self.gemini_key_input.setPlaceholderText("Configured (leave blank to keep)" if getattr(config, "GEMINI_API_KEY", "") else "Not configured")
            self.voice_enabled_chk.setChecked(getattr(config, "VOICE_ENABLED", True))
            self.rate_slider.setValue(getattr(config, "VOICE_RATE", 175))
            idx = self.microphone_combo.findData(getattr(config, "VOICE_MIC_DEVICE", None))
            if idx >= 0:
                self.microphone_combo.setCurrentIndex(idx)
            
            thresh = int(getattr(config, "CONFIDENCE_THRESHOLD", 0.65) * 100)
            self.thresh_slider.setValue(thresh)
            self.thresh_label.setText(f"{thresh / 100.0:.2f}")

            dirs = getattr(config, "ALLOWED_DIRS", [r"C:\Users", r"D:\ "])
            self.allowed_dirs_input.setText(", ".join(dirs))
        except Exception:
            logger.exception("Failed to load settings")

    def save_settings(self):
        """Save settings back to .env file and active config."""
        import config
        env_path = Path(config.BASE_DIR) / ".env"
        lines = []
        if env_path.exists():
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

        new_settings = {
            "AURIC_PRIMARY_PROVIDER": self.provider_combo.currentText(),
            "AURIC_FALLBACK_PROVIDER": self.fallback_combo.currentText(),
            "AURIC_CONFIDENCE_THRESHOLD": f"{self.thresh_slider.value() / 100.0:.2f}",
            "AURIC_ALLOWED_DIRS": self.allowed_dirs_input.text().strip(),
            "AURIC_VOICE_ENABLED": str(self.voice_enabled_chk.isChecked()).lower(),
            "AURIC_VOICE_RATE": str(self.rate_slider.value()),
            "AURIC_VOICE_MIC_DEVICE": "" if self.microphone_combo.currentData() is None else str(self.microphone_combo.currentData()),
        }
        for key, value in (("GROQ_API_KEY", self.groq_key_input.text().strip()),
                           ("GEMINI_API_KEY", self.gemini_key_input.text().strip())):
            if value:
                new_settings[key] = value

        # Update or append keys
        found_keys = set()
        new_lines = []
        for line in lines:
            line_strip = line.strip()
            if "=" in line_strip and not line_strip.startswith("#"):
                key = line_strip.split("=")[0].strip()
                if key in new_settings:
                    new_lines.append(f"{key}={new_settings[key]}\n")
                    found_keys.add(key)
                    continue
            new_lines.append(line)

        for key, val in new_settings.items():
            if key not in found_keys:
                new_lines.append(f"{key}={val}\n")

        try:
            with open(env_path, "w", encoding="utf-8") as f:
                f.writelines(new_lines)

            # Apply the new values immediately without exposing secrets.
            config.PRIMARY_PROVIDER = new_settings["AURIC_PRIMARY_PROVIDER"]
            config.Config.PRIMARY_PROVIDER = config.PRIMARY_PROVIDER
            config.FALLBACK_PROVIDER = new_settings["AURIC_FALLBACK_PROVIDER"]
            config.Config.FALLBACK_PROVIDER = config.FALLBACK_PROVIDER
            for key in ("GROQ_API_KEY", "GEMINI_API_KEY"):
                if key in new_settings:
                    setattr(config, key, new_settings[key])
                    setattr(config.Config, key, new_settings[key])
            config.CONFIDENCE_THRESHOLD = float(new_settings["AURIC_CONFIDENCE_THRESHOLD"])
            config.Config.CONFIDENCE_THRESHOLD = config.CONFIDENCE_THRESHOLD
            config.ALLOWED_DIRS = [item.strip() for item in new_settings["AURIC_ALLOWED_DIRS"].split(",") if item.strip()]
            config.Config.ALLOWED_DIRS = config.ALLOWED_DIRS
            config.VOICE_ENABLED = self.voice_enabled_chk.isChecked()
            config.Config.VOICE_ENABLED = config.VOICE_ENABLED
            config.VOICE_RATE = self.rate_slider.value()
            config.Config.VOICE_RATE = config.VOICE_RATE
            config.VOICE_MIC_DEVICE = self.microphone_combo.currentData()
            config.Config.VOICE_MIC_DEVICE = config.VOICE_MIC_DEVICE
            import os
            for key, value in new_settings.items():
                os.environ[key] = value
            from ai_providers.provider_manager import provider_manager
            provider_manager.reload_keys()
            effective = {
                "VOICE_ENABLED": self.voice_enabled_chk.isChecked(),
                "VOICE_RATE": self.rate_slider.value(),
                "ALLOWED_DIRS": config.ALLOWED_DIRS,
                "VOICE_MIC_DEVICE": config.VOICE_MIC_DEVICE,
            }
            self.settings_saved.emit(effective)

            QMessageBox.information(self, "Settings Saved", "Configuration successfully saved to .env file.")
        except Exception as e:
            QMessageBox.critical(self, "Error Saving Settings", f"Failed to save settings: {e}")

