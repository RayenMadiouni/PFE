"""
JOURNAL DU PIPELINE — traces lisibles de chaque étape, de la question du
client jusqu'à la réponse finale.

Chaque ligne suit le même format :
    [ +2.3s] [ÉTAPE   ] message
où +2.3s est le temps écoulé depuis le début du tour. Les étapes :
    SESSION    état de la mémoire de conversation au début du tour
    RÈGLE      règles métier injectées pour ce tour (prix, quantité)
    ROUTAGE    classification d'intention (pipeline routeur uniquement)
    LLM        chaque appel au modèle (modèle, durée, tokens, bascules)
    RETRIEVAL  recherche vectorielle + hybride (candidats, seuil, filtres)
    OUTIL      chaque outil exécuté par l'agent (arguments -> résultat)
    GARDE-FOU  vérification qui a DÉTECTÉ un problème (et l'action prise)
    VÉRIF      vérification passée avec succès
    ERREUR     échec technique

Activé par défaut. Mettre RAG_LOG=0 dans l'environnement pour tout couper
(ex. en production) — aucun autre code à modifier.
"""

import os
import time

ACTIF = os.environ.get("RAG_LOG", "1") != "0"

_debut_tour = None


def debut_tour(question, pipeline="agent"):
    """Bannière de début de tour : à appeler en tête de repondre()."""
    global _debut_tour
    _debut_tour = time.time()
    if not ACTIF:
        return
    print("\n" + "=" * 74)
    print(f"# NOUVEAU TOUR [{pipeline}] {time.strftime('%H:%M:%S')}")
    print(f"# Question : {question}")
    print("=" * 74)


def etape(tag, message):
    """Une ligne de trace horodatée relative au début du tour."""
    if not ACTIF:
        return
    if _debut_tour is not None:
        prefixe = f"[{time.time() - _debut_tour:+6.1f}s]"
    else:
        prefixe = "[      ]"
    print(f"{prefixe} [{tag:<9}] {message}")


def fin_tour(reponse, modele):
    """Bannière de fin de tour : réponse (tronquée) + modèle + durée totale."""
    if not ACTIF:
        return
    duree = time.time() - _debut_tour if _debut_tour is not None else 0.0
    apercu = str(reponse).replace("\n", " | ")
    if len(apercu) > 300:
        apercu = apercu[:300] + "..."
    print("-" * 74)
    print(f"# RÉPONSE FINALE en {duree:.1f}s — rédigée par : {modele}")
    print(f"# {apercu}")
    print("=" * 74 + "\n")
