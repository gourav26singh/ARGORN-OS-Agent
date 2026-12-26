"""
AURIC - File Manager
Provides safe file and folder operations restricted to allowed directories.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import List


class FileManager:
    """Handles file/folder operations within configured allowed directories."""

    def __init__(self, allowed_dirs: List[str] = None):
        if allowed_dirs is None:
            # Fallback: import from config
            try:
                import config
                allowed_dirs = config.ALLOWED_DIRS
            except Exception:
                allowed_dirs = [str(Path.home())]
        self.allowed_dirs: List[str] = [os.path.normcase(os.path.realpath(d)) for d in allowed_dirs]

    # ------------------------------------------------------------------
    # Path validation helpers
    # ------------------------------------------------------------------

    def _is_allowed(self, path: str) -> bool:
        """Return True if path is within one of the allowed directories."""
        norm = os.path.normcase(os.path.realpath(path))
        for allowed in self.allowed_dirs:
            try:
                if os.path.commonpath([norm, allowed]) == allowed:
                    return True
            except ValueError:
                continue
        return False

    def _guard(self, *paths: str) -> dict | None:
        """Return an error dict if any path is outside allowed dirs, else None."""
        for p in paths:
            if not self._is_allowed(p):
                return {
                    "success": False,
                    "message": (
                        f"🚫 Access denied: '{p}' is outside ARGORN's allowed directories. "
                        "Only approved locations can be accessed."
                    ),
                }
        return None

    @staticmethod
    def _folder_name_key(name: str) -> str:
        """Compare spoken folder names while ignoring spaces and punctuation."""
        import re
        return re.sub(r"[^a-z0-9]", "", name.casefold())

    @classmethod
    def _folder_names_match(cls, left: str, right: str) -> bool:
        """Match punctuation differences and common singular/plural speech."""
        def variants(name: str) -> set[str]:
            key = cls._folder_name_key(name)
            options = {key}
            if key.endswith("s") and len(key) > 3:
                options.add(key[:-1])
            if key.endswith("ies") and len(key) > 4:
                options.add(key[:-3] + "y")
            return options
        return bool(variants(left) & variants(right))

    def _match_folder_name(self, requested_path: str) -> tuple[str | None, list[str]]:
        """Resolve a spoken name to one uniquely matching folder in its parent."""
        requested = Path(requested_path)
        parent = requested.parent
        if not parent.is_dir():
            return None, []
        matches = []
        try:
            for child in parent.iterdir():
                if child.is_dir() and self._folder_names_match(child.name, requested.name):
                    matches.append(str(child))
        except OSError:
            return None, []
        if len(matches) == 1:
            return matches[0], matches
        return None, matches

    def open_named_folder(self, name: str, open_with: str | None = None) -> dict:
        """Open a matching folder across C:\\, D:\\, and common user roots (depth <= 3)."""
        requested = str(name or "").strip().strip('"')
        if not requested:
            return {"success": False, "message": "Please say which folder to open."}

        # Direct path check first
        if re.match(r"^[a-zA-Z]:[\\/]", requested) and os.path.isdir(requested):
            return self.open_folder(requested, open_with=open_with)

        roots = [
            str(Path.home() / "Desktop"),
            str(Path.home() / "Documents"),
            str(Path.home() / "Downloads"),
            str(Path.home()),
        ]
        try:
            import config
            roots.append(str(Path(config.BASE_DIR).anchor))
        except Exception:
            pass
        for drive in ("C:\\", "D:\\"):
            if os.path.isdir(drive):
                roots.append(drive)

        ignore_dirs = {
            "windows", "program files", "program files (x86)", "programdata",
            "$recycle.bin", "system volume information", "appdata",
            "venv", ".venv", ".git", "node_modules", "__pycache__", ".pytest_cache",
            "recovery", "perflogs", "msocache",
        }

        matches = []
        seen_matches = set()
        seen_roots = set()
        all_candidates: list[tuple[str, str]] = []  # (normalized_name, full_path)
        req_key = self._folder_name_key(requested)

        def _scan_dir(current: Path, depth: int) -> None:
            if depth > 3 or len(matches) >= 8:
                return
            try:
                for child in current.iterdir():
                    if not child.is_dir():
                        continue
                    low = child.name.casefold()
                    if low in ignore_dirs or low.startswith("."):
                        continue
                    full_str = str(child)
                    norm_full = os.path.normcase(os.path.realpath(full_str))
                    if self._folder_names_match(child.name, requested):
                        if norm_full not in seen_matches:
                            seen_matches.add(norm_full)
                            matches.append(full_str)
                    else:
                        all_candidates.append((self._folder_name_key(child.name), full_str))
                    if depth < 3:
                        _scan_dir(child, depth + 1)
            except OSError:
                return

        for root_name in roots:
            if not root_name:
                continue
            root = os.path.normcase(os.path.realpath(root_name))
            if root in seen_roots or not self._is_allowed(root) or not os.path.isdir(root):
                continue
            seen_roots.add(root)
            _scan_dir(Path(root), 1)

        if len(matches) == 1:
            return self.open_folder(matches[0], open_with=open_with)
        if matches:
            # Prefer shallower path or exact name match if multiple exist
            exact = [m for m in matches if Path(m).name.casefold() == requested.casefold()]
            if len(exact) == 1:
                return self.open_folder(exact[0], open_with=open_with)
            # Pick shortest path (closest to drive/user root) when duplicates are nested
            best = min(matches, key=lambda p: (len(Path(p).parts), len(p)))
            return self.open_folder(best, open_with=open_with)

        # Fuzzy fallback for mispronounced folder names
        if req_key and len(req_key) >= 4 and all_candidates:
            import difflib
            keys = [k for k, _ in all_candidates if k]
            close = difflib.get_close_matches(req_key, keys, n=1, cutoff=0.80)
            if close:
                for k, path in all_candidates:
                    if k == close[0]:
                        return self.open_folder(path, open_with=open_with)

        return {"success": False, "message": f"No installed app or folder named '{requested}' was found."}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search_files(self, query: str, directory: str = None) -> List[str]:
        """Search for files whose names contain *query* (case-insensitive)."""
        search_roots = []
        if directory:
            if not self._is_allowed(directory):
                return []
            search_roots = [directory]
        else:
            # Default to active workspace and user Documents for fast, relevant searches
            try:
                import config
                search_roots = [str(config.BASE_DIR), str(Path.home() / "Documents")]
            except Exception:
                search_roots = [str(Path.home() / "Documents")]

        results: List[str] = []
        query_lower = query.lower()
        ignore_dirs = {".git", "venv", "node_modules", "appdata", "__pycache__", ".pytest_cache"}

        for root in search_roots:
            if not os.path.isdir(root):
                continue
            for dirpath, dirs, files in os.walk(root):
                # Prune heavyweight subdirectories in-place
                dirs[:] = [d for d in dirs if d.lower() not in ignore_dirs and not d.startswith(".")]
                for fname in files:
                    if query_lower in fname.lower():
                        results.append(os.path.join(dirpath, fname))
                        if len(results) >= 20:
                            return results
        return results

    def open_file(self, file_path: str) -> dict:
        """Open a file with its default application (Windows)."""
        err = self._guard(file_path)
        if err:
            return err
        if not os.path.isfile(file_path):
            return {"success": False, "message": f"File not found: '{file_path}'"}
        try:
            os.startfile(file_path)  # type: ignore[attr-defined]
            return {"success": True, "message": f"✅ Opened file: {file_path}"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to open file: {exc}"}

    def open_folder(self, folder_path: str, open_with: str | None = None) -> dict:
        """Open a folder in Windows Explorer or in VS Code."""
        folder_path = os.path.expandvars(os.path.expanduser(str(folder_path or "").strip().strip('"')))
        if not folder_path:
            return {"success": False, "message": "Please provide a folder name or path."}
        err = self._guard(folder_path)
        if err:
            return err
        if not os.path.isdir(folder_path):
            # If a bare folder name (or non-existent relative path) was given, search C:\ and D:\
            if not re.match(r"^[a-zA-Z]:[\\/]", folder_path):
                return self.open_named_folder(folder_path, open_with=open_with)
            matched, candidates = self._match_folder_name(folder_path)
            if matched:
                folder_path = matched
            elif candidates:
                options = ", ".join(f"'{Path(path).name}'" for path in candidates[:5])
                return {"success": False, "message": f"The spoken folder name is ambiguous. Matching folders: {options}."}
            else:
                # Fall back to searching C:\ and D:\ by leaf folder name
                leaf_res = self.open_named_folder(Path(folder_path).name, open_with=open_with)
                if leaf_res.get("success"):
                    return leaf_res
                return {"success": False, "message": f"Folder not found: '{folder_path}'"}
        err = self._guard(folder_path)
        if err:
            return err
        try:
            if open_with and open_with.lower() in {"vscode", "vs code", "code", "visual studio code"}:
                from operations.app_controller import AppController
                app = AppController()._resolve_app("vscode")
                exe = app.get("cmd") if app else None
                if exe and (os.path.isfile(exe) or shutil.which(exe)):
                    resolved_exe = exe if os.path.isfile(exe) else shutil.which(exe)
                    subprocess.Popen([resolved_exe, folder_path], shell=False, close_fds=True)
                    return {"success": True, "message": f"✅ Opened folder in VS Code: {folder_path}"}
                return {"success": False, "message": "VS Code executable was not found on this system."}
            subprocess.Popen(["explorer.exe", folder_path])
            return {"success": True, "message": f"✅ Opened folder: {folder_path}"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to open folder: {exc}"}

    def create_folder(self, path: str, name: str) -> dict:
        """Create a new folder named *name* inside *path*."""
        full_path = os.path.join(path, name)
        err = self._guard(full_path)
        if err:
            return err
        try:
            os.makedirs(full_path, exist_ok=True)
            return {"success": True, "message": f"✅ Folder created: {full_path}"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to create folder: {exc}"}

    def copy_file(self, src: str, dst: str) -> dict:
        """Copy a file from src to dst."""
        err = self._guard(src, dst)
        if err:
            return err
        if not os.path.isfile(src):
            return {"success": False, "message": f"Source file not found: '{src}'"}
        try:
            shutil.copy2(src, dst)
            return {"success": True, "message": f"✅ Copied '{src}' → '{dst}'"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to copy file: {exc}"}

    def move_file(self, src: str, dst: str) -> dict:
        """Move a file from src to dst."""
        err = self._guard(src, dst)
        if err:
            return err
        if not os.path.isfile(src):
            return {"success": False, "message": f"Source file not found: '{src}'"}
        try:
            shutil.move(src, dst)
            return {"success": True, "message": f"✅ Moved '{src}' → '{dst}'"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to move file: {exc}"}

    def delete_file(self, file_path: str, confirmed: bool = False) -> dict:
        """
        Delete a file.  ALWAYS requires explicit confirmation.

        If confirmed=False (default), returns a confirmation prompt.
        Only deletes when confirmed=True.
        """
        err = self._guard(file_path)
        if err:
            return err
        if not os.path.isfile(file_path):
            return {"success": False, "message": f"File not found: '{file_path}'"}
        if not confirmed:
            return {
                "requires_confirmation": True,
                "message": (
                    f"⚠️ Are you sure you want to permanently delete:\n"
                    f"  '{file_path}'\n"
                    "This action cannot be undone. Reply 'yes' to confirm."
                ),
            }
        try:
            os.remove(file_path)
            return {"success": True, "message": f"🗑️ Deleted: '{file_path}'"}
        except Exception as exc:
            return {"success": False, "message": f"❌ Failed to delete file: {exc}"}
