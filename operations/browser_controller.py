"""Safe browser operations for approved web searches and URLs."""

import urllib.parse
import webbrowser


class BrowserController:
    """Open pages through the user's default browser or an approved browser."""

    def open_browser(self, url: str | None = None) -> dict:
        target = url or "about:blank"
        try:
            if webbrowser.open(target):
                return {"success": True, "message": f"Opened browser at: {target}"}
            return {"success": False, "message": "The default browser did not accept the launch request."}
        except Exception as exc:
            return {"success": False, "message": f"Failed to open browser: {type(exc).__name__}."}

    def web_search(self, query: str, browser: str | None = None) -> dict:
        """Search Google in the requested browser, preferring Chrome by default."""
        if not query or not query.strip():
            return {"success": False, "message": "Search query cannot be empty."}
        query = query.strip()
        url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
        try:
            from operations.app_controller import AppController
            requested = browser or "chrome"
            launch = AppController().open_app(requested, url=url)
            if not launch.get("success"):
                if browser or not webbrowser.open(url):
                    return launch
                requested = "system default browser"
            return {
                "success": True,
                "message": f"Searching Google for: '{query}' in {requested}.",
                "url": url,
                "browser": requested,
            }
        except Exception as exc:
            return {"success": False, "message": f"Failed to perform search: {type(exc).__name__}."}

    def open_website(self, url: str, browser: str | None = None) -> dict:
        """Open an HTTP(S) website in the requested browser or system default."""
        if not url or not url.strip():
            return {"success": False, "message": "Website address cannot be empty."}
        url = url.strip()
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return {"success": False, "message": "The website address is invalid or not allowed."}
        try:
            from operations.app_controller import AppController
            requested = browser or "chrome"
            launch = AppController().open_app(requested, url=url)
            if launch.get("success"):
                return {
                    "success": True,
                    "message": f"Opened {parsed.hostname} in {requested}.",
                    "url": url,
                    "browser": requested,
                }
            if browser:
                return launch
            if webbrowser.open(url):
                return {
                    "success": True,
                    "message": f"Opened {parsed.hostname} in the system default browser because Chrome was not found.",
                    "url": url,
                    "browser": "system default browser",
                }
            return launch
        except Exception as exc:
            return {"success": False, "message": f"Failed to open website: {type(exc).__name__}."}

    def play_youtube(self, query: str, browser: str | None = None) -> dict:
        """Search YouTube for a song/video and open the top match with autoplay."""
        if not query or not query.strip():
            return self.open_website("www.youtube.com", browser=browser)

        clean_query = query.strip()
        encoded = urllib.parse.quote_plus(clean_query)
        search_url = f"https://www.youtube.com/results?search_query={encoded}"
        target_url = search_url

        try:
            import re
            import requests
            resp = requests.get(
                search_url,
                timeout=5,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            if resp.ok:
                match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)
                if match:
                    target_url = f"https://www.youtube.com/watch?v={match.group(1)}&autoplay=1"
        except Exception:
            target_url = search_url

        try:
            from operations.app_controller import AppController
            requested = browser or "chrome"
            launch = AppController().open_app(requested, url=target_url)
            if launch.get("success"):
                return {
                    "success": True,
                    "message": f"Playing '{clean_query}' on YouTube in {requested}.",
                    "url": target_url,
                    "browser": requested,
                }
            if browser:
                return launch
            if webbrowser.open(target_url):
                return {
                    "success": True,
                    "message": f"Playing '{clean_query}' on YouTube in the default browser.",
                    "url": target_url,
                    "browser": "system default browser",
                }
            return launch
        except Exception as exc:
            return {"success": False, "message": f"Failed to play YouTube video: {type(exc).__name__}."}
