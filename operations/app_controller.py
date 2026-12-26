"""
AURIC - App Controller
Opens and closes approved desktop applications safely.
"""

import os
import re
import subprocess
import shutil
import threading
import time
import logging
from pathlib import Path
from urllib.parse import urlparse

import psutil

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Approved application registry
# ---------------------------------------------------------------------------
def _find_first(paths: list) -> str | None:
    """Return the first existing path from the list, or None."""
    for p in paths:
        if os.path.isfile(p):
            return p
    return None


def _find_registered_app(executable: str) -> str | None:
    """Resolve an installed application from Windows App Paths registration."""
    try:
        import winreg
    except ImportError:
        return None
    key_path = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{executable}"
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, key_path) as key:
                target, _ = winreg.QueryValueEx(key, None)
            if os.path.isfile(target):
                return target
        except OSError:
            continue
    return None


def _find_chrome() -> str:
    """Find Chrome in standard, per-user, or Windows-registered locations."""
    return (
        _find_registered_app("chrome.exe")
        or _find_first([
            str(Path.home() / "AppData" / "Local" / "Google" / "Chrome" / "Application" / "chrome.exe"),
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ])
        or "start chrome"
    )


def _find_vscode() -> str:
    """Find Visual Studio Code, the installed host for the Codex extension."""
    return (
        _find_first([
            str(Path.home() / "AppData" / "Local" / "Programs" / "Microsoft VS Code" / "Code.exe"),
            r"C:\Program Files\Microsoft VS Code\Code.exe",
        ])
        or "code"
    )


def _find_discord_path() -> str:
    """Find the latest Discord executable if installed."""
    base = Path.home() / "AppData" / "Local" / "Discord"
    if base.exists():
        for p in sorted(base.glob("app-*/Discord.exe"), reverse=True):
            if p.is_file():
                return str(p)
    return "start discord"


APPROVED_APPS: dict[str, dict] = {
    "chrome": {
        "process_names": ["chrome.exe"],
        "cmd": _find_chrome(),
    },
    "google chrome": {
        "process_names": ["chrome.exe"],
        "cmd": _find_chrome(),
    },
    "firefox": {
        "process_names": ["firefox.exe"],
        "cmd": _find_first([
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
        ]) or "start firefox",
        "use_shell": True,
    },
    "notepad": {
        "process_names": ["notepad.exe"],
        "cmd": "notepad.exe",
        "use_shell": True,
    },
    "calculator": {
        "process_names": ["calculatorapp.exe", "calculator.exe", "calc.exe"],
        "cmd": "calc.exe",
        "use_shell": True,
    },
    "explorer": {
        "process_names": ["explorer.exe"],
        "cmd": "explorer.exe",
        "use_shell": True,
    },
    "vscode": {
        "process_names": ["code.exe"],
        "cmd": _find_vscode(),
    },
    "visual studio code": {
        "process_names": ["code.exe"],
        "cmd": _find_vscode(),
    },
    # Codex desktop work in this environment is hosted by VS Code. Treat
    # "Codex" as an alias for that installed, allowlisted editor.
    "codex": {
        "process_names": ["code.exe"],
        "cmd": _find_vscode(),
        "display_name": "Visual Studio Code (Codex extension)",
    },
    "spotify": {
        "process_names": ["spotify.exe"],
        "cmd": _find_first([
            str(Path.home() / "AppData" / "Roaming" / "Spotify" / "Spotify.exe"),
            str(Path.home() / "AppData" / "Local" / "Microsoft" / "WindowsApps" / "Spotify.exe"),
        ]) or "start spotify",
        "use_shell": True,
    },
    "discord": {
        "process_names": ["discord.exe"],
        "cmd": _find_discord_path(),
        "use_shell": True,
    },
    "edge": {
        "process_names": ["msedge.exe"],
        "cmd": _find_first([
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]) or "start msedge",
        "use_shell": True,
    },
    "paint": {
        "process_names": ["mspaint.exe"],
        "cmd": "mspaint.exe",
        "use_shell": True,
    },
    "wordpad": {
        "process_names": ["wordpad.exe"],
        "cmd": "wordpad.exe",
        "use_shell": True,
    },
    "taskmgr": {
        "process_names": ["taskmgr.exe"],
        "cmd": "taskmgr.exe",
        "use_shell": True,
    },
    "task manager": {
        "process_names": ["taskmgr.exe"],
        "cmd": "taskmgr.exe",
        "use_shell": True,
    },
    "microsoft store": {
        "process_names": ["winstore.app.exe"],
        "display_name": "Microsoft Store",
        "uwp_app_id": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
    },
    "ms store": {
        "process_names": ["winstore.app.exe"],
        "display_name": "Microsoft Store",
        "uwp_app_id": "Microsoft.WindowsStore_8wekyb3d8bbwe!App",
    },
}


