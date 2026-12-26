"""
Task Planner for AURIC
Translates classified intents and raw user input into structured executable plans.
"""

import re
import logging
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger("AURIC.TaskPlanner")

WEBSITE_URLS = {
    "youtube": "www.youtube.com",
    "gmail": "mail.google.com",
    "instagram": "www.instagram.com",
    "google drive": "drive.google.com",
    "google maps": "maps.google.com",
    "google": "www.google.com",
    "facebook": "www.facebook.com",
    "reddit": "www.reddit.com",
    "outlook": "outlook.live.com",
    "netflix": "www.netflix.com",
    "github": "github.com",
    "linkedin": "www.linkedin.com",
    "chatgpt": "chatgpt.com",
    "chat gpt": "chatgpt.com",
    "claude ai": "claude.ai",
    "claude": "claude.ai",
    "gemini": "gemini.google.com",
    "perplexity": "www.perplexity.ai",
    "stackoverflow": "stackoverflow.com",
    "whatsapp": "web.whatsapp.com",
    "spotify": "open.spotify.com",
    "amazon": "www.amazon.in",
    "flipkart": "www.flipkart.com",
    "wikipedia": "www.wikipedia.org",
}
BROWSER_NAMES = (
    "google chrome", "chrome", "microsoft edge", "edge", "firefox",
    "brave browser", "brave", "opera gx", "opera", "vivaldi", "arc browser", "arc",
)


