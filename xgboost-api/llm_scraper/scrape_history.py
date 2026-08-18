"""
Historique persistant des produits déjà scrapés (scraped_history.json).

Un produit en forte croissance n'est scrapé qu'UNE SEULE FOIS : si le
LLM scraper l'a déjà traité (même lors d'un lancement précédent du
serveur), les prédictions suivantes pour ce produit sont ignorées.

RESCRAPE_AFTER_DAYS :
  None → ne jamais re-scraper un produit déjà traité (comportement demandé)
  N    → autoriser un nouveau scrape si le dernier date de plus de N jours
"""

import json
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path

# Chemin ancré sur la racine du projet — indépendant du répertoire
# depuis lequel uvicorn (ou un script) est lancé.
HISTORY_PATH = str(Path(__file__).resolve().parent.parent / "scraped_history.json")
RESCRAPE_AFTER_DAYS: int | None = None

_lock = threading.Lock()


def _key(name: str | None) -> str:
    return (name or "").strip().lower()


def _load_unlocked() -> dict:
    if not os.path.exists(HISTORY_PATH):
        return {}
    try:
        with open(HISTORY_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def already_scraped(name: str | None) -> bool:
    """True si ce produit a déjà été scrapé (et ne doit pas l'être à nouveau)."""
    k = _key(name)
    if not k:
        return False
    with _lock:
        entry = _load_unlocked().get(k)
    if not entry:
        return False
    if RESCRAPE_AFTER_DAYS is None:
        return True
    try:
        last = datetime.fromisoformat(entry.get("last_scraped", ""))
    except ValueError:
        return True
    return datetime.now() - last < timedelta(days=RESCRAPE_AFTER_DAYS)


def mark_scraped(name: str | None) -> None:
    """Enregistre qu'un scraping complet a été effectué pour ce produit."""
    k = _key(name)
    if not k:
        return
    with _lock:
        data = _load_unlocked()
        data[k] = {
            "product_name": name,
            "last_scraped": datetime.now().isoformat(),
        }
        with open(HISTORY_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
