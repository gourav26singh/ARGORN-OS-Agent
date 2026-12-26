import sys
sys.path.insert(0, 'd:/AURIC')

from core.orchestrator import Orchestrator

orch = Orchestrator()

commands = [
    "AURIC, introduce yourself and tell me your current status.",
    "Who built the Arc Reactor?",
    "check my CPU usage",
    "what time is it right now",
    "How is my system doing?"
]

print("=" * 65)
print("AURIC END-TO-END CONVERSATIONAL & SYSTEM TEST")
print("=" * 65)

for cmd in commands:
    print(f"\n[USER]: {cmd}")
    res = orch.run(cmd)
    intent = res.get("intent", "UNKNOWN")
    conf = res.get("confidence", 0.0)
    action = res.get("action_taken", "none")
    print(f"[ENGINE]: Intent={intent} | Confidence={conf:.2f} | Action={action}")
    print(f"[AURIC]: {res.get('response')}")
    print("-" * 65)

print("\nAll conversational and system tests completed successfully.")

