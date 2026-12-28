"""
operations/messaging_controller.py
Safe WhatsApp and Instagram messaging controller for ARGORN.
- WhatsApp: whatsapp://send?phone=...&text=... deep link + window wait + focus check + Enter
- Instagram: https://ig.me/m/<username> + window wait + focus check + clipboard paste + Enter
- Supports dry-run mode and strict window-focus verification before typing/sending.
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import socket
import time
import urllib.parse
from typing import Any, Dict, Optional

logger = logging.getLogger("ARGORN.Messaging")


def _check_internet(timeout: float = 2.5) -> bool:
    """Quick connectivity check without paid or external APIs."""
    try:
        with socket.create_connection(("1.1.1.1", 443), timeout=timeout):
            return True
    except OSError:
        return False


def _get_foreground_window_title() -> str:
    """Return the active foreground window title on Windows."""
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return ""
        return (win32gui.GetWindowText(hwnd) or "").strip()
    except Exception:
        return ""


def _set_clipboard_text(text: str) -> bool:
    """Copy *text* to the Windows clipboard safely."""
    try:
        import win32clipboard
        import win32con
        win32clipboard.OpenClipboard()
        try:
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardData(win32con.CF_UNICODETEXT, text)
        finally:
            win32clipboard.CloseClipboard()
        return True
    except Exception as exc:
        logger.warning("Clipboard write failed: %s", exc)
        return False


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", _KEYBDINPUT), ("padding", ctypes.c_ubyte * 28)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("union", _INPUT_UNION)]


def _send_key_combo(vk_codes: list[int]) -> None:
    """Press and release a key or key combination via Win32 SendInput with scan codes."""
    INPUT_KEYBOARD = 1
    KEYEVENTF_KEYUP = 0x0002
    user32 = ctypes.windll.user32
    inputs = []
    for vk in vk_codes:
        scan = user32.MapVirtualKeyW(vk, 0)
        inp = _INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=0, time=0, dwExtraInfo=None)
        inputs.append(inp)
    for vk in reversed(vk_codes):
        scan = user32.MapVirtualKeyW(vk, 0)
        inp = _INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = _KEYBDINPUT(wVk=vk, wScan=scan, dwFlags=KEYEVENTF_KEYUP, time=0, dwExtraInfo=None)
        inputs.append(inp)
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def _paste_and_send(text: str) -> bool:
    """Paste *text* from clipboard (Ctrl+V) and press Enter."""
    VK_CONTROL = 0x11
    VK_V = 0x56
    VK_RETURN = 0x0D
    if not _set_clipboard_text(text):
        return False
    _send_key_combo([VK_CONTROL, VK_V])
    time.sleep(0.15)
    _send_key_combo([VK_RETURN])
    return True


def _press_enter() -> None:
    VK_RETURN = 0x0D
    _send_key_combo([VK_RETURN])


def _click_whatsapp_voice_call() -> bool:
    """
    Locate and invoke the Voice Call button in the active WhatsApp window
    using Windows UI Automation (no blind coordinate guessing).
    """
    try:
        import win32gui
        import comtypes.client
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient

        hwnd = win32gui.GetForegroundWindow()
        if not hwnd or "whatsapp" not in (win32gui.GetWindowText(hwnd) or "").casefold():
            return False

        uia = comtypes.client.CreateObject(UIAutomationClient.CUIAutomation)
        search_hwnds = [hwnd]
        win32gui.EnumChildWindows(hwnd, lambda ch, _: search_hwnds.append(ch) or True, None)
        btn_cond = uia.CreatePropertyCondition(
            UIAutomationClient.UIA_ControlTypePropertyId,
            UIAutomationClient.UIA_ButtonControlTypeId,
        )

        for target_hwnd in search_hwnds:
            try:
                root = uia.ElementFromHandle(target_hwnd)
                btns = root.FindAll(UIAutomationClient.TreeScope_Descendants, btn_cond)
                for i in range(btns.Length):
                    btn = btns.GetElement(i)
                    name = (btn.CurrentName or "").casefold()
                    aid = (btn.CurrentAutomationId or "").casefold()
                    combined = f"{name} {aid}"
                    if "video" in combined:
                        continue
                    if any(k in combined for k in ("voice call", "audio call", "audiocall", "voicecall")):
                        try:
                            inv = btn.GetCurrentPattern(UIAutomationClient.UIA_InvokePatternId)
                            inv.QueryInterface(UIAutomationClient.IUIAutomationInvokePattern).Invoke()
                            return True
                        except Exception:
                            rect = btn.CurrentBoundingRectangle
                            if rect.right > rect.left and rect.bottom > rect.top:
                                cx = (rect.left + rect.right) // 2
                                cy = (rect.top + rect.bottom) // 2
                                user32 = ctypes.windll.user32
                                user32.SetCursorPos(cx, cy)
                                user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
                                time.sleep(0.03)
                                user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
                                return True
            except Exception:
                continue
        return False
    except Exception as exc:
        logger.debug("UIA WhatsApp call button lookup failed: %s", exc)
        return False


class MessagingController:
    """Handles WhatsApp and Instagram open/send operations safely."""

    def __init__(self, dry_run: Optional[bool] = None):
        if dry_run is None:
            try:
                import config
                dry_run = bool(getattr(config, "MESSAGING_DRY_RUN", False))
            except Exception:
                dry_run = False
        self.dry_run = dry_run

    @staticmethod
    def build_whatsapp_url(phone: str, text: str) -> str:
        digits = re.sub(r"[^\d]", "", phone or "")
        encoded = urllib.parse.quote(text or "", safe="")
        return f"whatsapp://send?phone={digits}&text={encoded}"

    @staticmethod
    def build_instagram_url(username: str) -> str:
        clean_user = (username or "").strip().lstrip("@")
        return f"https://ig.me/m/{urllib.parse.quote(clean_user, safe='._')}"

    @staticmethod
    def wait_for_window(keywords: tuple[str, ...], timeout: float = 12.0, poll_interval: float = 0.25) -> tuple[bool, str]:
        """
        Poll the foreground window title until one of *keywords* appears or *timeout* expires.
        Avoids blind fixed sleeps.
        """
        deadline = time.monotonic() + timeout
        last_title = ""
        while time.monotonic() < deadline:
            title = _get_foreground_window_title()
            if title:
                last_title = title
                low = title.casefold()
                if any(k.casefold() in low for k in keywords if k):
                    return True, title
            time.sleep(poll_interval)
        return False, last_title

    def open_app(self, app: str) -> Dict[str, Any]:
        """Open WhatsApp or Instagram."""
        from operations.app_controller import AppController
        ac = AppController()
        if ac._resolve_app(app) is None:
            return {
                "success": False,
                "message": f"{app.title()} is not installed on this system.",
            }
        if self.dry_run:
            return {
                "success": True,
                "dry_run": True,
                "message": f"[Dry Run] Would open {app.title()}.",
            }
        res = ac.open_app(app)
        if not res.get("success"):
            return {"success": False, "message": f"{app.title()} could not be opened."}
        return res

    def send_message(
        self,
        app: str,
        contact: Dict[str, Any],
        text: str,
        dry_run: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """
        Send *text* to a single *contact* on *app* ('whatsapp' or 'instagram').
        """
        is_dry = self.dry_run if dry_run is None else dry_run
        app_low = (app or "").strip().lower()
        name = str(contact.get("name") or "").strip()
        msg_text = (text or "").strip()

        if not name or not msg_text:
            return {"success": False, "message": "Contact name and message text are both required."}

        if app_low == "whatsapp":
            phone = str(contact.get("phone") or "").strip()
            digits = re.sub(r"[^\d]", "", phone)
            if len(digits) < 8:
                return {
                    "success": False,
                    "message": f"{name} does not have a valid phone number with country code in contacts.json.",
                }
            url = self.build_whatsapp_url(phone, msg_text)
            if is_dry:
                return {
                    "success": True,
                    "dry_run": True,
                    "app": "whatsapp",
                    "url": url,
                    "recipient": name,
                    "text": msg_text,
                    "message": f"[Dry Run] WhatsApp message ready for {name}: '{msg_text}'",
                }
            if not _check_internet():
                return {"success": False, "message": "No internet connection. Please connect and try again."}

            from operations.app_controller import AppController
            if AppController()._resolve_app("whatsapp") is None:
                return {"success": False, "message": "WhatsApp is not installed on this system."}

            try:
                os.startfile(url)  # type: ignore[attr-defined]
            except Exception as exc:
                return {"success": False, "message": f"Failed to open WhatsApp chat: {type(exc).__name__}."}

            focused, title = self.wait_for_window(("whatsapp",), timeout=12.0)
            if not focused:
                return {
                    "success": False,
                    "message": "WhatsApp window did not come into focus. Please check the chat and send manually.",
                }
            if any(w in title.casefold() for w in ("link a device", "log in", "login", "qr")):
                return {
                    "success": False,
                    "message": "WhatsApp is not logged in. Please log in and send manually.",
                }

            # Allow WhatsApp Desktop deep-link to finish loading & focusing the chat input box
            settle_deadline = time.monotonic() + 1.2
            while time.monotonic() < settle_deadline:
                if "whatsapp" not in _get_foreground_window_title().casefold():
                    return {
                        "success": False,
                        "message": "WhatsApp lost focus before sending. Please send the message manually.",
                    }
                time.sleep(0.2)

            # Re-verify WhatsApp is still in focus right before pressing Enter
            current_title = _get_foreground_window_title()
            if "whatsapp" not in current_title.casefold():
                return {
                    "success": False,
                    "message": "WhatsApp lost focus before sending. Please send the message manually.",
                }

            _press_enter()
            return {
                "success": True,
                "app": "whatsapp",
                "recipient": name,
                "message": f"Sent WhatsApp message to {name}.",
            }

        if app_low == "instagram":
            username = str(contact.get("instagram") or "").strip().lstrip("@")
            if not username:
                return {
                    "success": False,
                    "message": f"{name} does not have an Instagram username in contacts.json.",
                }
            url = self.build_instagram_url(username)
            if is_dry:
                return {
                    "success": True,
                    "dry_run": True,
                    "app": "instagram",
                    "url": url,
                    "recipient": name,
                    "text": msg_text,
                    "message": f"[Dry Run] Instagram message ready for {name} (@{username}): '{msg_text}'",
                }
            if not _check_internet():
                return {"success": False, "message": "No internet connection. Please connect and try again."}

            # Prefer installed Windows Instagram app if available
            from operations.app_controller import AppController
            if AppController()._resolve_app("instagram") is not None:
                launch_res = AppController().open_app("instagram")
                if not launch_res.get("success"):
                    return {"success": False, "message": "Could not open the installed Instagram app."}
                focused, title = self.wait_for_window(("instagram",), timeout=12.0)
                if not focused:
                    return {
                        "success": False,
                        "message": "Instagram app did not come into focus. Please open it and send manually.",
                    }
                if any(w in title.casefold() for w in ("log in", "login", "sign up")):
                    return {
                        "success": False,
                        "message": "Instagram is not logged in. Please log in and send manually.",
                    }
                _set_clipboard_text(msg_text)
                return {
                    "success": True,
                    "app": "instagram",
                    "recipient": name,
                    "message": (
                        f"Opened Instagram app and copied your message for {name} (@{username}) "
                        "to the clipboard. Open their chat and press Ctrl+V to send."
                    ),
                }

            from operations.browser_controller import BrowserController
            open_res = BrowserController().open_website(url)
            if not open_res.get("success"):
                return {"success": False, "message": "Could not open Instagram chat in the browser."}

            focused, title = self.wait_for_window(("instagram", username, name), timeout=14.0)
            if not focused:
                return {
                    "success": False,
                    "message": "Instagram chat did not come into focus. Please send the message manually.",
                }
            if any(w in title.casefold() for w in ("log in", "login", "sign up")):
                return {
                    "success": False,
                    "message": "Instagram is not logged in. Please log in and send manually.",
                }

            # Allow Instagram chat input box to finish rendering, verifying focus throughout
            settle_deadline = time.monotonic() + 1.0
            while time.monotonic() < settle_deadline:
                low_cur = _get_foreground_window_title().casefold()
                if not any(k in low_cur for k in ("instagram", username.casefold(), name.casefold())):
                    return {
                        "success": False,
                        "message": "Instagram chat lost focus before typing. Please send manually.",
                    }
                time.sleep(0.2)

            # Verify focus before pasting and pressing Enter
            current_title = _get_foreground_window_title()
            low_cur = current_title.casefold()
            if not any(k in low_cur for k in ("instagram", username.casefold(), name.casefold())):
                return {
                    "success": False,
                    "message": "Instagram chat lost focus before typing. Please send manually.",
                }

            if not _paste_and_send(msg_text):
                return {
                    "success": False,
                    "message": "Could not paste the message. Please type and send manually.",
                }
            return {
                "success": True,
                "app": "instagram",
                "recipient": name,
                "message": f"Sent Instagram message to {name}.",
            }

        return {"success": False, "message": f"Unsupported messaging app: '{app}'."}

    def call_whatsapp(
        self,
        contact: Dict[str, Any],
        dry_run: Optional[bool] = None,
    ) -> Dict[str, Any]:
        """Start a WhatsApp voice call with *contact* safely (or dry-run)."""
        is_dry = self.dry_run if dry_run is None else dry_run
        name = str(contact.get("name") or "").strip()
        phone = str(contact.get("phone") or "").strip()
        digits = re.sub(r"[^\d]", "", phone)
        if len(digits) < 8:
            return {
                "success": False,
                "message": f"{name} does not have a valid phone number with country code in contacts.json.",
            }
        url = f"whatsapp://send?phone={digits}"
        if is_dry:
            return {
                "success": True,
                "dry_run": True,
                "app": "whatsapp",
                "action": "call",
                "recipient": name,
                "url": url,
                "message": f"[Dry Run] WhatsApp voice call ready for {name}.",
            }
        if not _check_internet():
            return {"success": False, "message": "No internet connection. Please connect and try again."}

        from operations.app_controller import AppController
        if AppController()._resolve_app("whatsapp") is None:
            return {"success": False, "message": "WhatsApp is not installed on this system."}

        try:
            os.startfile(url)  # type: ignore[attr-defined]
        except Exception as exc:
            return {"success": False, "message": f"Failed to open WhatsApp chat: {type(exc).__name__}."}

        focused, title = self.wait_for_window(("whatsapp",), timeout=12.0)
        if not focused:
            return {
                "success": False,
                "message": "WhatsApp window did not come into focus. Please place the call manually.",
            }
        if any(w in title.casefold() for w in ("link a device", "log in", "login", "qr")):
            return {
                "success": False,
                "message": "WhatsApp is not logged in. Please log in and call manually.",
            }

        # Wait briefly for chat header buttons to render, then invoke Voice Call via UIA
        settle_deadline = time.monotonic() + 2.5
        while time.monotonic() < settle_deadline:
            if "whatsapp" not in _get_foreground_window_title().casefold():
                return {
                    "success": False,
                    "message": "WhatsApp lost focus before calling. Please place the call manually.",
                }
            if _click_whatsapp_voice_call():
                return {
                    "success": True,
                    "app": "whatsapp",
                    "action": "call",
                    "recipient": name,
                    "message": f"Calling {name} on WhatsApp.",
                }
            time.sleep(0.35)

        return {
            "success": True,
            "app": "whatsapp",
            "action": "call",
            "recipient": name,
            "message": f"Opened {name}'s WhatsApp chat, but couldn't locate the Voice Call button automatically. Please click Call manually.",
        }
