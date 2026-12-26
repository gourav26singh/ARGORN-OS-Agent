"""
AURIC - Command Validator
Validates action/params pairs before execution to prevent unsafe operations.
"""

import os


# Actions that are blocked entirely (no shell execution)
_BLOCKED_ACTIONS = {
    "shell",
    "exec",
    "execute_shell",
    "run_command",
    "subprocess",
    "eval",
    "system",
}

# Params keys that should never contain shell-like content
_DANGEROUS_SEQUENCES = ["..", "&&", "||", ";", "|", ">", "<", "`", "$"]


class CommandValidator:
    """
    Validates task action/params before they reach the executor.

    Rules enforced:
    - Block arbitrary shell execution actions.
    - Block path traversal sequences (..).
    - Block absolute paths outside allowed directories.
    - Block dangerous shell meta-characters in param values.
    """

    def __init__(self, allowed_dirs: list[str] = None):
        if allowed_dirs is None:
            try:
                import config
                allowed_dirs = config.ALLOWED_DIRS
            except Exception:
                allowed_dirs = []
        self._allowed = [os.path.normcase(os.path.abspath(d)) for d in allowed_dirs]

    def validate(self, action: str, params: dict) -> dict:
        """
        Validate an action and its parameters.

        Returns:
            {"valid": bool, "reason": str}
        """
        # 1. Block forbidden actions
        if action.lower() in _BLOCKED_ACTIONS:
            return {
                "valid": False,
                "reason": f"Action '{action}' is blocked for security reasons.",
            }

        # 2. Validate param values
        for key, value in (params or {}).items():
            if not isinstance(value, str):
                continue

            # Block path traversal
            if ".." in value:
                return {
                    "valid": False,
                    "reason": f"Path traversal detected in parameter '{key}'.",
                }

            # Block shell meta-characters in path-like params
            path_like_keys = {"file_path", "folder_path", "src", "dst", "path", "directory"}
            if key in path_like_keys:
                for seq in ["&&", "||", ";", "|", ">", "<", "`"]:
                    if seq in value:
                        return {
                            "valid": False,
                            "reason": (
                                f"Dangerous character sequence '{seq}' detected "
                                f"in parameter '{key}'."
                            ),
                        }

                # Block absolute paths outside allowed dirs
                if os.path.isabs(value):
                    norm = os.path.normcase(os.path.abspath(value))
                    if self._allowed and not any(
                        norm.startswith(a) for a in self._allowed
                    ):
                        return {
                            "valid": False,
                            "reason": (
                                f"Path '{value}' in parameter '{key}' is outside "
                                "ARGORN's allowed directories."
                            ),
                        }

        return {"valid": True, "reason": "OK"}
