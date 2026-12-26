"""Focused regressions for the chat, tool, persistence, and voice paths."""

import os
from contextlib import contextmanager
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(scope="module")
def app():
    from PySide6.QtWidgets import QApplication
    instance = QApplication.instance() or QApplication([])
    return instance


def test_chat_send_submits_message(app):
    from desktop.components.chat_widget import ChatWidget
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    widget = ChatWidget()
    received = []
    widget.message_sent.connect(received.append)
    widget.input_edit.setPlainText("Hello, AURIC.")
    widget._send_message()
    assert received == ["Hello, AURIC."]
    widget.input_edit.setPlainText("What time is it?")
    QTest.keyClick(widget.input_edit, Qt.Key_Return, Qt.ControlModifier)
    assert received[-1] == "What time is it?"
    widget.set_processing(True)
    assert widget.send_btn.isEnabled()
    assert widget.input_edit.isEnabled()
    assert "queued" in widget.processing_label.text().lower()
    widget.input_edit.setPlainText("Open Chrome")
    widget._send_message()
    assert received[-1] == "Open Chrome"
    widget.set_processing(False)
    assert widget.send_btn.isEnabled()


def test_orchestrator_chat_answer_and_persistence():
    from core.orchestrator import Orchestrator

    memory = Mock()
    ai = Mock()
    ai.reason.return_value = "Hello."
    orchestrator = Orchestrator(ai_reasoning=ai, database=object())
    orchestrator._memory = memory
    result = orchestrator.run("Hello, AURIC.")
    assert result["response"] == "Hello."
    ai.reason.assert_called_once()
    memory.add_exchange.assert_called_once()


def test_orchestrator_does_not_report_failed_tool_as_success():
    from core.orchestrator import Orchestrator
    orchestrator = Orchestrator(persistence_enabled=False)
    orchestrator._classify_intent = lambda _text: {"intent": "OPEN_APP", "confidence": 1.0}
    orchestrator._executor = Mock(execute=Mock(return_value={"success": False, "message": "not found"}))
    result = orchestrator.run("Open Chrome")
    assert result["status"] == "failed"
    assert "not found" in result["response"]


def test_provider_failure_is_clear_and_falls_back():
    from ai_providers.provider_manager import ProviderManager

    manager = ProviderManager(primary="groq", fallback="gemini")
    manager._providers["groq"] = Mock(is_available=Mock(return_value=True), generate=Mock(return_value="[Groq API error 401]"))
    manager._providers["gemini"] = Mock(is_available=Mock(return_value=True), generate=Mock(return_value="Gemini answer"))
    assert manager.get_response("hello") == "Gemini answer"

    manager._providers["gemini"].generate.return_value = "[Gemini API error 500]"
    result = manager.get_response("hello")
    assert result.startswith("AI provider error:")
    assert "Groq API error" in result and "Gemini API error" in result


def test_groq_sdk_uses_bounded_timeout_and_disables_retries(monkeypatch):
    import ai_providers.groq_provider as module

    created = {}
    class FakeGroq:
        def __init__(self, **kwargs):
            created.update(kwargs)

    monkeypatch.setattr(module, "GROQ_SDK_INSTALLED", True)
    monkeypatch.setattr(module, "Groq", FakeGroq)
    provider = module.GroqProvider(api_key="test-key")

    assert provider._client is not None
    assert created["timeout"] == provider.REQUEST_TIMEOUT_SECONDS
    assert created["max_retries"] == 0


def test_commands_arriving_while_busy_are_queued():
    from desktop.app import AURICApp

    app = AURICApp.__new__(AURICApp)
    app._command_active = True
    app._pending_commands = []
    app._max_pending_commands = 5
    app._start_next_command = Mock()
    app.window = Mock()

    app.on_command_requested("System Status")

    assert app._pending_commands == ["System Status"]
    assert app.window.statusBar.showMessage.called
    app._complete_command()
    assert app._command_active is False
    app._start_next_command.assert_called_once_with()


def test_command_worker_emits_result_without_waiting_for_voice():
    from desktop.app import CommandWorker

    orchestrator = Mock(run=Mock(return_value={"response": "Hello.", "status": "success"}))
    voice = Mock()
    worker = CommandWorker(orchestrator, "Hello, AURIC.", voice_controller=voice)
    results = []
    worker.finished.connect(results.append)

    worker.process()

    assert results == [{"response": "Hello.", "status": "success"}]
    voice.speak.assert_not_called()


