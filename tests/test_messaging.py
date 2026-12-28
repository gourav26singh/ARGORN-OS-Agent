"""Tests for WhatsApp & Instagram messaging intent parsing, contacts, safety gate, and dry-run."""

import json
import time
from pathlib import Path
from unittest.mock import Mock, patch

from core.messaging_parser import parse_messaging_intent
from core.orchestrator import Orchestrator
from memory.contacts import ContactsManager
from operations.messaging_controller import MessagingController


def test_parse_open_whatsapp():
    parsed = parse_messaging_intent("Open WhatsApp", use_llm_fallback=False)
    assert parsed["action"] == "open"
    assert parsed["app"] == "whatsapp"
    assert parsed["name"] is None
    assert parsed["text"] is None
    assert parsed["reply"]

    parsed_ig = parse_messaging_intent("Instagram kholo", use_llm_fallback=False)
    assert parsed_ig["action"] == "open"
    assert parsed_ig["app"] == "instagram"


def test_parse_instagram_english_message():
    parsed = parse_messaging_intent(
        "Open Instagram and message Rahul that I'll be late",
        use_llm_fallback=False,
    )
    assert parsed["action"] == "message"
    assert parsed["app"] == "instagram"
    assert parsed["name"] == "Rahul"
    assert parsed["text"] == "I'll be late"
    assert "Rahul" in parsed["reply"]


def test_parse_whatsapp_hinglish_message():
    parsed = parse_messaging_intent(
        "Rahul ko WhatsApp pe bolo main late aaunga",
        use_llm_fallback=False,
    )
    assert parsed["action"] == "message"
    assert parsed["app"] == "whatsapp"
    assert parsed["name"] == "Rahul"
    assert parsed["text"] == "main late aaunga"

    parsed_per = parse_messaging_intent(
        "Sid bro ko WhatsApp per hello bolo",
        use_llm_fallback=False,
    )
    assert parsed_per["action"] == "message"
    assert parsed_per["app"] == "whatsapp"
    assert parsed_per["name"] == "Sid bro"
    assert parsed_per["text"] == "hello"

    parsed_say = parse_messaging_intent(
        "say hello to Siddharth on Instagram",
        use_llm_fallback=False,
    )
    assert parsed_say["action"] == "message"
    assert parsed_say["app"] == "instagram"
    assert parsed_say["name"] == "Siddharth"
    assert parsed_say["text"] == "hello"

    parsed_write = parse_messaging_intent(
        "write hello to Siddharth on WhatsApp",
        use_llm_fallback=False,
    )
    assert parsed_write["action"] == "message"
    assert parsed_write["app"] == "whatsapp"
    assert parsed_write["name"] == "Siddharth"
    assert parsed_write["text"] == "hello"

    parsed_mid_app = parse_messaging_intent(
        "send what are you doing on WhatsApp to Siddharth",
        use_llm_fallback=False,
    )
    assert parsed_mid_app["action"] == "message"
    assert parsed_mid_app["app"] == "whatsapp"
    assert parsed_mid_app["name"] == "Siddharth"
    assert parsed_mid_app["text"] == "what are you doing"


def test_parse_missing_text_never_guesses():
    parsed = parse_messaging_intent("Message Rahul on Instagram", use_llm_fallback=False)
    assert parsed["action"] == "clarify"
    assert parsed["app"] == "instagram"
    assert parsed["name"] == "Rahul"
    assert parsed["text"] is None


def test_parse_call_and_unsupported():
    call_wa = parse_messaging_intent("Call Priya on WhatsApp", use_llm_fallback=False)
    assert call_wa["action"] == "call"
    assert call_wa["app"] == "whatsapp"
    assert call_wa["name"] == "Priya"
    assert call_wa["text"] is None

    call_ig = parse_messaging_intent("Call Priya on Instagram", use_llm_fallback=False)
    assert call_ig["action"] == "unsupported"

    vid_wa = parse_messaging_intent("Video call Priya on WhatsApp", use_llm_fallback=False)
    assert vid_wa["action"] == "unsupported"

    bulk_wa = parse_messaging_intent("Message everyone on WhatsApp", use_llm_fallback=False)
    assert bulk_wa["action"] == "unsupported"


def test_parse_non_messaging_returns_none():
    assert parse_messaging_intent("Check RAM", use_llm_fallback=False) is None
    assert parse_messaging_intent("Open Instagram in Chrome", use_llm_fallback=False) is None


