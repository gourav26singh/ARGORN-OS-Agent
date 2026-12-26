"""
AURIC — Autonomous Universal Reasoning & Interaction Controller
Main Application Entry Point.
"""

import sys
from pathlib import Path

# Ensure root directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

AURIC_BANNER = r"""
    █████╗ ██████╗  ██████╗  ██████╗ ██████╗ ███╗   ██╗
   ██╔══██╗██╔══██╗██╔════╝ ██╔═══██╗██╔══██╗████╗  ██║
   ███████║██████╔╝██║  ███╗██║   ██║██████╔╝██╔██╗ ██║
   ██╔══██║██╔══██╗██║   ██║██║   ██║██╔══██╗██║╚██╗██║
   ██║  ██║██║  ██║╚██████╔╝╚██████╔╝██║  ██║██║ ╚████║
   ╚═╝  ╚═╝╚═╝  ╚═╝ ╚═════╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═══╝
   ARGORN — Autonomous Reasoning, Guidance, Orchestration & Response Network
"""


def verify_python_version():
    """Ensure Python >= 3.10."""
    if sys.version_info < (3, 10):
        print(f"[FATAL] AURIC requires Python 3.10 or higher. Found Python {sys.version.split()[0]}")
        sys.exit(1)


def main() -> int:
    verify_python_version()
    print(AURIC_BANNER)

    try:
        import config
        app_version = getattr(config, "APP_VERSION", "0.1.0-alpha")
        provider = getattr(config, "PRIMARY_PROVIDER", "groq")
        print(f"  Version: {app_version} | Primary Provider: {provider.upper()}")
        print("  Starting ARGORN Desktop Command Center...\n")
    except Exception as e:
        print(f"  [Notice] Initializing default configuration ({e})")

    # Launch PySide6 Desktop UI
    try:
        from desktop.app import AURICApp
        app = AURICApp()
        return app.run()
    except ImportError as ie:
        print(f"[ERROR] Failed to import GUI components: {ie}")
        print("Please ensure PySide6 is installed in the active environment.")
        return 1
    except Exception as exc:
        print(f"[FATAL] AURIC Desktop Application crashed: {exc}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