_DANGEROUS_LAUNCH_TARGETS = {
    "cmd.exe", "powershell.exe", "pwsh.exe", "wt.exe", "wscript.exe",
    "cscript.exe", "mshta.exe", "rundll32.exe", "regsvr32.exe",
    "python.exe", "pythonw.exe", "bash.exe", "sh.exe", "taskkill.exe",
    "schtasks.exe", "diskpart.exe", "format.com", "shutdown.exe",
    "reg.exe", "sc.exe", "net.exe", "net1.exe", "explorer.exe",
}
_BROWSER_EXES = {
    "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe",
    "vivaldi.exe", "arc.exe",
}
_DISCOVERY_LOCK = threading.Lock()
_DISCOVERY_CACHE: dict[str, dict] | None = None
_DISCOVERY_CACHE_AT = 0.0
_DISCOVERY_TTL_SECONDS = 30.0


def _normalize_app_name(name: str) -> str:
    """Normalize spoken app names without accepting arbitrary executable paths."""
    value = (name or "").casefold().strip().strip(" .")
    value = re.sub(r"\.(?:exe|lnk)$", "", value)
    value = re.sub(r"\b(?:web\s+)?browser\b", " ", value)
    value = re.sub(r"\b(?:application|app|program)\b", " ", value)
    return re.sub(r"[^a-z0-9]+", "", value)


def _clean_executable(target: str) -> str | None:
    """Accept only an existing executable from a Windows app registration/shortcut."""
    if not target:
        return None
    target = os.path.expandvars(str(target).strip())
    match = re.match(r'^\s*"([^\"]+\.exe)"', target, flags=re.IGNORECASE)
    if match:
        target = match.group(1)
    else:
        match = re.match(r"^\s*(.+?\.exe)(?:\s|$)", target, flags=re.IGNORECASE)
        if match:
            target = match.group(1).strip().strip('"')
    target = os.path.normpath(target.strip().strip('"'))
    if Path(target).suffix.casefold() != ".exe":
        return None
    if Path(target).name.casefold() in _DANGEROUS_LAUNCH_TARGETS:
        return None
    if Path(target).stem.casefold().startswith(("unins", "uninstall")):
        return None
    return target if os.path.isfile(target) else None


def _app_entry(name: str, executable: str, shortcut: str | None = None) -> dict:
    process_name = Path(executable).name.casefold()
    return {
        "cmd": executable,
        "process_names": [process_name],
        "display_name": name,
        "browser": process_name in _BROWSER_EXES or "browser" in name.casefold(),
        "shortcut": shortcut,
    }


def _discover_registered_apps() -> dict[str, dict]:
    """Read installed executable registrations from HKCU/HKLM App Paths."""
    discovered: dict[str, dict] = {}
    try:
        import winreg
    except ImportError:
        return discovered

    root_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
    views = [0]
    for view_name in ("KEY_WOW64_64KEY", "KEY_WOW64_32KEY"):
        view = getattr(winreg, view_name, 0)
        if view and view not in views:
            views.append(view)
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, root_path, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with root:
                try:
                    count = winreg.QueryInfoKey(root)[0]
                except OSError:
                    continue
                for index in range(count):
                    try:
                        exe_name = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, exe_name) as key:
                            raw_target, _ = winreg.QueryValueEx(key, None)
                        target = _clean_executable(raw_target)
                    except (OSError, TypeError):
                        continue
                    if not target:
                        continue
                    display = Path(exe_name).stem
                    entry = _app_entry(display, target)
                    discovered[_normalize_app_name(display)] = entry
                    discovered[_normalize_app_name(Path(target).stem)] = entry
    return discovered


