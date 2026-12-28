"""
memory/contacts.py
Local contacts manager backed by contacts.json.
Supports matching by full name or nicknames and detects missing/ambiguous matches.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("ARGORN.Contacts")


class ContactsManager:
    """Loads and searches local contacts from contacts.json."""

    def __init__(self, contacts_path: Optional[Path] = None):
        if contacts_path is None:
            try:
                import config
                contacts_path = Path(config.BASE_DIR) / "contacts.json"
            except Exception:
                contacts_path = Path("contacts.json")
        self.contacts_path = Path(contacts_path)

    def load_contacts(self) -> List[Dict[str, Any]]:
        """Read contacts list from contacts.json safely."""
        if not self.contacts_path.exists():
            return []
        try:
            with open(self.contacts_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                items = data.get("contacts", [])
            elif isinstance(data, list):
                items = data
            else:
                items = []
            return [c for c in items if isinstance(c, dict) and c.get("name")]
        except Exception as exc:
            logger.error("Failed to read contacts.json: %s", exc)
            return []

    @staticmethod
    def _norm(value: str) -> str:
        return re.sub(r"\s+", " ", (value or "").strip().casefold())

    def find_contact(self, query: str) -> Dict[str, Any]:
        """
        Resolve *query* against contact names and nicknames.

        Returns:
            {
                "status": "found" | "not_found" | "ambiguous",
                "contact": dict | None,
                "matches": list[dict],
                "message": str,
            }
        """
        q = self._norm(query)
        if not q:
            return {
                "status": "not_found",
                "contact": None,
                "matches": [],
                "message": "No contact name was provided.",
            }

        contacts = self.load_contacts()
        if not contacts:
            return {
                "status": "not_found",
                "contact": None,
                "matches": [],
                "message": "Your contacts.json file is empty. Please add contacts first.",
            }

        # 1. Exact full-name, reordered-word full-name, or exact nickname match
        q_tokens = set(q.split())
        exact_matches = []
        for c in contacts:
            name_norm = self._norm(c.get("name", ""))
            nicks = [self._norm(n) for n in (c.get("nicknames") or []) if isinstance(n, str)]
            name_tokens = set(name_norm.split())
            if q == name_norm or q in nicks or (len(q_tokens) >= 2 and q_tokens == name_tokens):
                exact_matches.append(c)

        if len(exact_matches) == 1:
            return {
                "status": "found",
                "contact": exact_matches[0],
                "matches": exact_matches,
                "message": f"Matched contact: {exact_matches[0]['name']}",
            }
        if len(exact_matches) > 1:
            names = ", ".join(c["name"] for c in exact_matches)
            return {
                "status": "ambiguous",
                "contact": None,
                "matches": exact_matches,
                "message": f"Multiple contacts match '{query}': {names}. Which one do you mean?",
            }

        # 2. Partial / token match (e.g., first name "Rahul" matching "Rahul Sharma")
        partial_matches = []
        for c in contacts:
            name_norm = self._norm(c.get("name", ""))
            nicks = [self._norm(n) for n in (c.get("nicknames") or []) if isinstance(n, str)]
            tokens = name_norm.split()
            if q in tokens or any(q in n.split() for n in nicks) or q in name_norm:
                partial_matches.append(c)

        if len(partial_matches) == 1:
            return {
                "status": "found",
                "contact": partial_matches[0],
                "matches": partial_matches,
                "message": f"Matched contact: {partial_matches[0]['name']}",
            }
        if len(partial_matches) > 1:
            names = ", ".join(c["name"] for c in partial_matches)
            return {
                "status": "ambiguous",
                "contact": None,
                "matches": partial_matches,
                "message": f"Multiple contacts match '{query}': {names}. Which one do you mean?",
            }

        # 3. Fuzzy match for STT spelling differences (e.g. "Siddharth" -> "Sidharth Db")
        import difflib
        key_to_contacts: Dict[str, List[Dict[str, Any]]] = {}
        for c in contacts:
            name_norm = self._norm(c.get("name", ""))
            nicks = [self._norm(n) for n in (c.get("nicknames") or []) if isinstance(n, str)]
            keys = {name_norm, *name_norm.split(), *nicks}
            for k in keys:
                if k:
                    key_to_contacts.setdefault(k, [])
                    if c not in key_to_contacts[k]:
                        key_to_contacts[k].append(c)

        close = difflib.get_close_matches(q, list(key_to_contacts.keys()), n=1, cutoff=0.75)
        if close:
            fuzzy_matches = key_to_contacts[close[0]]
            if len(fuzzy_matches) == 1:
                return {
                    "status": "found",
                    "contact": fuzzy_matches[0],
                    "matches": fuzzy_matches,
                    "message": f"Matched contact: {fuzzy_matches[0]['name']}",
                }
            names = ", ".join(c["name"] for c in fuzzy_matches)
            return {
                "status": "ambiguous",
                "contact": None,
                "matches": fuzzy_matches,
                "message": f"Multiple contacts match '{query}': {names}. Which one do you mean?",
            }

        return {
            "status": "not_found",
            "contact": None,
            "matches": [],
            "message": f"I couldn't find '{query}' in contacts.json. Who would you like to message?",
        }
