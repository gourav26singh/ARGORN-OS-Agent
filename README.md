# ARGORN — Autonomous Reasoning, Guidance, Orchestration & Response Network

> A Tony Stark-inspired free, open-source Personal OS AI Agent for Windows 11, built with Python and PySide6.

---

## 🚀 What is ARGORN?

ARGORN is a local, privacy-respecting desktop OS AI agent that combines:

- **Free cloud AI** (Groq & Google Gemini free tiers with automatic failover) for conversational reasoning
- **Local ML** (Scikit-learn TF-IDF + Logistic Regression) for fast offline intent classification
- **Self-Learning Loop** (local SQLite experience store in `memory/argorn_learning.db`) to remember successful resolutions and avoid repeating mistakes
- **Windows OS Automation** (PySide6, psutil, Win32/UWP) for launching/closing desktop & Microsoft Store apps, searching/opening folders across `C:\` and `D:\` (including directly in VS Code), monitoring hardware, and controlling browsers
- **Futuristic Voice & Command Center UI** featuring an animated Voice Orb, live system metrics, quick directives, AI Chat, Memory Store, Task History, Activity Logs, and Settings
- **Resilient Voice I/O** (Windows SAPI TTS + hot-swap SpeechRecognition STT with English & Hindi/Hinglish support, fuzzy pronunciation correction, 1-shot stop, and mid-speech barge-in)

---

## 🎙️ Voice Directives & Key Capabilities

### Wake-Up & Stop Commands
- **Wake-Up (English):** `"Wake-up ARGORN"` / `"Wake-up Daddy son"`
- **Wake-Up (Hindi/Hinglish):** `"ARGORN jaago"` / `"Utho ARGORN"`
- **Instant Stop:** `"Stop"`, `"Stop ARGORN"`, `"Ruk jao"`, or `"Ruk jao ARGORN"` — immediately halts speech and replies `"ok boss i am waiting for your next command"`
- **Mid-Speech Barge-In:** Issuing a new command while ARGORN is speaking immediately interrupts speech and executes the new command

### Smart OS & Browser Actions
- **YouTube Song Playback:** `"Open YouTube and play <song name>"` / `"YouTube par <song> chalao"`
- **Browser Websites:** `"Open ChatGPT in Chrome"`, `"Open Claude AI in Chrome"`, `"Chrome par jao aur github.com open karo"`
- **Installed Desktop & Store Apps:** `"Open Microsoft Store"`, `"Open Instagram"`, `"Open WhatsApp"`, `"Close Instagram"`
- **Folders & VS Code:** `"Open Data Analytics folder in VS Code"`, `"Open Downloads"`, or any folder across `C:\` and `D:\`
- **Time-Aware Greetings:** Greets based on local time (`Good Morning`, `Good Afternoon`, `Good Evening`, `Good Night` on night exit) and announces time-of-day transitions during long sessions

---

## 📋 Requirements

| Component | Minimum |
|-----------|---------|
| OS | Windows 10/11 |
| Python | 3.12+ |
| RAM | 4 GB (8 GB recommended) |
| GPU | Not required |
| Internet | Required for cloud AI & Google STT (local ML/OS tools work offline) |

---

## 🔑 Getting Free API Keys

### Groq (Primary — fast, free)
1. Visit <https://console.groq.com>
2. Sign up for a free account
3. Go to **API Keys** → **Create API Key**
4. Copy the key — it starts with `gsk_…`

### Google Gemini (Fallback — free tier)
1. Visit <https://aistudio.google.com>
2. Sign in with your Google account
3. Click **Get API Key** → **Create API key in new project**
4. Copy the key — it starts with `AIza…`

---

## 🛠️ Installation

```bash
# 1. Navigate to the project directory
cd d:\AURIC

# 2. Create a virtual environment
python -m venv venv

# 3. Activate it
venv\Scripts\activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Configure environment
copy .env.example .env
# Then edit .env and fill in your API keys
```

> **Note on PyAudio (voice input):** PyAudio sometimes requires a manual wheel on Windows if build tools are missing. Voice output (Windows SAPI) and text mode continue to work even when no microphone is connected, and ARGORN automatically reconnects when a microphone or headset is plugged in.

---

## ▶️ Running ARGORN

```bash
# Activate venv first
venv\Scripts\activate

# Start ARGORN
python main.py
```

Or double-click `launch_auric.bat`.

---

## 🗂️ Project Structure

```
d:\AURIC\
├── main.py               # Entry point
├── config.py             # App-wide settings (reads .env)
├── requirements.txt      # Python dependencies
├── .env.example          # Template — copy to .env
├── core\                 # Orchestration, fuzzy corrector, voice directives & reasoning
├── neural_engine\        # Local ML model (intent classification)
├── ai_providers\         # Groq & Gemini client wrappers
├── operations\           # OS-level automation (apps, UWP, files, browser, monitor)
├── memory\               # MySQL/SQLite memory, preferences & self-learning store
├── voice\                # Resilient hot-swap STT & Windows SAPI TTS
├── security\             # Permission checks & activity logging
├── desktop\              # PySide6 Command Center GUI (Voice Orb, pages, widgets)
└── tests\                # Unit & integration tests
```

---

## 🔒 Security & Privacy

- ARGORN only accesses directories listed in `AURIC_ALLOWED_DIRS` (`C:\Users`, `D:\`)
- All commands are validated by `security/command_validator.py` and `security/permissions.py` before execution
- File deletion always requires explicit confirmation
- API keys are stored in `.env` and never logged or transmitted anywhere except to the chosen provider
- All activity is logged locally in `logs/`

---

## 🛣️ Implementation Status

| Phase | Description | Status |
|-------|-------------|--------|
| Phase 1 | Project inspection & architecture setup | ✅ Completed & Verified |
| Phase 2 | Virtual environment & dependencies | ✅ Completed & Verified |
| Phase 3 | Local Scikit-learn ML intent classifier (89.41% accuracy) | ✅ Completed & Verified |
| Phase 4 | Core AI engine & cloud reasoning (Groq + Gemini failover) | ✅ Completed & Verified |
| Phase 5 | Windows desktop automation (Desktop/UWP apps, files, VS Code, YouTube/Chrome) | ✅ Completed & Verified |
| Phase 6 | Persistent memory, dialogue history & SQLite self-learning loop | ✅ Completed & Verified |
| Phase 7 | Resilient voice interaction (SAPI TTS, hot-swap STT, wake/stop/barge-in) | ✅ Completed & Verified |
| Phase 8 | PySide6 futuristic ARGORN Command Center & Voice Orb UI | ✅ Completed & Verified |
| Phase 9 | Full end-to-end integration & pipeline wiring | ✅ Completed & Verified |
| Phase 10 | Automated unit & integration test suites | ✅ Completed & Verified |

---

## 📄 License

MIT — free to use, modify, and distribute.
