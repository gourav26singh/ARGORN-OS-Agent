"""
core/voice_commands.py
Deterministic wake-up and speech-interruption command matcher for ARGORN.
Supports English and Hindi/Hinglish commands requested by the user.
"""

import random
import re
from datetime import datetime
from typing import Optional, Dict

_LAST_GREETING_INDEX: Dict[str, int] = {}

_MORNING_GREETINGS = [
    "Good Morning, Boss! Wishing you a bright, focused, and wonderful start to your day — I'm all yours.",
    "Good Morning, Boss! Fresh energy, clear skies ahead, and every system at your command.",
    "Good Morning, Boss! Hope you slept well — let's turn today's plans into wins.",
    "Good Morning, Boss! I'm already warmed up and ready to build something great with you today.",
]

_AFTERNOON_GREETINGS = [
    "Good Afternoon, Boss! Half the day is already yours — hope you've had a great lunch. Ready for our next move!",
    "Good Afternoon, Boss! Running smooth and steady — what are we tackling this afternoon?",
    "Good Afternoon, Boss! Hope your day is treating you kindly. Tell me what you need and consider it done.",
    "Good Afternoon, Boss! Right on cue — systems are sharp and ready whenever you are.",
]

_EVENING_GREETINGS = [
    "Good Evening, Boss! How are you, and how was your day? I'm right here whenever you need me.",
    "Good Evening, Boss! Hope today brought you good moments — let's wrap up whatever is on your mind.",
    "Good Evening, Boss! How was your day? Take it easy, I've got the heavy lifting covered tonight.",
    "Good Evening, Boss! The evening is calm and I'm wide awake for you — how are you feeling today?",
]


def get_unique_time_greeting(hour: Optional[int] = None) -> str:
    """Return a fresh, sweet, and elegant greeting matching the current time of day."""
    if hour is None:
        hour = datetime.now().hour
    if 5 <= hour < 12:
        period, pool = "morning", _MORNING_GREETINGS
    elif 12 <= hour < 17:
        period, pool = "afternoon", _AFTERNOON_GREETINGS
    else:
        period, pool = "evening", _EVENING_GREETINGS

    last_idx = _LAST_GREETING_INDEX.get(period, -1)
    choices = [i for i in range(len(pool)) if i != last_idx]
    idx = random.choice(choices) if choices else 0
    _LAST_GREETING_INDEX[period] = idx
    return pool[idx]


def get_time_greeting(hour: Optional[int] = None, closing: bool = False) -> str:
    """Return time-accurate greeting: Good Morning, Good Afternoon, Good Evening, or Good Night."""
    if hour is None:
        hour = datetime.now().hour
    if closing and (hour >= 20 or hour < 5):
        return "Good Night"
    if 5 <= hour < 12:
        return "Good Morning"
    if 12 <= hour < 17:
        return "Good Afternoon"
    return "Good Evening"


def get_time_transition_message(hour: Optional[int] = None) -> tuple[str, str]:
    """
    Return (period_key, sweet_unique_message) for automatic time-of-day transitions
    while ARGORN is running for a long session.
    """
    if hour is None:
        hour = datetime.now().hour
    if 5 <= hour < 12:
        return (
            "morning",
            "Good Morning, Boss! A fresh new day begins — systems are energized and ready to build something great with you.",
        )
    if 12 <= hour < 17:
        return (
            "afternoon",
            "Good Afternoon, Boss! Half the day is already yours — hope you've taken a breather. Let's keep the momentum going!",
        )
    if 17 <= hour < 21:
        return (
            "evening",
            "Good Evening, Boss! The sun is winding down, and I'm still right here with you. Let's wrap up today's goals smoothly!",
        )
    return (
        "night",
        "Good Evening, Boss! It's getting late into the night — pace yourself and don't forget to rest well. I'm always here when you need me!",
    )

# Match "argorn" and common STT phonetic variations
_ARGORN_PAT = r"(?:argorn|argron|argon|aragon|arjun|argen)"


