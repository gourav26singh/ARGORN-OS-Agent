"""
AURIC - Permissions Manager
Validates file paths and app names against AURIC's security policy.
"""

import os


# Actions that always require explicit user confirmation
_CONFIRMATION_REQUIRED = {"delete_file", "DELETE_FILE", "delete"}


class PermissionsManager:
    """
    Centralised security policy for AURIC operations.

    Uses allowed_dirs from config (or supplied list) and APPROVED_APPS
    from AppController to gate all file and app operations.
    """

    def __init__(self, allowed_dirs: list[str] = None):
        if allowed_dirs is None:
            try:
                import config
                allowed_dirs = config.ALLOWED_DIRS
            except Exception:
                allowed_dirs = []
        self._allowed = [os.path.normcase(os.path.realpath(d)) for d in allowed_dirs]

    def is_path_allowed(self, path: str) -> bool:
        """Return True if *path* is within one of the configured allowed directories."""
        try:
            norm = os.path.normcase(os.path.realpath(path))
            for allowed in self._allowed:
                try:
                    if os.path.commonpath([norm, allowed]) == allowed:
                        return True
                except ValueError:
                    continue
            return False
        except Exception:
            return False

    def validate_app_name(self, app_name: str) -> bool:
        """Allow built-in aliases and apps found in Windows' installed-app sources."""
        try:
            from operations.app_controller import AppController
            return AppController()._resolve_app(app_name) is not None
        except Exception:
            return False

    def requires_confirmation(self, action: str) -> bool:
        """Return True if *action* mandates explicit user confirmation before execution."""
        return action in _CONFIRMATION_REQUIRED