def test_qthread_result_callback_runs_on_ui_thread(app):
    import gc
    import threading
    from types import SimpleNamespace
    from PySide6.QtCore import QObject, QThread, Qt, QTimer
    from desktop.app import AURICApp, CommandWorker

    controller = AURICApp.__new__(AURICApp)
    QObject.__init__(controller)
    callback_threads = []
    controller.window = Mock()
    def record_response_thread(_text):
        callback_threads.append(threading.get_ident())
        app.quit()
    controller.window.post_auric_response.side_effect = record_response_thread
    controller.voice = None
    controller.config = SimpleNamespace(VOICE_ENABLED=False)
    controller._command_active = False
    controller._pending_commands = []
    controller._active_threads = []
    controller._active_workers = {}

    thread = QThread()
    worker = CommandWorker(
        SimpleNamespace(run=lambda _command: {"response": "thread reply", "status": "success"}),
        "Hello, AURIC."
    )
    worker.moveToThread(thread)
    thread.started.connect(worker.process)
    worker.finished.connect(controller._on_worker_finished, Qt.QueuedConnection)
    worker.finished.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    thread.finished.connect(controller._cleanup_finished_thread, Qt.QueuedConnection)
    thread.finished.connect(app.quit, Qt.QueuedConnection)
    thread.finished.connect(thread.deleteLater)
    controller._active_threads.append(thread)
    controller._active_workers[thread] = worker
    thread.start()
    gc.collect()

    watchdog = QTimer()
    watchdog.setSingleShot(True)
    watchdog.timeout.connect(app.quit)
    watchdog.start(3000)
    app.exec()

    assert callback_threads == [threading.get_ident()]
    assert controller._command_active is False


def test_tool_registry_schema_and_guardian_gate():
    from operations.task_executor import TaskExecutor

    executor = TaskExecutor(allowed_dirs=[])
    manifest = executor.tool_manifest()
    assert {item["name"] for item in manifest} == set(executor._handlers)
    assert all(item["registered"] for item in manifest)
    assert executor.execute({"action": "open_app", "params": {"app_name": "powershell"}})["success"] is False
    deleted = executor.execute({"action": "delete_file", "params": {"file_path": "x.txt", "confirmed": False}})
    assert deleted["requires_confirmation"] is True
    executor._app.open_app = Mock(return_value={"success": True, "message": "started"})
    assert executor.execute({"action": "open_app", "params": {"app_name": "notepad"}})["success"] is True


def test_app_launch_is_allowlisted_and_shell_free(monkeypatch):
    import operations.app_controller as module
    app = module.AppController()
    assert app.open_app("powershell")["success"] is False
    monkeypatch.setattr(module.shutil, "which", lambda _name: "C:\\Windows\\System32\\notepad.exe")
    monkeypatch.setattr(module.os.path, "isfile", lambda _path: False)
    process = Mock(pid=123, poll=Mock(return_value=None))
    launch = Mock(return_value=process)
    monkeypatch.setattr(module.subprocess, "Popen", launch)
    monkeypatch.setattr(module.psutil, "process_iter", lambda _attrs: [Mock(info={"name": "notepad.exe"})])
    result = app.open_app("notepad")
    assert result["success"] is True and result["data"]["pid"] == 123
    assert launch.call_args.kwargs["shell"] is False


def test_path_permissions_do_not_accept_prefix_siblings():
    from security.permissions import PermissionsManager
    from operations.file_manager import FileManager
    root = "C:\\Users\\AURIC"
    sibling = "C:\\Users\\AURIC-evil\\secrets.txt"
    assert PermissionsManager([root]).is_path_allowed(sibling) is False
    assert FileManager([root])._is_allowed(sibling) is False


def test_registered_tools_execute_and_return_structured_results():
    from operations.task_executor import TaskExecutor
    executor = TaskExecutor()
    for action in ("get_time", "check_ram", "check_cpu", "check_disk", "system_status"):
        params = {"path": "C:\\"} if action == "check_disk" else {}
        result = executor.execute({"action": action, "params": params})
        assert result["success"] is True
        assert isinstance(result.get("data"), dict)
        assert result.get("message")


def test_quick_directive_intents_have_registered_tasks():
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner
    from operations.task_executor import TaskExecutor

    orchestrator = Orchestrator(persistence_enabled=False)
    planner = TaskPlanner()
    executor = TaskExecutor(allowed_dirs=[])
    cases = {
        "System Status": "system_status", "Check RAM": "check_ram",
        "Check CPU": "check_cpu", "Open Chrome": "open_app", "What time is it?": "get_time",
    }
    for prompt, action in cases.items():
        intent = orchestrator._classify_intent(prompt)["intent"]
        plan = planner.plan_task(intent, prompt)
        assert plan["action"] == action
        assert action in executor._handlers