def test_contacts_matching_exact_nickname_ambiguous_and_missing(tmp_path: Path):
    cfile = tmp_path / "contacts.json"
    cfile.write_text(
        json.dumps(
            {
                "contacts": [
                    {
                        "name": "Rahul Sharma",
                        "nicknames": ["Bro"],
                        "phone": "+919876543210",
                        "instagram": "rahul.sharma",
                    },
                    {
                        "name": "Rahul Verma",
                        "nicknames": ["RV"],
                        "phone": "+919811112222",
                        "instagram": "rahul.verma",
                    },
                    {
                        "name": "Priya Singh",
                        "nicknames": ["Pri"],
                        "phone": "+919800001111",
                        "instagram": "priya.singh",
                    },
                ]
            }
        ),
        encoding="utf-8",
    )
    cm = ContactsManager(contacts_path=cfile)

    exact = cm.find_contact("Priya Singh")
    assert exact["status"] == "found"
    assert exact["contact"]["instagram"] == "priya.singh"

    nick = cm.find_contact("Bro")
    assert nick["status"] == "found"
    assert nick["contact"]["name"] == "Rahul Sharma"

    ambig = cm.find_contact("Rahul")
    assert ambig["status"] == "ambiguous"
    assert len(ambig["matches"]) == 2

    missing = cm.find_contact("Unknown Person")
    assert missing["status"] == "not_found"

    # Fuzzy STT spelling match
    cfile2 = tmp_path / "contacts_fuzzy.json"
    cfile2.write_text(
        json.dumps({"contacts": [{"name": "Sidharth Db", "nicknames": ["Sid"], "phone": "+919999999999", "instagram": "sid"}]}),
        encoding="utf-8",
    )
    cm2 = ContactsManager(contacts_path=cfile2)
    fuzzy = cm2.find_contact("Siddharth")
    assert fuzzy["status"] == "found"
    assert fuzzy["contact"]["name"] == "Sidharth Db"


def test_dry_run_whatsapp_and_instagram():
    ctrl = MessagingController(dry_run=True)
    contact = {
        "name": "Rahul Sharma",
        "phone": "+919876543210",
        "instagram": "rahul.sharma",
    }

    wa = ctrl.send_message("whatsapp", contact, "main late aaunga")
    assert wa["success"] is True
    assert wa["dry_run"] is True
    assert wa["url"] == "whatsapp://send?phone=919876543210&text=main%20late%20aaunga"

    ig = ctrl.send_message("instagram", contact, "I'll be late")
    assert ig["success"] is True
    assert ig["dry_run"] is True
    assert ig["url"] == "https://ig.me/m/rahul.sharma"


def test_confirmation_gate_yes_and_cancel(tmp_path: Path):
    cfile = tmp_path / "contacts.json"
    cfile.write_text(
        json.dumps(
            {
                "contacts": [
                    {
                        "name": "Rahul Sharma",
                        "nicknames": ["Rahul"],
                        "phone": "+919876543210",
                        "instagram": "rahul.sharma",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    orch = Orchestrator(persistence_enabled=False)
    orch._contacts = ContactsManager(contacts_path=cfile)
    orch._messaging = MessagingController(dry_run=True)
    orch._executor = Mock()
    orch._executor.execute.side_effect = lambda plan: orch._messaging.send_message(
        plan["params"]["app"], plan["params"]["contact"], plan["params"]["text"]
    )

    # Step 1: Command asks for confirmation
    r1 = orch.run("Rahul ko WhatsApp pe bolo main late aaunga")
    assert r1["status"] == "awaiting_confirmation"
    assert "Rahul Sharma" in r1["response"]
    assert "main late aaunga" in r1["response"]

    # Step 2: Unclear reply cancels safely
    r_unclear = orch.run("maybe later")
    assert r_unclear["status"] == "cancelled"
    assert orch._pending_message is None

    # Step 3: Clear "yes" (and "yes boss") sends in dry-run
    r2 = orch.run("Open Instagram and message Rahul that I'll be late")
    assert r2["status"] == "awaiting_confirmation"
    r_yes = orch.run("yes boss")
    assert r_yes["status"] == "success"
    assert "Dry Run" in r_yes["response"]

    # Step 4: Natural phrasing without "that" (e.g. "send WhatsApp message to Rahul can you bring one water bottle")
    r3 = orch.run("send WhatsApp message to Rahul can you bring one water bottle")
    assert r3["status"] == "awaiting_confirmation"
    assert "Rahul Sharma" in r3["response"]
    assert "can you bring one water bottle" in r3["response"]
    orch.run("cancel")

    # Step 5: Reordered contact name ("DM Sharma Rahul on Instagram hello")
    r4 = orch.run("DM Sharma Rahul on Instagram hello")
    assert r4["status"] == "awaiting_confirmation"
    assert "Rahul Sharma" in r4["response"]
    assert ': "hello"' in r4["response"]
    orch.run("cancel")


def test_no_internet_and_missing_app_errors():
    ctrl = MessagingController(dry_run=False)
    contact = {"name": "Rahul", "phone": "+919876543210", "instagram": "rahul.sharma"}

    with patch("operations.messaging_controller._check_internet", return_value=False):
        wa_err = ctrl.send_message("whatsapp", contact, "hello")
        assert wa_err["success"] is False
        assert "internet" in wa_err["message"].lower()

        ig_err = ctrl.send_message("instagram", contact, "hello")
        assert ig_err["success"] is False
        assert "internet" in ig_err["message"].lower()

    with patch("operations.app_controller.AppController._resolve_app", return_value=None):
        open_err = ctrl.open_app("whatsapp")
        assert open_err["success"] is False
        assert "not installed" in open_err["message"].lower()
