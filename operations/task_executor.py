"""
AURIC - Task Executor
Routes structured task dicts from TaskPlanner to the correct operation module.
"""

from __future__ import annotations

from typing import Any


class TaskExecutor:
    """
    Executes structured tasks by routing to the appropriate operation module.

    Expected task format (from TaskPlanner):
        {
            "action": str,          # e.g. "open_app", "web_search"
            "params": dict,         # action-specific parameters
        }
    """

    TOOL_SCHEMAS = {
        "open_app": {"app_name": str}, "close_app": {"app_name": str},
        "search_file": {"query": str}, "open_folder": {"folder_path": str},
        "create_folder": {"name": str}, "delete_file": {"file_path": str, "confirmed": bool},
        "copy_file": {"src": str, "dst": str}, "move_file": {"src": str, "dst": str},
        "system_status": {}, "check_ram": {}, "check_cpu": {}, "check_disk": {"path": str},
        "web_search": {"query": str}, "open_website": {"url": str}, "play_youtube": {"query": str}, "run_sequence": {"steps": list}, "get_time": {},
        "set_reminder": {"text": str}, "exit_app": {},
        "send_message": {"app": str, "contact": dict, "text": str},
        "call_whatsapp": {"contact": dict},
    }

    def __init__(self, allowed_dirs: list[str] = None):
        # Lazy imports to avoid circular dependencies
        from operations.app_controller import AppController
        from operations.browser_controller import BrowserController
        from operations.file_manager import FileManager
        from operations.system_monitor import SystemMonitor
        from security.permissions import PermissionsManager

        self._app = AppController()
        self._browser = BrowserController()
        self._files = FileManager(allowed_dirs=allowed_dirs)
        self._monitor = SystemMonitor()
        self._permissions = PermissionsManager(allowed_dirs=allowed_dirs)
        from operations.messaging_controller import MessagingController
        self._messaging = MessagingController()

        # Action → handler mapping
        self._handlers: dict[str, Any] = {
            "open_app":     self._open_app,
            "close_app":    self._close_app,
            "search_file":  self._search_file,
            "open_folder":  self._open_folder,
            "create_folder": self._create_folder,
            "delete_file":  self._delete_file,
            "copy_file":    self._copy_file,
            "move_file":    self._move_file,
            "system_status": self._system_status,
            "check_ram":    self._check_ram,
            "check_cpu":    self._check_cpu,
            "check_disk":   self._check_disk,
            "web_search":   self._web_search,
            "open_website": self._open_website,
            "play_youtube": self._play_youtube,
            "run_sequence": self._run_sequence,
            "get_time":     self._get_time,
            "set_reminder": self._set_reminder,
            "exit_app":     self._exit_app,
            "send_message": self._send_message,
            "call_whatsapp": self._call_whatsapp,
        }

    # ------------------------------------------------------------------
    # Public entry point
    # ------------------------------------------------------------------

    def execute(self, task: dict) -> dict:
        """
        Execute a structured task.

        Args:
            task: {"action": str, "params": dict}

        Returns:
            Result dict (always contains at least "success" or "message").
        """
        if not isinstance(task, dict):
            return {"success": False, "message": "Invalid task: expected an action object."}
        action = str(task.get("action", "")).lower().strip()
        params = task.get("params", {}) or {}
        if not isinstance(params, dict):
            return {"success": False, "message": "Invalid task parameters."}
        schema = self.TOOL_SCHEMAS.get(action)
        if schema is not None:
            for name, expected_type in schema.items():
                if name not in params or not isinstance(params[name], expected_type):
                    return {"success": False, "message": f"Invalid or missing parameter: {name}."}

        handler = self._handlers.get(action)
        if handler is None:
            return {
                "success": False,
                "message": (
                    f"Unknown action '{action}'. "
                    f"Supported actions: {', '.join(self._handlers)}"
                ),
            }
        if action in {"open_app", "close_app"}:
            app_name = params.get("app_name", "")
            if not isinstance(app_name, str):
                return {"success": False, "message": "Invalid application name."}
            if action == "open_app" and not self._permissions.validate_app_name(app_name):
                folder_result = self._files.open_named_folder(app_name)
                if folder_result.get("success") or "more than one folder matches" in folder_result.get("message", "").casefold():
                    return folder_result
                return {
                    "success": False,
                    "message": "I couldn't find that application in Windows App Paths, installed-program data, or the Start Menu.",
                }
            if action == "close_app" and not self._permissions.validate_app_name(app_name):
                return {"success": False, "message": "I couldn't find that installed application in Windows app data or the Start Menu."}
        if action == "delete_file" and not params.get("confirmed", False):
            return {"success": False, "requires_confirmation": True, "message": "Deleting a file requires explicit confirmation."}
        try:
            return handler(params)
        except Exception as exc:
            return {"success": False, "message": f"❌ Error executing '{action}': {exc}"}

    def tool_manifest(self) -> list[dict]:
        """Describe only registered handlers with a validated parameter schema."""
        return [
            {"name": name, "parameters": self.TOOL_SCHEMAS[name], "registered": name in self._handlers}
            for name in self._handlers if name in self.TOOL_SCHEMAS
        ]

    # ------------------------------------------------------------------
    # Private handler methods
    # ------------------------------------------------------------------

    def _open_app(self, params: dict) -> dict:
        return self._app.open_app(params.get("app_name", ""))

    def _close_app(self, params: dict) -> dict:
        return self._app.close_app(params.get("app_name", ""))

    def _search_file(self, params: dict) -> dict:
        results = self._files.search_files(
            query=params.get("query", ""),
            directory=params.get("directory"),
        )
        return {
            "success": True,
            "results": results,
            "count": len(results),
            "message": f"Found {len(results)} file(s) matching '{params.get('query', '')}'.",
        }

    def _open_folder(self, params: dict) -> dict:
        return self._files.open_folder(
            params.get("folder_path", ""),
            open_with=params.get("open_with"),
        )

    def _create_folder(self, params: dict) -> dict:
        return self._files.create_folder(
            path=params.get("path", ""),
            name=params.get("name", ""),
        )

    def _delete_file(self, params: dict) -> dict:
        return self._files.delete_file(
            file_path=params.get("file_path", ""),
            confirmed=params.get("confirmed", False),
        )

    def _copy_file(self, params: dict) -> dict:
        return self._files.copy_file(
            src=params.get("src", ""),
            dst=params.get("dst", ""),
        )

    def _move_file(self, params: dict) -> dict:
        return self._files.move_file(
            src=params.get("src", ""),
            dst=params.get("dst", ""),
        )

    def _system_status(self, _params: dict) -> dict:
        status = self._monitor.get_full_status()
        return {
            "success": True,
            "data": status,
            "message": self._monitor.format_status_message(status),
        }

    def _check_ram(self, _params: dict) -> dict:
        data = self._monitor.get_ram_usage()
        msg = f"RAM Status: {data['used_gb']:.2f} GB used out of {data['total_gb']:.2f} GB ({data['percent']}%). "
        if data['percent'] > 85:
            msg += "Memory load is heavy. Might want to close a few background tasks."
        else:
            msg += "Memory looks healthy with plenty of room."
        return {"success": True, "data": data, "message": msg}

    def _check_cpu(self, _params: dict) -> dict:
        data = self._monitor.get_cpu_usage()
        msg = f"CPU Load: {data['percent']}% across {data['count']} cores at {data['frequency']:.0f} MHz. "
        if data['percent'] > 75:
            msg += "Processor is working hard."
        else:
            msg += "Processor is running cool and steady."
        return {"success": True, "data": data, "message": msg}

    def _check_disk(self, params: dict) -> dict:
        path = params.get("path", "C:\\")
        data = self._monitor.get_disk_usage(path)
        msg = f"Storage ({path}): {data['used_gb']:.1f} GB used / {data['total_gb']:.1f} GB total ({data['percent']}%). Available: {data['free_gb']:.1f} GB."
        return {"success": True, "data": data, "message": msg}

    def _get_time(self, _params: dict) -> dict:
        from datetime import datetime
        now = datetime.now()
        time_str = now.strftime("%I:%M:%S %p")
        date_str = now.strftime("%A, %B %d, %Y")
        msg = f"Current time is {time_str} on {date_str}. Time to make things happen."
        return {"success": True, "message": msg, "data": {"time": time_str, "date": date_str}}

    def _set_reminder(self, params: dict) -> dict:
        reminder_text = params.get("reminder", params.get("text", "Generic reminder"))
        msg = f"Reminder logged: '{reminder_text}'. Noted and filed."
        return {"success": True, "message": msg}

    def _exit_app(self, _params: dict) -> dict:
        from core.voice_commands import get_time_greeting
        farewell = get_time_greeting(closing=True)
        return {
            "success": True,
            "message": f"{farewell}, Boss. Powering down ARGORN subsystems.",
            "data": {"exit": True}
        }

    def _web_search(self, params: dict) -> dict:
        return self._browser.web_search(params.get("query", ""), browser=params.get("browser"))

    def _open_website(self, params: dict) -> dict:
        return self._browser.open_website(params.get("url", ""), browser=params.get("browser"))

    def _play_youtube(self, params: dict) -> dict:
        return self._browser.play_youtube(params.get("query", ""), browser=params.get("browser"))

    def _send_message(self, params: dict) -> dict:
        return self._messaging.send_message(
            app=params.get("app", ""),
            contact=params.get("contact", {}),
            text=params.get("text", ""),
            dry_run=params.get("dry_run"),
        )

    def _call_whatsapp(self, params: dict) -> dict:
        return self._messaging.call_whatsapp(
            contact=params.get("contact", {}),
            dry_run=params.get("dry_run"),
        )

    def _run_sequence(self, params: dict) -> dict:
        """Run up to five validated child tasks in order, stopping at failure."""
        steps = params.get("steps")
        if not isinstance(steps, list) or not 1 <= len(steps) <= 5:
            return {"success": False, "message": "A command sequence must contain between one and five actions."}
        results = []
        messages = []
        for index, step in enumerate(steps, start=1):
            if not isinstance(step, dict) or str(step.get("action", "")).lower() == "run_sequence":
                return {"success": False, "message": "Nested or invalid command sequences are not allowed.", "results": results}
            result = self.execute(step)
            results.append(result)
            if result.get("message"):
                messages.append(result["message"])
            if result.get("requires_confirmation"):
                return {
                    "success": False,
                    "requires_confirmation": True,
                    "message": f"Action {index} needs confirmation; later actions were not run. {result.get('message', '')}",
                    "results": results,
                }
            if result.get("success") is not True:
                return {
                    "success": False,
                    "message": f"Action {index} failed; later actions were not run. {result.get('message', 'Unknown error')}",
                    "results": results,
                }
        return {
            "success": True,
            "message": "Completed all requested actions:\n" + "\n".join(messages),
            "data": {"steps": results},
        }
