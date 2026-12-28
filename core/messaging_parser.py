"""
core/messaging_parser.py
Voice-controlled command parser for WhatsApp & Instagram messaging and WhatsApp calls.
Returns one structured JSON object matching:
    {"action": "open" | "message" | "call" | "confirm" | "cancel" | "clarify" | "unsupported",
     "app": "whatsapp" | "instagram" | null,
     "name": string | null,
     "text": string | null,
     "reply": string}
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ARGORN.MessagingParser")

_VALID_ACTIONS = {"open", "message", "call", "confirm", "cancel", "clarify", "unsupported"}
_VALID_APPS = {"whatsapp", "instagram"}

PARSER_SYSTEM_PROMPT = """You are the command parser for a voice-controlled OS-Agent. The input is
speech-to-text in English, Hindi or Hinglish and may contain recognition errors.
You do not execute anything. You only return one JSON object, with no other text.

Known contacts (names and nicknames): {contacts}
Message or call awaiting confirmation: {pending}

OUTPUT FORMAT
{{"action": "open" | "message" | "call" | "confirm" | "cancel" | "clarify" | "unsupported",
 "app": "whatsapp" | "instagram" | null,
 "name": string | null,
 "text": string | null,
 "reply": string}}

RULES
1. "reply" is a short sentence to speak to the user, in the user's language.
2. Never guess the app, contact or message. If something needed is missing,
   unclear or matches more than one contact, use "clarify" and ask one question.
   Keep the fields you already know.
3. "name" must be a contact from the list. Do not pick a merely similar name.
4. "text" is what the user wants to say. Remove command words like "bolo" or
   "tell him", but do not translate, add to or improve the message.
5. For "message", "reply" must read back the app, contact and exact text,
   then ask for confirmation.
6. For "call", only WhatsApp voice calls are supported. Set "app" to "whatsapp"
   and "text" to null. "reply" must name the contact and ask for confirmation.
   Instagram calls and video calls are "unsupported".
7. Use "confirm" only if something is pending and the user clearly says yes.
   If they say no or are unclear, use "cancel". If they change something,
   return the updated "message" or "call" and ask again.
8. One person per command. Bulk, group or repeated messages and calls are
   "unsupported".

EXAMPLES
User: "Rahul ko WhatsApp pe bolo main late aaunga"
{{"action":"message","app":"whatsapp","name":"Rahul","text":"main late aaunga",
 "reply":"WhatsApp par Rahul ko 'main late aaunga' bhejun?"}}

User: "Call Priya on WhatsApp"
{{"action":"call","app":"whatsapp","name":"Priya","text":null,
 "reply":"Should I call Priya on WhatsApp?"}}