def match_voice_directive(
    text: str,
    standby: bool = False,
    speaking: bool = False,
) -> Optional[Dict[str, str]]:
    """
    Check if *text* is a wake-up or stop-speaking directive for ARGORN.

    Returns a dict with:
        - kind: "wake" | "stop"
        - language: "en" | "hi"
        - response: exact reply text
    or None if *text* is a normal command.
    """
    if not text:
        return None

    clean = re.sub(r"[^\w\s-]", " ", text.strip().lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        return None

    # ── 1. STOP SPEAKING / PAUSE COMMANDS ─────────────────────────────
    _STOP_REPLY = "ok boss i am waiting for your next command"

    # Hindi / Hinglish variants (including common Google STT spellings)
    _HI_STOP = (
        r"\b(?:ruk\s*jao|ruk\s*jaa|ruk\s*ja|ruk\s*jau|ruk\s*javo|"
        r"rook\s*jao|look\s*jao|rukjao|rukja|ruko|"
        r"chup\s*(?:ho\s*)?jao|chup|band\s*karo)\b"
    )
    if re.search(_HI_STOP, clean):
        return {
            "kind": "stop",
            "language": "hi",
            "response": _STOP_REPLY,
        }

    # English stop variants:
    # - While ARGORN is actively speaking, any "stop" / "pause" / "quiet" / "shut up" interrupts immediately.
    # - When idle, match "stop", "stop argorn", "stop speaking", "stop talking", "stop it", "hey stop", etc.
    if speaking and re.search(r"\b(?:stop|pause|quiet|silence|shut\s+up)\b", clean):
        return {
            "kind": "stop",
            "language": "en",
            "response": _STOP_REPLY,
        }

    if (
        clean in {"stop", "stop it", "stop now", "hey stop", "ok stop", "stop speaking", "stop talking", "quiet", "silence"}
        or re.search(rf"\bstop\s+{_ARGORN_PAT}\b", clean)
        or re.search(rf"\b{_ARGORN_PAT}\s+stop\b", clean)
        or re.search(r"\bstop\s+(?:speaking|talking)\b", clean)
    ):
        return {
            "kind": "stop",
            "language": "en",
            "response": _STOP_REPLY,
        }

    # ── 2. WAKE-UP COMMANDS ───────────────────────────────────────────
    greeting = get_time_greeting()
    # Hindi / Hinglish: "ARGORN jaago" / "utho ARGORN"
    if re.search(rf"\b{_ARGORN_PAT}\s+(?:jaago|jago|utho)\b", clean) or re.search(
        rf"\b(?:jaago|jago|utho)\s+{_ARGORN_PAT}\b", clean
    ):
        return {
            "kind": "wake",
            "language": "hi",
            "response": f"{get_unique_time_greeting()} me apke ke hamesa ready hu boss.",
        }

    # English: "wake-up ARGORN" / "wake-up Daddy son" / "wake up" / "hello" when standby
    if re.search(
        rf"\b(?:wake[\s-]*up|wakeup)\s+(?:{_ARGORN_PAT}|daddy\s*son|daddyson)\b",
        clean,
    ) or clean in {"wake up", "wakeup", "hello", "hi", "hey", "hello argorn", "hi argorn", "hey argorn"}:
        return {
            "kind": "wake",
            "language": "en",
            "response": get_unique_time_greeting(),
        }

    # Resuming from standby when user just says "ARGORN"
    if standby and re.fullmatch(_ARGORN_PAT, clean):
        return {
            "kind": "wake",
            "language": "en",
            "response": get_unique_time_greeting(),
        }

    return None


_UI_PAGE_RULES = [
    (0, "Command Center", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:command\s+cent(?:er|re)|home|dashboard)(?:\s+(?:page|section|ui))?\b",
    )),
    (1, "AI Chat", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:ai[\s-]*chat|chat)(?:\s+(?:page|section|ui))?\b",
    )),
    (2, "Agent Skills", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:agent\s+skills?|agents?|skills?)(?:\s+(?:page|section|ui))?\b",
    )),
    (3, "Task History", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:task\s+history|tasks?)(?:\s+(?:page|section|ui))?\b",
    )),
    (4, "Memory Store", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:memory\s+store|memory)(?:\s+(?:page|section|ui))?\b",
    )),
    (5, "Activity Logs", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:activity\s+logs?|logs?|activity)(?:\s+(?:page|section|ui))?\b",
    )),
    (6, "Settings", (
        r"\b(?:open|show|go\s+to|switch\s+to)\s+(?:the\s+)?(?:settings?|preferences|config(?:uration)?)(?:\s+(?:page|section|ui))?\b",
    )),
]


def match_ui_navigation(text: str) -> Optional[Dict[str, object]]:
    """
    Match voice or text commands asking to open one of ARGORN's UI pages.
    Returns {"page_index": int, "page_name": str} or None.
    """
    if not text:
        return None
    clean = re.sub(r"[^\w\s-]", " ", text.strip().lower())
    clean = re.sub(r"\s+", " ", clean).strip()
    for page_index, page_name, patterns in _UI_PAGE_RULES:
        for pat in patterns:
            if re.search(pat, clean):
                return {"page_index": page_index, "page_name": page_name}
    return None


_CONTENT_GEN_PATTERN = re.compile(
    r"\b(?:write|generate|create|draft|compose|explain|summarize|summarise|code|program|script|essay|story|poem|letter|email|blog|article|describe|tell\s+me\s+about)\b",
    re.IGNORECASE,
)


def is_content_generation_request(text: str) -> bool:
    """
    Return True when the user is asking ARGORN to generate long-form content
    or explanations that are best viewed in the AI Chat page.
    """
    if not text:
        return False
    clean = text.strip().lower()
    # Don't treat OS folder/file creation as AI content generation
    if re.search(r"\b(?:create|make)\s+(?:a\s+)?(?:folder|directory|file)\b", clean):
        return False
    return bool(_CONTENT_GEN_PATTERN.search(clean))