class TaskPlanner:
    """Parses intent and extracts parameters into structured execution tasks."""

    def __init__(self):
        pass

    def plan_task(self, intent: str, user_input: str) -> Dict[str, Any]:
        """
        Creates an actionable plan dictionary:
        {
            "action": str,
            "params": dict,
            "requires_confirmation": bool
        }
        """
        clean_input = user_input.strip()
        intent_upper = (intent or "UNKNOWN").upper().strip()

        plan = {
            "action": intent_upper.lower(),
            "params": {},
            "requires_confirmation": False
        }

        if intent_upper == "OPEN_APP":
            app_name = self._extract_app_name(clean_input, prefixes=["open", "launch", "start", "run", "fire up", "bring up", "pull up"])
            plan["action"] = "open_app"
            plan["params"] = {"app_name": app_name}

        elif intent_upper == "CLOSE_APP":
            app_name = self._extract_app_name(clean_input, prefixes=["close", "quit", "exit", "kill", "terminate", "stop", "shut down"])
            plan["action"] = "close_app"
            plan["params"] = {"app_name": app_name}

        elif intent_upper == "SEARCH_FILE":
            query = self._extract_search_query(clean_input)
            plan["action"] = "search_file"
            plan["params"] = {"query": query}

        elif intent_upper == "OPEN_FOLDER":
            folder = self._folder_target(clean_input)
            plan["action"] = "open_folder"
            plan["params"] = {"folder_path": folder}
            if re.search(r"\b(?:in|with|on|using)\s+(?:visual\s+studio\s+code|vs\s*code|vscode)\b|\b(?:vs\s*code|vscode)\s+(?:me|mein)\b", clean_input, re.IGNORECASE):
                plan["params"]["open_with"] = "vscode"

        elif intent_upper == "CREATE_FOLDER":
            name = self._extract_target(clean_input, prefixes=["create folder", "make folder", "new folder", "create directory", "make directory"])
            plan["action"] = "create_folder"
            plan["params"] = {"name": name, "path": "."}

        elif intent_upper == "DELETE_FILE":
            file_target = self._extract_target(clean_input, prefixes=["delete file", "remove file", "delete", "remove", "erase"])
            plan["action"] = "delete_file"
            plan["params"] = {"file_path": file_target, "confirmed": False}
            plan["requires_confirmation"] = True

        elif intent_upper == "COPY_FILE":
            src, dst = self._extract_src_dst(clean_input, prefix="copy")
            plan["action"] = "copy_file"
            plan["params"] = {"src": src, "dst": dst}

        elif intent_upper == "MOVE_FILE":
            src, dst = self._extract_src_dst(clean_input, prefix="move")
            plan["action"] = "move_file"
            plan["params"] = {"src": src, "dst": dst}

        elif intent_upper == "SYSTEM_STATUS":
            plan["action"] = "system_status"
            plan["params"] = {}

        elif intent_upper == "CHECK_RAM":
            plan["action"] = "check_ram"
            plan["params"] = {}

        elif intent_upper == "CHECK_CPU":
            plan["action"] = "check_cpu"
            plan["params"] = {}

        elif intent_upper == "CHECK_DISK":
            plan["action"] = "check_disk"
            plan["params"] = {"path": "C:\\"}

        elif intent_upper == "WEB_SEARCH":
            query = self._extract_web_query(clean_input)
            plan["action"] = "web_search"
            browser = self._extract_requested_browser(clean_input)
            plan["params"] = {"query": query, "browser": browser}

        elif intent_upper == "OPEN_WEBSITE":
            url = self._extract_website_url(clean_input)
            plan["action"] = "open_website"
            plan["params"] = {"url": url}
            browser = self._extract_requested_browser(clean_input)
            if browser:
                plan["params"]["browser"] = browser

        elif intent_upper == "PLAY_YOUTUBE":
            query = self._extract_youtube_query(clean_input)
            plan["action"] = "play_youtube"
            plan["params"] = {"query": query}
            browser = self._extract_requested_browser(clean_input)
            if browser:
                plan["params"]["browser"] = browser

        elif intent_upper == "SET_REMINDER":
            plan["action"] = "set_reminder"
            plan["params"] = {"text": clean_input}

        elif intent_upper == "GET_TIME":
            plan["action"] = "get_time"
            plan["params"] = {}

        elif intent_upper == "EXIT_APP":
            plan["action"] = "exit_app"
            plan["params"] = {}

        elif intent_upper == "CHAT":
            plan["action"] = "chat"
            plan["params"] = {"text": clean_input}

        else:  # UNKNOWN or unspecified
            plan["action"] = "reason"
            plan["params"] = {"user_input": clean_input}

        return plan

    def _extract_app_name(self, text: str, prefixes: list) -> str:
        cleaned = text.lower()
        # Remove common politeness words
        for polite in ["please", "can you", "could you", "would you", "hey auric", "auric", "hey argorn", "argorn"]:
            cleaned = re.sub(rf"\b{polite}\b", "", cleaned)
        cleaned = cleaned.strip()

        for p in sorted(prefixes, key=len, reverse=True):
            if cleaned.startswith(p):
                cleaned = cleaned[len(p):].strip()
                break

        # Handle Hinglish trailing verbs: "ms store open karo" / "instagram kholo"
        cleaned = re.sub(r"\s+(?:open\s+karo|kholo|chalao|start\s+karo)\s*$", "", cleaned).strip()

        # Remove trailing words like 'application', 'app', 'program', 'for me'
        cleaned = re.sub(r"\b(application|app|program|for me|now)\b", "", cleaned).strip()
        return cleaned

    def _extract_search_query(self, text: str) -> str:
        cleaned = text.lower()
        for p in ["search for file", "search for document", "find file", "look for file", "find document", "find", "search for", "search", "where is"]:
            if cleaned.startswith(p):
                cleaned = cleaned[len(p):].strip()
                break
        return re.sub(r"^named\s+", "", cleaned).strip()

    def _extract_web_query(self, text: str) -> str:
        cleaned = text.strip()
        cleaned = self._strip_browser_phrases(cleaned)
        cleaned = re.sub(r"^(?:and\s+then|then|and)\s+", "", cleaned, flags=re.IGNORECASE)
        prefixes = [
            "search the web for", "search online for", "search for", "search about",
            "search", "look up", "google search", "google for", "google",
        ]
        for prefix in sorted(prefixes, key=len, reverse=True):
            if cleaned.lower().startswith(prefix):
                cleaned = cleaned[len(prefix):].strip()
                break
        cleaned = re.sub(r"^(?:for|about)\s+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+(?:in|using|with)\s+(?:the\s+)?(?:google\s+)?(?:chrome|edge|firefox|brave(?:\s+browser)?|opera(?:\s+gx)?|vivaldi|arc(?:\s+browser)?)\s*$", "", cleaned, flags=re.IGNORECASE)
        return cleaned.strip().strip('"\'')

    def _extract_youtube_query(self, text: str) -> str:
        """Extract the song/video name from English or Hinglish YouTube play commands."""
        cleaned = self._strip_browser_phrases(text)
        # Remove leading "open youtube and" / "youtube par" / "youtube kholo aur"
        cleaned = re.sub(
            r"^(?:please\s+)?(?:(?:can|could)\s+you\s+)?(?:open|launch|start|go\s+to|kholo)?\s*(?:on\s+)?youtube\s*(?:par|pe|me|mein|kholo)?\s*(?:and|aur|then)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        # Remove trailing "on youtube" / "in youtube" / "youtube par"
        cleaned = re.sub(
            r"\s+(?:on|in|at)\s+youtube\b.*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\s+youtube\s+(?:par|pe|me|mein)\b.*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        # Remove play/chalao/bajao/sunao prefixes and suffixes
        cleaned = re.sub(
            r"^(?:play|listen\s+to|chalao|bajao|sunao|lagao)\s+(?:the\s+)?(?:song|gaana|gana|music|video)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\s+(?:song|gaana|gana)?\s*(?:play\s+karo|chalao|bajao|sunao|lagao)\s*$",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        return cleaned.strip(" .,!?\"'")

    def _extract_requested_browser(self, text: str) -> str | None:
        browser_pattern = r"(?:google\s+chrome|microsoft\s+edge|chrome|edge|firefox|brave(?:\s+browser)?|opera(?:\s+gx)?|vivaldi|arc(?:\s+browser)?)"
        match = re.search(
            rf"\b(?:in|using|with|on|go\s+to|open|launch|start)\s+(?:the\s+)?({browser_pattern})\b",
            text.strip(),
            re.IGNORECASE,
        )
        if not match:
            match = re.search(
                rf"\b({browser_pattern})\s+(?:par|pe|me|mein)\b",
                text.strip(),
                re.IGNORECASE,
            )
        if match:
            browser = re.sub(r"\s+browser$", "", match.group(1).casefold()).strip()
            return {"google chrome": "chrome", "microsoft edge": "edge", "opera gx": "opera"}.get(browser, browser)

        # Support any installed browser exposed by Windows, including browsers
        # whose names are not part of AURIC's built-in aliases.
        candidate = re.search(
            r"\b(?:in|using|with)\s+(?:the\s+)?([a-z0-9][a-z0-9 ._-]*?)(?=\s*[.,!?]?\s*$)",
            text.strip(), flags=re.IGNORECASE,
        )
        if not candidate:
            candidate = re.search(
                r"^(?:please\s+)?(?:open|launch|start)\s+(.+?\bbrowser)(?=\s+(?:and|then)\b|\s*[.,!?]?\s*$)",
                text.strip(), flags=re.IGNORECASE,
            )
        if not candidate:
            return None
        name = re.sub(r"\s+browser$", "", candidate.group(1).casefold()).strip()
        if not name:
            return None
        try:
            from operations.app_controller import AppController, _BROWSER_EXES
            app = AppController()._resolve_app(name)
        except Exception:
            return None
        if app and (app.get("browser") or any(p.casefold() in _BROWSER_EXES for p in app.get("process_names", []))):
            return name
        return None

    def _strip_browser_phrases(self, text: str) -> str:
        """Remove browser selection phrases before extracting a search query/site."""
        browser_pattern = r"(?:google\s+chrome|microsoft\s+edge|chrome|edge|firefox|brave(?:\s+browser)?|opera(?:\s+gx)?|vivaldi|arc(?:\s+browser)?)"
        cleaned = re.sub(
            rf"\b(?:open|launch|start|go\s+to)\s+(?:the\s+)?{browser_pattern}\b",
            " ", text, flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            rf"\b({browser_pattern})\s+(?:par|pe|me|mein)(?:\s+jao)?\b",
            " ", cleaned, flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            rf"\b(?:in|using|with|on)\s+(?:the\s+)?{browser_pattern}\b",
            " ", cleaned, flags=re.IGNORECASE,
        )
        requested = self._extract_requested_browser(text)
        if requested:
            escaped = re.escape(requested)
            cleaned = re.sub(
                rf"\b(?:open|launch|start)\s+(?:the\s+)?{escaped}(?:\s+browser)?\b",
                " ", cleaned, flags=re.IGNORECASE,
            )
            cleaned = re.sub(
                rf"\b(?:in|using|with)\s+(?:the\s+)?{escaped}(?:\s+browser)?\b",
                " ", cleaned, flags=re.IGNORECASE,
            )
        return re.sub(r"\s+", " ", cleaned).strip()

    def _extract_website_url(self, text: str) -> str:
        """Map known spoken site/account names to safe HTTPS destinations."""
        cleaned = self._strip_browser_phrases(text)
        lower = cleaned.casefold()
        for site in sorted(WEBSITE_URLS, key=len, reverse=True):
            if re.search(rf"\b{re.escape(site)}\b", lower):
                return WEBSITE_URLS[site]
        match = re.search(r"\bhttps?://[^\s]+|\b(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+\b", cleaned, re.IGNORECASE)
        if match:
            return match.group(0).rstrip(".,!?;)")
        # Fuzzy match spoken site names when user explicitly asked for a browser/website
        import difflib
        stripped = re.sub(r"\b(?:please|open|visit|go\s+to|browse\s+to|kholo|karo|website|site|ai)\b", " ", lower)
        stripped = re.sub(r"\s+", " ", stripped).strip()
        if stripped:
            close = difflib.get_close_matches(stripped, list(WEBSITE_URLS.keys()), n=1, cutoff=0.72)
            if close:
                return WEBSITE_URLS[close[0]]
        return ""

    def _folder_target(self, text: str) -> str:
        """Resolve common spoken folder names while preserving typed paths."""
        cleaned = text.strip().strip('"\'')
        cleaned = re.sub(r"^(?:hey\s+)?(?:auric|argorn)[,:]?\s+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"^(?:please\s+|(?:can|could|would)\s+you(?:\s+please)?\s+)+", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\b(go\s+to)(?:\s+go\s+to)+\b", "go to", cleaned, flags=re.IGNORECASE)
        # Strip trailing/inline "in vs code" / "vs code me" so folder name stays clean
        cleaned = re.sub(r"\s+(?:in|with|on|using)\s+(?:visual\s+studio\s+code|vs\s*code|vscode)\b", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+(?:visual\s+studio\s+code|vs\s*code|vscode)\s+(?:me|mein)\s*(?:open\s+karo|kholo)?\s*$", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+(?:ko\s+)?(?:open\s+karo|kholo)\s*$", "", cleaned, flags=re.IGNORECASE).strip()

        # Voice requests often describe a drive and folder instead of speaking a
        # literal path, e.g. "go to the D drive and open Data Analytics".
        drive_folder = re.search(
            r"\b(?:(?:go\s+to|open|browse\s+to)\s+)?(?:the\s+)?([a-z])\s+drive\s*(?:and\s+(?:then\s+)?)?(?:open|show|browse|explore)\s+(?:the\s+)?(.+)$",
            cleaned, flags=re.IGNORECASE,
        )
        if not drive_folder:
            drive_folder = re.search(
                r"\b(?:(?:go\s+to|open|browse\s+to)\s+)?(?:the\s+)?drive\s+([a-z])\s*(?:and\s+(?:then\s+)?)?(?:open|show|browse|explore)\s+(?:the\s+)?(.+)$",
                cleaned, flags=re.IGNORECASE,
            )
        if drive_folder:
            drive = drive_folder.group(1).upper()
            folder = drive_folder.group(2).strip().strip('"\'')
            folder = re.sub(r"\s+(?:folder|directory)$", "", folder, flags=re.IGNORECASE).strip()
            return f"{drive}:\\{folder}"

        implicit_drive_folder = re.search(
            r"\b(?:(?:go\s+to|open|browse\s+to)\s+)?(?:the\s+)?drive\s*(?:and\s+(?:then\s+)?)?(?:open|show|browse|explore)\s+(?:the\s+)?(.+)$",
            cleaned, flags=re.IGNORECASE,
        )
        if implicit_drive_folder:
            import config
            drive = Path(config.BASE_DIR).drive or "C:"
            folder = implicit_drive_folder.group(1).strip().strip('"\'')
            folder = re.sub(r"\s+(?:folder|directory)$", "", folder, flags=re.IGNORECASE).strip()
            return f"{drive}\\{folder}"

        drive_root = re.fullmatch(
            r"\s*(?:(?:go\s+to|open|browse\s+to)\s+)?(?:the\s+)?([a-z])\s+drive\s*",
            cleaned, flags=re.IGNORECASE,
        )
        if drive_root:
            return f"{drive_root.group(1).upper()}:\\"
        if re.fullmatch(r"\s*(?:go\s+to\s+)?the\s+drive\s*", cleaned, flags=re.IGNORECASE):
            import config
            return str(Path(config.BASE_DIR).drive + "\\")

        # Preserve an explicit typed Windows path exactly, including spaces.
        if re.match(r"^[a-z]:[\\/]", cleaned, flags=re.IGNORECASE) or cleaned.startswith("\\\\"):
            return cleaned

        known = {
            "this folder": "project",
            "current folder": "project",
            "project folder": "project",
            "auric folder": "project",
            "downloads": "downloads",
            "downloads folder": "downloads",
            "my downloads": "downloads",
            "my downloads folder": "downloads",
            "documents": "documents",
            "documents folder": "documents",
            "my documents": "documents",
            "desktop": "desktop",
            "desktop folder": "desktop",
            "pictures": "pictures",
            "music": "music",
            "videos": "videos",
        }
        lower = cleaned.lower()
        for prefix in ("open folder", "open directory", "open", "show", "browse", "explore"):
            if lower.startswith(prefix + " "):
                cleaned = cleaned[len(prefix):].strip()
                lower = cleaned.lower()
                break
        if re.match(r"^[a-z]:[\\/]", cleaned, flags=re.IGNORECASE) or cleaned.startswith("\\\\"):
            return cleaned
        lower = re.sub(r"^(?:the|my)\s+", "", lower).strip()
        if lower in known:
            target = known[lower]
            if target == "project":
                import config
                return str(config.BASE_DIR)
            if target == "downloads":
                return str(Path.home() / "Downloads")
            if target == "documents":
                return str(Path.home() / "Documents")
            if target == "desktop":
                return str(Path.home() / "Desktop")
            return str(Path.home() / target.title())
        generic_folder = re.sub(r"\s+(?:folder|directory)$", "", cleaned, flags=re.IGNORECASE).strip()
        generic_folder = re.sub(r"^(?:named|called|the|my)\s+", "", generic_folder, flags=re.IGNORECASE).strip()
        if generic_folder:
            return generic_folder
        return cleaned

    def _extract_target(self, text: str, prefixes: list) -> str:
        cleaned = text.lower()
        for p in sorted(prefixes, key=len, reverse=True):
            if cleaned.startswith(p):
                cleaned = cleaned[len(p):].strip()
                break
        return re.sub(r"^(named|called)\s+", "", cleaned).strip()

    def _extract_src_dst(self, text: str, prefix: str):
        cleaned = text.lower()
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix):].strip()
        parts = re.split(r"\s+to\s+", cleaned, maxsplit=1)
        if len(parts) == 2:
            return parts[0].strip(), parts[1].strip()
        return cleaned.strip(), ""