User: "Instagram kholo"
{{"action":"open","app":"instagram","name":null,"text":null,
 "reply":"Instagram khol raha hoon."}}"""


def _clean_field(value: Any) -> Optional[str]:
    if not isinstance(value, str):
        return None
    cleaned = value.strip().strip('"\'')
    return cleaned if cleaned else None


def _detect_app(text: str) -> Optional[str]:
    low = text.lower()
    if re.search(r"\b(?:whatsapp|whats\s*app|watsap)\b", low):
        return "whatsapp"
    if re.search(r"\b(?:instagram|insta|ig)\b", low):
        return "instagram"
    return None


def _is_hinglish(text: str) -> bool:
    return bool(
        re.search(
            r"\b(?:ko|pe|per|par|me|mein|bolo|bhejo|likho|kholo|karo|haan|nahi|nhi|sabko|bulao|lagao)\b",
            text.lower(),
        )
    )


def _is_messaging_or_call_command(text: str) -> bool:
    low = text.lower()
    app = _detect_app(low)
    if not app:
        return False
    # Exclude browser-only requests like "open instagram in chrome"
    if re.search(r"\b(?:in|on|using|with)\s+(?:chrome|edge|firefox|brave|browser)\b", low):
        return False
    if re.search(
        r"\b(?:message|msg|text|dm|send|say|tell|write|call|video\s+call|bolo|bol|bhejo|likho|kah\s*do|keh\s*do|batao)\b",
        low,
    ):
        return True
    if re.fullmatch(r"(?:please\s+)?(?:open|launch|start|kholo)\s+(?:whatsapp|instagram|insta)(?:\s+(?:app|karo|open\s+karo))?", low.strip()):
        return True
    if re.fullmatch(r"(?:whatsapp|instagram|insta)\s+(?:open\s+karo|kholo)", low.strip()):
        return True
    return False


def _is_bulk_or_group(text: str) -> bool:
    return bool(
        re.search(
            r"\b(?:everyone|all\s+contacts|everybody|sabko|sabhi\s+ko|group|broadcast|bulk|multiple\s+times|repeatedly|\d+\s+times|baar)\b",
            text.lower(),
        )
    )


def parse_messaging_intent(
    user_input: str,
    contacts: Optional[List[Dict[str, Any]]] = None,
    pending: Optional[Dict[str, Any]] = None,
    use_llm_fallback: bool = True,
) -> Optional[Dict[str, Any]]:
    """
    Parse *user_input* into the 5-key JSON structure:
        {"action", "app", "name", "text", "reply"}
    Returns None if *user_input* is not a WhatsApp/Instagram command (and nothing is pending).
    """
    raw = (user_input or "").strip()
    if not raw:
        return None

    # If nothing is pending and this isn't a WhatsApp/Instagram command, let normal routing handle it
    if pending is None and not _is_messaging_or_call_command(raw):
        return None

    low = raw.lower()
    app = _detect_app(raw) or (pending.get("app") if pending else None)
    hi = _is_hinglish(raw)

    # Rule 8: Bulk, group, or repeated messages/calls are unsupported
    if _is_bulk_or_group(raw):
        return {
            "action": "unsupported",
            "app": app,
            "name": None,
            "text": None,
            "reply": "Ek baar mein sirf ek person ko message ya call kar sakte hain." if hi else "Only one recipient per command is supported. Bulk, group, or repeated messages are not supported.",
        }

    # Rule 6: Video calls and Instagram calls are unsupported
    is_call = bool(re.search(r"\b(?:call|video\s+call|phone\s+call|voice\s+call)\b", low))
    if is_call:
        if re.search(r"\bvideo\s+call\b", low) or app == "instagram":
            return {
                "action": "unsupported",
                "app": app,
                "name": None,
                "text": None,
                "reply": "Sirf WhatsApp voice calls supported hain, video ya Instagram calls nahi." if hi else "Only WhatsApp voice calls are supported. Video calls and Instagram calls are not supported.",
            }
        # Extract contact name for WhatsApp voice call
        name = _extract_call_name(raw)
        if not name:
            return {
                "action": "clarify",
                "app": "whatsapp",
                "name": None,
                "text": None,
                "reply": "WhatsApp par kisko call karna hai?" if hi else "Who would you like to call on WhatsApp?",
            }
        return {
            "action": "call",
            "app": "whatsapp",
            "name": name,
            "text": None,
            "reply": f"WhatsApp par {name} ko call karun?" if hi else f"Should I call {name} on WhatsApp?",
        }

    # Rule 7: Handle confirmation / cancellation when pending
    if pending is not None and not _is_messaging_or_call_command(raw):
        clean_confirm = re.sub(r"[^\w\s]", " ", low).strip()
        clean_confirm = re.sub(r"\s+", " ", clean_confirm)
        words = set(clean_confirm.split())
        has_negative = bool(words & {"no", "not", "nope", "nah", "nahi", "nhi", "cancel", "stop", "mat", "dont", "don't", "wait", "maybe"})
        has_yes = (
            clean_confirm in {
                "yes", "yeah", "yep", "ya", "yas", "haan", "ha", "han", "ji",
                "ok", "okay", "confirm", "send", "send it", "ok yes",
                "yes send", "yes boss", "haan ji", "haan bhejo", "kar do",
            }
            or (not has_negative and bool(words & {"yes", "yeah", "yep", "ya", "haan", "confirm"}) and len(words) <= 5)
        )
        if has_yes:
            return {
                "action": "confirm",
                "app": pending.get("app"),
                "name": pending.get("name"),
                "text": pending.get("text"),
                "reply": "Sending now.",
            }
        if has_negative or len(words) <= 2:
            return {
                "action": "cancel",
                "app": pending.get("app"),
                "name": pending.get("name"),
                "text": pending.get("text"),
                "reply": "Theek hai, cancel kar diya." if hi else "Message cancelled.",
            }

    if app not in _VALID_APPS:
        return None

    has_msg_verb = bool(
        re.search(r"\b(?:message|msg|text|dm|send|say|tell|write|bolo|bol|bhejo|likho|kah\s*do|keh\s*do|batao)\b", low)
    )
    if not has_msg_verb:
        return {
            "action": "open",
            "app": app,
            "name": None,
            "text": None,
            "reply": f"{app.title()} khol raha hoon." if hi else f"Opening {app.title()}.",
        }

    name: Optional[str] = None
    text: Optional[str] = None

    # Pattern 1a (Hinglish/Hindi): "<Name> ko <app> pe/per/par/me bolo/bhejo/likho <text>"
    m = re.search(
        r"^(?:please\s+)?(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)\s+ko\s+"
        r"(?:(?:whatsapp|instagram|insta)\s+(?:pe|per|par|me|mein)\s+)?"
        r"(?:message\s+(?:karo|bhejo)|msg\s+(?:karo|bhejo)|bolo|bol\s+do|bhejo|likho|kah\s*do|keh\s*do|batao)"
        r"(?:\s+(?:ki|ke|that))?\s*(?P<text>.*)$",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        name = _clean_field(m.group("name"))
        text = _clean_field(m.group("text"))
        return _finalize_message_result(app, name, text, hi)

    # Pattern 1b (Hinglish): "<Name> ko <app> pe/per/par/me <text> bolo/bhejo/likho"
    m = re.search(
        r"^(?:please\s+)?(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)\s+ko\s+"
        r"(?:whatsapp|instagram|insta)\s+(?:pe|per|par|me|mein)\s+"
        r"(?P<text>.+?)\s+(?:bolo|bol\s+do|bhejo|likho|message\s+karo|msg\s+karo)\s*$",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        name = _clean_field(m.group("name"))
        text = _clean_field(m.group("text"))
        return _finalize_message_result(app, name, text, hi)

    # Pattern 2 (Hinglish): "<app> pe/per/par <Name> ko bolo/message karo <text>"
    m = re.search(
        r"(?:whatsapp|instagram|insta)\s+(?:pe|per|par|me|mein)\s+"
        r"(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)\s+ko\s+"
        r"(?:message\s+(?:karo|bhejo)|msg\s+(?:karo|bhejo)|bolo|bol\s+do|bhejo|likho|kah\s*do|keh\s*do|batao)"
        r"(?:\s+(?:ki|ke|that))?\s*(?P<text>.*)$",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        name = _clean_field(m.group("name"))
        text = _clean_field(m.group("text"))
        return _finalize_message_result(app, name, text, hi)

    # Pattern 3 (English): "Open <app> and message/send WhatsApp message to <Name> that/saying/: <text>"
    m = re.search(
        r"\b(?:(?:write|send)\s+(?:a\s+)?(?:(?:whatsapp|instagram|insta)\s+)?message\s+to|message|msg|text|dm)\s+"
        r"(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,80}?)"
        r"(?:\s+(?:on|via|in)\s+(?:whatsapp|instagram|insta))?"
        r"(?:\s+(?:that|saying|ki|:)\s*(?P<text>.+)|\s*$)",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        candidate_name = _clean_field(m.group("name"))
        if candidate_name and candidate_name.lower() not in {"on", "via", "in", "whatsapp", "instagram", "insta", "to"}:
            name = candidate_name
        text = _clean_field(m.group("text"))
        if name or text:
            return _finalize_message_result(app, name, text, hi)

    # Pattern 4 (English): "Send/Say/Write <text> to <Name> on <app>"
    m = re.search(
        r"\b(?:send|say|write)\s+(?P<text>.+?)\s+to\s+(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)"
        r"(?:\s+(?:on|via|in)\s+(?:whatsapp|instagram|insta))?\s*$",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        name = _clean_field(m.group("name"))
        text = _clean_field(m.group("text"))
        if text:
            text = re.sub(
                r"\s+(?:on|via|in)\s+(?:whatsapp|instagram|insta)\s*$",
                "",
                text,
                flags=re.IGNORECASE,
            ).strip() or None
        return _finalize_message_result(app, name, text, hi)

    # Pattern 5 (English): "Tell <Name> on <app> (that) <text>"
    m = re.search(
        r"\btell\s+(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)\s+(?:on|via|in)\s+(?:whatsapp|instagram|insta)"
        r"(?:\s+(?:that|saying|:)\s*(?P<text>.+)|\s+(?P<text2>.+))",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        name = _clean_field(m.group("name"))
        text = _clean_field(m.group("text") or m.group("text2"))
        return _finalize_message_result(app, name, text, hi)

    # Optional LLM JSON fallback using the exact prompt template
    if use_llm_fallback:
        llm_parsed = _llm_parse(raw, contacts=contacts, pending=pending, default_app=app)
        if llm_parsed is not None:
            return llm_parsed

    return _finalize_message_result(app, name, text, hi)


def _extract_call_name(raw: str) -> Optional[str]:
    m = re.search(
        r"\b(?:call|voice\s+call)\s+(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)"
        r"(?:\s+(?:on|via)\s+whatsapp)?\s*$",
        raw,
        flags=re.IGNORECASE,
    )
    if m:
        cand = _clean_field(m.group("name"))
        if cand and cand.lower() not in {"whatsapp", "on", "via"}:
            return cand
    m_hi = re.search(
        r"^(?:please\s+)?(?P<name>[a-zA-Z0-9][a-zA-Z0-9\s._-]{0,40}?)\s+ko\s+(?:whatsapp\s+(?:pe|par|per)\s+)?call\b",
        raw,
        flags=re.IGNORECASE,
    )
    if m_hi:
        return _clean_field(m_hi.group("name"))
    return None


def _finalize_message_result(
    app: Optional[str],
    name: Optional[str],
    text: Optional[str],
    hinglish: bool,
) -> Dict[str, Any]:
    app_title = app.title() if app else "the app"
    if not name:
        return {
            "action": "clarify",
            "app": app,
            "name": None,
            "text": text,
            "reply": f"{app_title} par kisko message bhejna hai?" if hinglish else f"Who would you like to message on {app_title}?",
        }
    if not text:
        return {
            "action": "clarify",
            "app": app,
            "name": name,
            "text": None,
            "reply": f"{name} ko kya message bhejna hai?" if hinglish else f"What message should I send to {name} on {app_title}?",
        }
    return {
        "action": "message",
        "app": app,
        "name": name,
        "text": text,
        "reply": (
            f"{app_title} par {name} ko '{text}' bhejun?"
            if hinglish
            else f"Send {app_title} message to {name}: \"{text}\". Say yes to confirm."
        ),
    }


def _llm_parse(
    user_input: str,
    contacts: Optional[List[Dict[str, Any]]] = None,
    pending: Optional[Dict[str, Any]] = None,
    default_app: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Ask configured AI provider to extract strict JSON using the user's exact parser prompt."""
    try:
        from ai_providers.provider_manager import provider_manager
        contacts_summary = [
            {"name": c.get("name"), "nicknames": c.get("nicknames", [])}
            for c in (contacts or [])
        ]
        system_prompt = PARSER_SYSTEM_PROMPT.format(
            contacts=json.dumps(contacts_summary, ensure_ascii=False),
            pending=json.dumps(pending, ensure_ascii=False) if pending else "null",
        )
        raw_resp = provider_manager.get_response(prompt=user_input, system_prompt=system_prompt)
        match = re.search(r"\{.*\}", raw_resp or "", flags=re.DOTALL)
        if not match:
            return None
        data = json.loads(match.group(0))
        action = str(data.get("action") or "clarify").lower()
        app = data.get("app") or default_app
        if isinstance(app, str):
            app = app.lower().strip()
        if app not in _VALID_APPS:
            app = None
        if action not in _VALID_ACTIONS:
            return None
        return {
            "action": action,
            "app": app,
            "name": _clean_field(data.get("name")),
            "text": _clean_field(data.get("text")),
            "reply": _clean_field(data.get("reply")) or "Please confirm.",
        }
    except Exception as exc:
        logger.debug("LLM messaging parse fallback skipped: %s", exc)
        return None
