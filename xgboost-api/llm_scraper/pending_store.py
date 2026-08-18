"""
Accès thread-safe au journal pending_validations.json (JSON-lines).
Utilisé par erp_connector (écriture) et par l'API /api/v1/validations
(lecture + mise à jour de statut), qui tournent dans le même process.
"""

import json
import os
import threading
from pathlib import Path

# Chemin ancré sur la racine du projet — indépendant du répertoire
# depuis lequel uvicorn (ou un script) est lancé.
LOG_PATH = str(Path(__file__).resolve().parent.parent / "pending_validations.json")
_lock = threading.Lock()


def _read_unlocked() -> list[dict]:
    if not os.path.exists(LOG_PATH):
        return []
    entries = []
    with open(LOG_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries


def _write_unlocked(entries: list[dict]) -> None:
    with open(LOG_PATH, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")


def append_entry(entry: dict) -> None:
    with _lock:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_entries() -> list[dict]:
    with _lock:
        return _read_unlocked()


def update_status(entry_id: str, new_status: str) -> dict | None:
    """Change le statut de l'entrée dont timestamp == entry_id. Retourne l'entrée ou None."""
    with _lock:
        entries = _read_unlocked()
        found = None
        for e in entries:
            if e.get("timestamp") == entry_id:
                e["status"] = new_status
                found = e
        if found is None:
            return None
        _write_unlocked(entries)
        return found