def _discover_uninstall_apps() -> dict[str, dict]:
    """Use installed-program metadata when an app has no App Paths entry."""
    discovered: dict[str, dict] = {}
    try:
        import winreg
    except ImportError:
        return discovered
    root_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    views = [0]
    for view_name in ("KEY_WOW64_64KEY", "KEY_WOW64_32KEY"):
        view = getattr(winreg, view_name, 0)
        if view and view not in views:
            views.append(view)
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        for view in views:
            try:
                root = winreg.OpenKey(hive, root_path, 0, winreg.KEY_READ | view)
            except OSError:
                continue
            with root:
                try:
                    count = winreg.QueryInfoKey(root)[0]
                except OSError:
                    continue
                for index in range(count):
                    try:
                        subkey_name = winreg.EnumKey(root, index)
                        with winreg.OpenKey(root, subkey_name) as key:
                            display_name, _ = winreg.QueryValueEx(key, "DisplayName")
                            try:
                                raw_icon, _ = winreg.QueryValueEx(key, "DisplayIcon")
                            except OSError:
                                continue
                        if not display_name or "uninstall" in str(display_name).casefold():
                            continue
                        target = _clean_executable(raw_icon)
                    except (OSError, TypeError):
                        continue
                    if not target:
                        continue
                    entry = _app_entry(str(display_name), target)
                    discovered[_normalize_app_name(str(display_name))] = entry
                    discovered.setdefault(_normalize_app_name(Path(target).stem), entry)
    return discovered


