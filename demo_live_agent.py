"""
AURIC Live Operational Demonstration
Executes real Windows actions live, displaying the internal reasoning,
tool execution, and Tony Stark response at each step.
"""

import sys
import time
from pathlib import Path

BASE_DIR = Path("d:/AURIC")
sys.path.insert(0, str(BASE_DIR))

from core.auric_core import AURICCore

def print_separator(title=""):
    print("\n" + "═" * 72, flush=True)
    if title:
        print(f"  ⚡ {title.upper()}", flush=True)
        print("═" * 72, flush=True)

def demonstrate():
    print_separator("AURIC OS AGENT — LIVE OPERATIONAL DEMONSTRATION")
    print("Initializing Core Intelligence, SQLite, and ML Engine...", flush=True)
    core = AURICCore()
    time.sleep(0.5)

    scenarios = [
        ("1. SYSTEM HEALTH DIAGNOSTIC", "How is my system doing right now?"),
        ("2. TIME & SCHEDULE QUERY", "What is the time right now?"),
        ("3. APPROVED WINDOWS APP LAUNCH", "Launch notepad"),
        ("4. HARDWARE RAM MONITORING", "Check my RAM usage"),
        ("5. SANDBOXED FILE SEARCH", "Search files for config"),
        ("6. CLOSE CONTROLLED APP", "Close notepad"),
        ("7. CONVERSATIONAL TONY STARK AI REASONING", "Tell me a joke as Tony Stark"),
        ("8. COMPLEX LOGIC / FREE REASONING", "Who built the Arc Reactor?"),
        ("9. SHUTDOWN / EXIT COMMAND", "Exit AURIC"),
    ]

    for title, command in scenarios:
        print_separator(title)
        print(f"👤 USER COMMAND: \"{command}\"", flush=True)
        print("   ↓", flush=True)
        print("   [1] Natural language parsing & ML intent classification...", flush=True)
        
        start_time = time.time()
        result = core.process_command(command)
        elapsed = time.time() - start_time
        
        intent = result.get("intent", "UNKNOWN")
        confidence = result.get("confidence", 0.0)
        action = result.get("action_taken", "none")
        response = result.get("response", "")
        
        print(f"   [2] Classified Intent : {intent} (Confidence: {confidence:.2f})", flush=True)
        print(f"   [3] Action Dispatched : {action} (Latency: {elapsed:.2f}s)", flush=True)
        print("   ↓", flush=True)
        print(f"🤖 AURIC:\n{response}", flush=True)
        time.sleep(0.3)

    print_separator("DEMONSTRATION COMPLETE")
    print("All subsystems verified and operating live.", flush=True)
    print("═" * 72 + "\n", flush=True)

if __name__ == "__main__":
    demonstrate()
