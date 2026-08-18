"""
ÉTAPE 3 DU PLAN DE MIGRATION — comparaison côte à côte des deux pipelines :
  A) orchestrator.repondre  (routage par catégories + garde-fous)
  B) agent.repondre         (tool calling + historique de conversation)

Chaque question du scénario de test est posée aux DEUX pipelines (chacun avec
sa propre session), et les réponses sont écrites côte à côte dans
resultats_comparaison.txt pour décider de la bascule.

Usage : py comparaison_pipelines.py
"""

import os
import time

from dotenv import load_dotenv

import agent
import orchestrator
from test_questions import QUESTIONS_PAR_CATEGORIE

load_dotenv()

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultats_comparaison.txt")


def executer():
    session_a = orchestrator.SessionMemoire()
    session_b = orchestrator.SessionMemoire()
    lignes = ["=" * 70, "COMPARAISON  A=routage actuel  |  B=agent à outils", "=" * 70]

    for categorie, questions in QUESTIONS_PAR_CATEGORIE.items():
        lignes.append(f"\n\n{'#' * 70}\n# {categorie}\n{'#' * 70}")
        for q in questions:
            print(f"\n>>> {q}")
            try:
                ra = orchestrator.repondre(q, session_a)
            except Exception as e:
                ra = f"[ERREUR] {e}"
            try:
                rb = agent.repondre(q, session_b)
            except Exception as e:
                rb = f"[ERREUR] {e}"
            lignes.append(f"\n>>> {q}")
            lignes.append(f"--- A (routage) ---\n{ra}")
            lignes.append(f"--- B (agent) ---\n{rb}")
            time.sleep(2)

    with open(FICHIER, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    print(f"\nComparaison écrite dans : {FICHIER}")


if __name__ == "__main__":
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit("Erreur : GROQ_API_KEY non définie.")
    executer()