def test_compound_chrome_search_uses_browser_and_preserves_query():
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner

    orchestrator = Orchestrator(persistence_enabled=False)
    planner = TaskPlanner()
    for prompt, query in (
        ("Open Chrome and search about Iron Man", "Iron Man"),
        ("Open Chrome and then search for YouTube", "YouTube"),
    ):
        intent = orchestrator._classify_intent(prompt)["intent"]
        assert intent == "WEB_SEARCH"
        plan = planner.plan_task(intent, prompt)
        assert plan["action"] == "web_search"
        assert plan["params"] == {"query": query, "browser": "chrome"}


def test_open_folder_and_instagram_route_to_real_operations():
    from config import config
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner

    orchestrator = Orchestrator(persistence_enabled=False)
    planner = TaskPlanner()
    folder_intent = orchestrator._classify_intent("Open this folder")["intent"]
    folder_plan = planner.plan_task(folder_intent, "Open this folder")
    assert folder_plan["action"] == "open_folder"
    assert folder_plan["params"]["folder_path"] == str(config.BASE_DIR)

    website_intent = orchestrator._classify_intent("Open Instagram")["intent"]
    website_plan = planner.plan_task(website_intent, "Open Instagram")
    assert website_plan["action"] == "open_website"
    assert website_plan["params"]["url"] == "www.instagram.com"


def test_codex_alias_maps_to_installed_vscode_host():
    import operations.app_controller as module
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner

    prompt = "Can you open Codex"
    intent = Orchestrator(persistence_enabled=False)._classify_intent(prompt)["intent"]
    plan = TaskPlanner().plan_task(intent, prompt)
    assert plan["params"]["app_name"] == "codex"
    assert module.APPROVED_APPS["codex"]["process_names"] == ["code.exe"]
    assert module.APPROVED_APPS["codex"]["cmd"] == module.APPROVED_APPS["vscode"]["cmd"]


def test_tts_error_explains_invalid_sapi_registry_entry():
    from voice.text_to_speech import TextToSpeech

    error = Exception("COM failure")
    error.args = (-2147352567, "Exception occurred.", (0, None, None, None, 0, -2147200960), None)
    message = TextToSpeech._describe_initialization_error(error)
    assert "SAPI error 0x80045040" in message
    assert "registry entry" in message


def test_mysql_memory_uses_session_transaction():
    from memory.conversation_memory import ConversationMemory

    class FakeSession:
        def __init__(self):
            self.objects = []
        def add(self, item):
            self.objects.append(item)
        def flush(self):
            self.objects[0].id = 12
        def add_all(self, items):
            self.objects.extend(items)

    session = FakeSession()
    @contextmanager
    def session_scope():
        yield session
    db = Mock(settings=Mock(user_id=1))
    db.session = session_scope
    conversation_id = ConversationMemory(db=db).add_exchange("Hi", "Hello", "CHAT", 1.0)
    assert conversation_id == 12
    assert [item.role for item in session.objects[1:]] == ["user", "assistant"]


def test_voice_listening_state_transitions_without_hardware():
    from voice.voice_controller import VoiceController

    class FakeSTT:
        def __init__(self): self.active = False
        def is_microphone_available(self): return True
        def listen_background(self, callback): self.active = True
        def is_listening(self): return self.active
        def stop_listening(self): self.active = False

    voice = VoiceController.__new__(VoiceController)
    voice._stt = FakeSTT()
    voice._tts = Mock()
    voice._listening = False
    states = []
    voice.state_callback = states.append
    assert voice.toggle_listening(lambda _text: None) is True
    assert voice.toggle_listening() is False
    assert states == ["listening", "idle"]


def test_installed_app_discovery_resolves_spoken_browser_alias(monkeypatch):
    import operations.app_controller as module
    from security.permissions import PermissionsManager

    brave = {
        "cmd": r"C:\Apps\Brave\brave.exe",
        "process_names": ["brave.exe"],
        "display_name": "Brave Browser",
        "browser": True,
    }
    monkeypatch.setattr(module, "discover_installed_apps", lambda: {"brave": brave})
    assert module.AppController()._resolve_app("Brave Browser") is brave
    assert PermissionsManager([]).validate_app_name("brave") is True


def test_explicit_browser_is_used_for_website_launch(monkeypatch):
    from operations.app_controller import AppController
    from operations.browser_controller import BrowserController

    launches = []
    def open_app(self, name, url=None):
        launches.append((name, url))
        return {"success": True, "message": "opened"}
    monkeypatch.setattr(AppController, "open_app", open_app)

    result = BrowserController().open_website("www.youtube.com", browser="chrome")

    assert launches == [("chrome", "https://www.youtube.com")]
    assert result["success"] is True
    assert result["browser"] == "chrome"

    launches.clear()
    default_result = BrowserController().open_website("www.youtube.com")
    assert launches == [("chrome", "https://www.youtube.com")]
    assert default_result["success"] is True


