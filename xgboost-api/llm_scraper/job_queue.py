"""
File d'attente du LLM Scraper.

Quand le modèle prédit HIGH_SALES_GROWTH pour plusieurs produits d'affilée,
les jobs de scraping sont mis en file et traités UN PAR UN par un unique
worker en arrière-plan — au lieu d'un thread par prédiction. Cela évite de
saturer la limite Groq (tokens/minute) et garde des logs lisibles.
"""

import queue
import threading

from llm_scraper import groq_utils
from llm_scraper.orchestrator import run_llm_scraper
from llm_scraper.scrape_history import already_scraped, mark_scraped

# Attente cumulée max sur les quotas Groq par job — au-delà, le job échoue
# proprement et le suivant passe (le produit sera retenté plus tard).
JOB_WAIT_BUDGET_SECONDS = 10 * 60

_jobs: "queue.Queue[dict]" = queue.Queue()
_started = False
_start_lock = threading.Lock()

# Noms de produits en file ou en cours, pour éviter les scrapes en double
_active_names: set[str] = set()
_names_lock = threading.Lock()


def _worker():
    while True:
        prediction = _jobs.get()
        name = prediction.get("product_name")
        try:
            print(f"\n▶️  File scraper — traitement de : {name} "
                  f"({_jobs.qsize()} job(s) restant(s) en attente)")
            groq_utils.start_wait_budget(JOB_WAIT_BUDGET_SECONDS)
            run_llm_scraper(prediction)
            # Scraping terminé sans erreur → on ne re-scrapera plus ce produit.
            # (En cas d'erreur — quota, réseau — rien n'est enregistré, le
            # produit pourra être retenté à la prochaine prédiction.)
            mark_scraped(name)
        except Exception as e:
            print(f"❌ LLM Scraper — job '{name}' en erreur : {e}")
        finally:
            if name:
                with _names_lock:
                    _active_names.discard(name)
            _jobs.task_done()


def enqueue_scraper_job(prediction_result: dict) -> bool:
    """
    Ajoute un job à la file (démarre le worker au premier appel).
    Retourne False si un job pour le même produit est déjà en file/en cours.
    """
    global _started
    name = prediction_result.get("product_name")

    # Déjà scrapé lors d'une exécution précédente ? → on ne recommence pas.
    if already_scraped(name):
        print(f"🗂️  '{name}' déjà scrapé précédemment (scraped_history.json) — job ignoré")
        return False

    if name:
        with _names_lock:
            if name in _active_names:
                print(f"⏭️  Scraper déjà en file pour '{name}' — job ignoré")
                return False
            _active_names.add(name)

    with _start_lock:
        if not _started:
            threading.Thread(target=_worker, daemon=True).start()
            _started = True

    _jobs.put(prediction_result)
    print(f"📥 Job scraper en file d'attente : {name} "
          f"(position ~{_jobs.qsize()})")
    return True