def _discover_start_menu_apps() -> dict[str, dict]:
    """Resolve installed Start Menu shortcuts to their executable targets."""
    roots = [
        Path(os.environ.get("APPDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
        Path(os.environ.get("PROGRAMDATA", "")) / "Microsoft" / "Windows" / "Start Menu" / "Programs",
    ]
    shortcuts = []
    for root in roots:
        if root.is_dir():
            try:
                shortcuts.extend(root.rglob("*.lnk"))
            except OSError:
                continue

    if not shortcuts:
        return {}
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        return {}

    discovered: dict[str, dict] = {}
    pythoncom.CoInitialize()
    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        for shortcut in shortcuts[:2000]:
            link = None
            try:
                link = shell.CreateShortcut(str(shortcut))
                raw_target = os.path.expandvars(str(link.TargetPath or ""))
                arguments = str(link.Arguments or "").strip()
                if Path(raw_target).name.casefold() == "explorer.exe":
                    app_folder = re.fullmatch(
                        r"shell:AppsFolder\\([A-Za-z0-9_.! -]+)", arguments,
                        flags=re.IGNORECASE,
                    )
                    if app_folder and ".." not in app_folder.group(1):
                        display = shortcut.stem
                        entry = {
                            "cmd": raw_target,
                            "process_names": [],
                            "display_name": display,
                            "browser": False,
                            "shortcut": str(shortcut),
                            "uwp_shortcut": True,
                        }
                        discovered[_normalize_app_name(display)] = entry
                        link = None
                        continue
                target = _clean_executable(raw_target)
            except Exception:
                link = None
                continue
            if not target:
                link = None
                continue
            display = shortcut.stem
            entry = _app_entry(display, target, shortcut=str(shortcut))
            discovered[_normalize_app_name(display)] = entry
            discovered.setdefault(_normalize_app_name(Path(target).stem), entry)
            link = None
    finally:
        shell = None
        pythoncom.CoUninitialize()
    return discovered


def _discover_uwp_start_apps() -> dict[str, dict]:
    """Discover installed Windows Store / UWP apps via Get-StartApps."""
    discovered: dict[str, dict] = {}
    try:
        import json
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return discovered
        items = json.loads(proc.stdout)
        if isinstance(items, dict):
            items = [items]
        for item in items:
            name = str(item.get("Name") or "").strip()
            app_id = str(item.get("AppID") or "").strip()
            if not name or not app_id:
                continue
            # Only handle UWP AppIDs (contain '!') with safe characters
            if "!" in app_id and re.fullmatch(r"[A-Za-z0-9_.!-]+", app_id):
                entry = {
                    "cmd": "explorer.exe",
                    "process_names": [],
                    "display_name": name,
                    "browser": False,
                    "uwp_app_id": app_id,
                }
                discovered[_normalize_app_name(name)] = entry
    except Exception as exc:
        logger.debug("UWP StartApps discovery skipped: %s", exc)
    return discovered


def discover_installed_apps(force_refresh: bool = False) -> dict[str, dict]:
    """Return apps found in Windows App Paths, uninstall metadata, or Start Menu."""
    global _DISCOVERY_CACHE, _DISCOVERY_CACHE_AT
    now = time.monotonic()
    with _DISCOVERY_LOCK:
        if (
            not force_refresh
            and _DISCOVERY_CACHE is not None
            and now - _DISCOVERY_CACHE_AT < _DISCOVERY_TTL_SECONDS
        ):
            return dict(_DISCOVERY_CACHE)
        discovered = _discover_registered_apps()
        discovered.update(_discover_uninstall_apps())
        try:
            discovered.update(_discover_start_menu_apps())
        except Exception as exc:
            logger.warning("Start Menu app discovery failed (%s).", type(exc).__name__)
        for norm_key, entry in _discover_uwp_start_apps().items():
            discovered.setdefault(norm_key, entry)
        _DISCOVERY_CACHE = discovered
        _DISCOVERY_CACHE_AT = now
        return dict(discovered)


class AppController:
    """Opens built-in apps and apps discovered from Windows installation data."""

    APPROVED_APPS = APPROVED_APPS

    @staticmethod
    def _static_entry_is_resolvable(app: dict) -> bool:
        if app.get("uwp_app_id"):
            return True
        command = app.get("cmd")
        if not isinstance(command, str):
            return False
        if os.path.isfile(command) or shutil.which(command):
            return True
        if command.casefold().startswith("start "):
            alias = command.split()[-1]
            return bool(shutil.which(alias) or shutil.which(alias + ".exe"))
        return False

    def _resolve_app(self, app_name: str) -> dict | None:
        """Resolve a built-in alias or an app registered by Windows (with fuzzy fallback)."""
        name = (app_name or "").strip().casefold()
        normalized = _normalize_app_name(name)
        static_match = APPROVED_APPS.get(name)
        for alias, app in APPROVED_APPS.items():
            if _normalize_app_name(alias) == normalized:
                static_match = app
                break
        if static_match and self._static_entry_is_resolvable(static_match):
            return static_match
        all_discovered = discover_installed_apps()
        discovered = all_discovered.get(normalized)
        if discovered:
            return discovered
        if static_match:
            return static_match
        # Fuzzy match for mispronounced app names
        if normalized and len(normalized) >= 4:
            import difflib
            all_keys = list(all_discovered.keys()) + [_normalize_app_name(k) for k in APPROVED_APPS.keys()]
            matches = difflib.get_close_matches(normalized, [k for k in all_keys if k], n=1, cutoff=0.78)
            if matches:
                best = matches[0]
                if best in all_discovered:
                    return all_discovered[best]
                for alias, app in APPROVED_APPS.items():
                    if _normalize_app_name(alias) == best:
                        return app
        return None

    def open_app(self, app_name: str, url: str | None = None) -> dict:
        """Open an approved application by name."""
        app_name = (app_name or "").lower().strip()
        if app_name in {"powershell", "cmd", "terminal", "windows terminal"}:
            return {"success": False, "message": "Interactive command shells are not available as ARGORN launch tools."}
        app = self._resolve_app(app_name)
        if app is None:
            return {
                "success": False,
                "message": (
                    f"I couldn't find an installed application named '{app_name}'. "
                    "ARGORN checks Windows App Paths, Store apps, and Start Menu shortcuts."
                ),
            }
        try:
            if app.get("uwp_app_id"):
                if url:
                    return {"success": False, "message": "This packaged app is not a browser."}
                app_id = app["uwp_app_id"]
                subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{app_id}"], shell=False, close_fds=True)
                return {
                    "success": True,
                    "message": f"Launched {app.get('display_name', app_name)}.",
                    "data": {"app": app_name, "uwp_app_id": app_id},
                }
            if app.get("uwp_shortcut"):
                if url:
                    return {"success": False, "message": "This packaged app is not a browser."}
                shortcut = app.get("shortcut", "")
                if not shortcut or not os.path.isfile(shortcut):
                    return {"success": False, "message": f"The Start Menu shortcut for {app_name} is no longer available."}
                os.startfile(shortcut)  # type: ignore[attr-defined]
                return {
                    "success": True,
                    "message": f"Windows accepted the launch request for {app.get('display_name', app_name)}.",
                    "data": {"app": app_name, "verified": False},
                }
            cmd = app["cmd"]
            # Commands come only from APPROVED_APPS and are launched without
            # shell parsing, so request text can never become shell syntax.
            if isinstance(cmd, str) and not os.path.isfile(cmd):
                cmd = shutil.which(cmd) or cmd
            if isinstance(cmd, str) and os.path.isfile(cmd):
                args = [cmd]
            elif isinstance(cmd, str) and cmd.lower().startswith("start "):
                alias = cmd.split()[-1]
                executable = shutil.which(alias) or shutil.which(alias + ".exe")
                if not executable:
                    return {"success": False, "message": f"{app_name} is approved but its executable was not found."}
                args = [executable]
            elif isinstance(cmd, str) and not os.path.isabs(cmd):
                return {"success": False, "message": f"Could not resolve the approved {app_name} application."}
            else:
                args = [cmd]
            if url:
                is_browser = app.get("browser", False) or any(
                    name.lower() in _BROWSER_EXES for name in app.get("process_names", [])
                )
                if not is_browser:
                    return {"success": False, "message": "The requested application is not a recognized browser."}
                parsed = urlparse(url)
                if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
                    return {"success": False, "message": "The browser URL is invalid or not allowed."}
                args.append(url)
            process = subprocess.Popen(args, shell=False, close_fds=True)
            expected = {name.lower() for name in app.get("process_names", [])}
            deadline = time.monotonic() + 2.0
            found = False
            while time.monotonic() < deadline:
                for running in psutil.process_iter(["name"]):
                    try:
                        if (running.info.get("name") or "").lower() in expected:
                            found = True
                            break
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                if found or process.poll() is not None:
                    break
                time.sleep(0.1)
            if not found:
                return {"success": False, "message": f"{app_name} launch was requested, but its process could not be verified."}
            return {
                "success": True,
                "message": f"Launched {app.get('display_name', app_name)}" + (f" and opened {url}" if url else "") + "; its process started successfully.",
                "data": {"pid": process.pid, "app": app_name, "executable": args[0]},
            }
        except Exception as exc:
            return {
                "success": False,
                "message": f"❌ Failed to launch {app_name}: {exc}",
            }

    @staticmethod
    def _close_windows_by_title(title_substr: str) -> int:
        """Send WM_CLOSE to visible top-level windows whose title matches *title_substr*."""
        if not title_substr:
            return 0
        try:
            import ctypes
            user32 = ctypes.windll.user32
            WM_CLOSE = 0x0010
            target = title_substr.casefold().strip()
            closed = 0

            EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

            def _callback(hwnd, _lparam):
                nonlocal closed
                if not user32.IsWindowVisible(hwnd):
                    return True
                length = user32.GetWindowTextLengthW(hwnd)
                if length <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.casefold()
                if target in title and "argorn" not in title:
                    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    closed += 1
                return True

            user32.EnumWindows(EnumWindowsProc(_callback), 0)
            return closed
        except Exception:
            return 0

    def close_app(self, app_name: str) -> dict:
        """Terminate all running processes or windows matching the app name."""
        app = self._resolve_app(app_name)
        if app is None:
            return {
                "success": False,
                "message": (
                    f"'{app_name}' is not in ARGORN's approved app list. "
                    "I will only close pre-approved applications."
                ),
            }
        display = app.get("display_name", app_name)
        process_names = [n.lower() for n in app.get("process_names", [])]
        uwp_id = app.get("uwp_app_id", "")
        uwp_pkg_prefix = uwp_id.split("_")[0].casefold() if "_" in uwp_id else ""

        killed = []
        if process_names:
            for proc in psutil.process_iter(["name", "pid"]):
                try:
                    if proc.info["name"] and proc.info["name"].lower() in process_names:
                        proc.terminate()
                        killed.append(proc.info["name"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

        if not killed and (uwp_id or app.get("uwp_shortcut") or not process_names):
            # 1. Close matching UWP/Store/PWA top-level windows cleanly via WM_CLOSE
            closed_wins = self._close_windows_by_title(display)
            if not closed_wins and display.casefold() != app_name.casefold():
                closed_wins = self._close_windows_by_title(app_name)
            if closed_wins:
                return {
                    "success": True,
                    "message": f"✅ Closed {display} ({closed_wins} window(s)).",
                }
            # 2. Fallback: match UWP package path or app name in running process executables
            norm_target = _normalize_app_name(app_name)
            for proc in psutil.process_iter(["name", "exe", "pid"]):
                try:
                    pname = (proc.info.get("name") or "").casefold()
                    pexe = (proc.info.get("exe") or "").casefold()
                    if (uwp_pkg_prefix and uwp_pkg_prefix in pexe) or (
                        norm_target and norm_target in _normalize_app_name(pname)
                    ):
                        proc.terminate()
                        killed.append(proc.info["name"])
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass

        if killed:
            return {
                "success": True,
                "message": f"✅ Closed {display} (terminated {len(killed)} process(es)).",
            }
        return {
            "success": False,
            "message": f"⚠️ {display} does not appear to be running.",
        }

    def list_running_apps(self) -> list:
        """Return a list of APPROVED_APPS entries that are currently running."""
        running_names = {p.name().lower() for p in psutil.process_iter(["name"])}
        running = []
        seen_keys = set()
        app_registry = dict(APPROVED_APPS)
        app_registry.update(discover_installed_apps())
        for app_name, app in app_registry.items():
            for proc_name in app.get("process_names", []):
                if proc_name.lower() in running_names and app_name not in seen_keys:
                    running.append({"app": app_name, "process": proc_name})
                    seen_keys.add(app_name)
                    break
        return running
