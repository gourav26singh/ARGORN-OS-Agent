"""
AURIC Integration Test - Phase 9
Tests end-to-end pipeline without requiring API keys.
"""
import sys
sys.path.insert(0, 'd:/AURIC')

print("=" * 65)
print("AURIC Phase 9 — End-to-End Integration Test")
print("=" * 65)

# 1. Config
print("\n[1] Config...")
try:
    from config import config
    print(f"    threshold={config.CONFIDENCE_THRESHOLD}, provider={config.PRIMARY_PROVIDER}")
    print("    Config: OK")
except Exception as e:
    print(f"    Config: WARN - {e}")

# 2. Database
print("\n[2] SQLite Database...")
try:
    from memory.database import Database
    db = Database()
    db.initialize()
    print("    Database: OK - tables initialized")
except Exception as e:
    print(f"    Database: FAIL - {e}")

# 3. Conversation Memory
print("\n[3] Conversation Memory...")
try:
    from memory.conversation_memory import ConversationMemory
    mem = ConversationMemory()
    mem.add_exchange("hello", "Hi there!", "CHAT", 0.85)
    history = mem.get_recent(limit=1)
    print(f"    Memory: OK - stored and retrieved {len(history)} exchange(s)")
except Exception as e:
    print(f"    Memory: FAIL - {e}")

# 4. System Monitor (real readings)
print("\n[4] System Monitor (live readings)...")
try:
    from operations.system_monitor import SystemMonitor
    mon = SystemMonitor()
    cpu = mon.get_cpu_usage()
    ram = mon.get_ram_usage()
    disk = mon.get_disk_usage()
    print(f"    CPU: {cpu['percent']}% | RAM: {ram['used_gb']:.1f}/{ram['total_gb']:.1f}GB ({ram['percent']}%) | Disk: {disk['percent']}%")
    print("    SystemMonitor: OK")
except Exception as e:
    print(f"    SystemMonitor: FAIL - {e}")

# 5. ML Predict
print("\n[5] ML Intent Classifier...")
try:
    from neural_engine.predict import predict
    test_cases = [
        ("open chrome",    "OPEN_APP"),
        ("check my RAM",   "CHECK_RAM"),
        ("what time is it","GET_TIME"),
        ("create folder called work", "CREATE_FOLDER"),
        ("system status",  "SYSTEM_STATUS"),
    ]
    correct = 0
    for cmd, expected in test_cases:
        result = predict(cmd, threshold=0.20)
        ok = "✓" if result['intent'] == expected else "✗"
        print(f"    {ok} [{result['intent']:15s}] {result['confidence']:.2f}  \"{cmd}\"")
        if result['intent'] == expected:
            correct += 1
    print(f"    ML Classifier: {correct}/{len(test_cases)} correct")
except Exception as e:
    print(f"    ML Classifier: FAIL - {e}")

# 6. Orchestrator (offline mode — no API keys needed)
print("\n[6] Orchestrator (offline mode)...")
try:
    from core.orchestrator import Orchestrator
    orch = Orchestrator()
    result = orch.run("check my RAM")
    print(f"    Command: 'check my RAM'")
    print(f"    Intent: {result['intent']} | Confidence: {result['confidence']:.2f}")
    print(f"    Response: {result['response'][:80]}...")
    print("    Orchestrator: OK")
except Exception as e:
    print(f"    Orchestrator: FAIL - {e}")

# 7. Task Executor — CPU check
print("\n[7] Task Executor (direct)...")
try:
    from operations.task_executor import TaskExecutor
    from config import config
    ex = TaskExecutor(allowed_dirs=config.ALLOWED_DIRS)
    r = ex.execute({"action": "check_cpu", "params": {}})
    print(f"    CPU task: {r}")
    print("    TaskExecutor: OK")
except Exception as e:
    print(f"    TaskExecutor: FAIL - {e}")

# 8. File Manager security
print("\n[8] File Manager Security...")
try:
    from operations.file_manager import FileManager
    from config import config
    fm = FileManager(allowed_dirs=config.ALLOWED_DIRS)
    # Test delete requires confirmation
    r = fm.delete_file("d:/AURIC/README.md", confirmed=False)
    assert r.get("requires_confirmation") == True
    # Test path outside allowed dirs is blocked
    r2 = fm.delete_file("C:/Windows/System32/something.dll", confirmed=True)
    assert r2.get("success") == False
    print("    Delete confirmation gate: PASS")
    print("    Path security: PASS")
    print("    FileManager: OK")
except Exception as e:
    print(f"    FileManager: FAIL - {e}")

# 9. AI Provider Status (without API keys)
print("\n[9] AI Provider Manager (Live Config)...")
try:
    from ai_providers.provider_manager import ProviderManager
    pm = ProviderManager()
    status = pm.get_status()
    print(f"    Status: {status}")
    print("    ProviderManager: OK (graceful without keys)")
except Exception as e:
    print(f"    ProviderManager: FAIL - {e}")

# 10. Voice Controller
print("\n[10] Voice Controller...")
try:
    from voice.voice_controller import VoiceController
    vc = VoiceController()
    s = vc.get_status()
    print(f"    TTS: {s['tts_available']} | STT: {s['stt_available']} | Mic: {s['mic_available']}")
    print("    VoiceController: OK (graceful degradation)")
except Exception as e:
    print(f"    VoiceController: FAIL - {e}")

print("\n" + "=" * 65)
print("Integration Test Complete")
print("=" * 65)