def test_browser_site_and_gmail_account_phrases_route_to_chrome():
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner

    orchestrator = Orchestrator(persistence_enabled=False)
    planner = TaskPlanner()
    cases = {
        "Open YouTube in Chrome": ("OPEN_WEBSITE", "www.youtube.com", "chrome"),
        "Open Chrome and open Gaurav Singh Bhadoriya Gmail ID": (
            "OPEN_WEBSITE", "mail.google.com", "chrome",
        ),
        "Open Chrome and search for YouTube": ("WEB_SEARCH", "YouTube", "chrome"),
    }
    for prompt, (intent_expected, target_expected, browser_expected) in cases.items():
        classification = orchestrator._classify_intent(prompt)
        plan = planner.plan_task(classification["intent"], prompt)
        target = plan["params"].get("url", plan["params"].get("query"))
        assert classification["intent"] == intent_expected
        assert target == target_expected
        assert plan["params"]["browser"] == browser_expected


def test_any_discovered_browser_name_can_be_selected(monkeypatch):
    import operations.app_controller as app_module
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner

    tor = {
        "cmd": r"C:\Apps\Tor Browser\firefox.exe",
        "process_names": ["firefox.exe"],
        "display_name": "Tor Browser",
        "browser": True,
    }
    monkeypatch.setattr(app_module, "discover_installed_apps", lambda: {"tor": tor})
    prompt = "Open YouTube in Tor Browser"
    orchestrator = Orchestrator(persistence_enabled=False)
    classification = orchestrator._classify_intent(prompt)
    plan = TaskPlanner().plan_task(classification["intent"], prompt)
    assert classification["intent"] == "OPEN_WEBSITE"
    assert plan["params"] == {"url": "www.youtube.com", "browser": "tor"}
    search_prompt = "Open Tor Browser and search for YouTube"
    search_classification = orchestrator._classify_intent(search_prompt)
    search_plan = TaskPlanner().plan_task(search_classification["intent"], search_prompt)
    assert search_classification["intent"] == "WEB_SEARCH"
    assert search_plan["params"] == {"query": "YouTube", "browser": "tor"}


def test_spoken_drive_and_folder_names_resolve_without_a_typed_path():
    from core.orchestrator import Orchestrator
    from core.task_planner import TaskPlanner
    from operations.file_manager import FileManager

    orchestrator = Orchestrator(persistence_enabled=False)
    planner = TaskPlanner()
    spoken = "go to go to the D drive and open Data Analytics"
    classification = orchestrator._classify_intent(spoken)
    plan = planner.plan_task(classification["intent"], spoken)
    assert classification["intent"] == "OPEN_FOLDER"
    assert plan["params"]["folder_path"] == r"D:\Data Analytics"
    assert planner._folder_target("go to the drive and open movie folder").lower() == r"d:\movie"
    assert planner._folder_target("open Data Analytics folder") == r"D:\Data Analytics"
    assert planner._folder_target("Hey AURIC, could you please open Data Analytics folder") == r"D:\Data Analytics"
    assert planner._folder_target(r"open folder D:\Data Analytics") == r"D:\Data Analytics"
    assert FileManager._folder_name_key("Data Analytics") == FileManager._folder_name_key("Data-Analytics")
    assert FileManager._folder_names_match("Movie", "Movies")


def test_multi_command_input_becomes_ordered_validated_steps():
    from core.orchestrator import Orchestrator
    from operations.task_executor import TaskExecutor

    classification = Orchestrator(persistence_enabled=False)._classify_intent(
        "Open Notepad and then check RAM"
    )
    assert classification["intent"] == "SEQUENCE"
    assert [step["action"] for step in classification["steps"]] == ["open_app", "check_ram"]

    executor = TaskExecutor(allowed_dirs=[])
    first = Mock(return_value={"success": True, "message": "first done"})
    blocked = Mock(return_value={"success": False, "message": "second failed"})
    later = Mock(return_value={"success": True, "message": "should not run"})
    executor._handlers["get_time"] = first
    executor._handlers["check_ram"] = blocked
    executor._handlers["check_cpu"] = later
    result = executor.execute({
        "action": "run_sequence",
        "params": {"steps": [
            {"action": "get_time", "params": {}},
            {"action": "check_ram", "params": {}},
            {"action": "check_cpu", "params": {}},
        ]},
    })
    assert result["success"] is False
    assert "later actions were not run" in result["message"]
    later.assert_not_called()

