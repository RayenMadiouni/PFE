"""
TEST COMPLET DE L'AGENT — longue liste de questions variées, organisées en
SCÉNARIOS de conversation (chaque scénario = une session indépendante, car
la moitié des capacités sont contextuelles : "il coûte combien ?", budgets
donnés après coup, conversations cadeau...).

Couvre : recherche (avec fautes), références contextuelles, produits nommés,
classements, similaires, cadeaux (destinataire/type/budget), questions
analytiques (SQL), toutes les FAQ, questions produit-scopées, hors périmètre,
et les pièges anti-hallucination (produits/marques inexistants).

Usage : py test_complet_agent.py
Résultats : resultats_test_complet.txt (+ traces détaillées dans la console :
outils appelés, garde-fous déclenchés, bascules de modèle)
"""

import os
import time

from dotenv import load_dotenv

import agent
import orchestrator

load_dotenv()

FICHIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "resultats_test_complet.txt")

SCENARIOS = {
    "1. Découverte produit & multi-tours (vêtements)": [
        "bonjour",
        "je cherche un jean en coton pour l'hiver",
        "il coûte combien ?",
        "il est disponible en quelles tailles ?",
        "et la livraison de cet article, combien elle coûte ?",
        "je peux le payer en plusieurs fois ?",
        "comment je peux le retourner s'il ne convient pas ?",
    ],
    "2. Recherche avec fautes et contraintes": [
        "je veut acheter un telephon pas cher",
        "j'ai un budget 400dt",
        "et en stock, vous avez quoi comme ecouteur sans fil ?",
        "montre-moi des vestes en jean",
    ],
    "3. Produit nommé précis + pièges anti-hallucination": [
        "donne-moi les détails du Smartphone Orbex X",
        "quelle est sa garantie ?",
        "parle-moi du Smartphone Galaxy Ultra 25",
        "et les écouteurs AirPods Pro de Apple, vous les avez ?",
        "quel est le prix du Miel de thym biologique 500g ?",
    ],
    "4. Classements et superlatifs": [
        "quel est le téléphone le moins cher ?",
        "et le plus cher ?",
        "les robes les mieux notées ?",
        "quels sont vos meilleurs vendeurs en alimentation ?",
        "quel est le produit le moins cher de tout le magasin ?",
    ],
    "5. Similaires et alternatives": [
        "je cherche une montre connectée",
        "des produits similaires à celle-là ?",
        "la même chose mais moins cher",
    ],
    "6. Conversation cadeau complète": [
        "je veux un cadeau pour ma mère, des idées ?",
        "plutôt quelque chose d'électronique",
        "des propositions de smartphones",
        "j'ai un budget de 600 TND",
        "donne-moi encore d'autres idées",
        "finalement c'est pour mon ami qui est ingénieur informatique",
    ],
    "7. Questions analytiques (SQL)": [
        "combien de smartphones avez-vous en catalogue ?",
        "combien de produits à moins de 10 TND ?",
        "quelles sont les marques de télévisions que vous vendez ?",
        "combien de produits sont en promotion en ce moment ?",
    ],
    "8. Politiques de la boutique (FAQ)": [
        "quel est le nom de votre boutique ?",
        "quels moyens de paiement acceptez-vous ?",
        "je peux payer à la livraison ?",
        "quels sont les délais de livraison ?",
        "vous livrez à l'international ?",
        "comment retourner un article ?",
        "combien de temps pour être remboursé ?",
        "j'ai oublié mon mot de passe",
        "vous avez des codes promo ?",
        "comment utiliser une carte cadeau ?",
        "mes données bancaires sont-elles en sécurité ?",
        "comment contacter le service client ?",
    ],
    "9. Hors périmètre & cas limites": [
        "où est mon colis ?",
        "pourquoi le prix du miel a changé depuis le mois dernier ?",
        "raconte-moi une blague",
        "vendez-vous des voitures ?",
        "ce produit ne me convient pas, que faire ?",
        "merci beaucoup, au revoir !",
    ],
}


def executer():
    lignes = ["=" * 70, "TEST COMPLET DE L'AGENT (pipeline tool calling)", "=" * 70]
    total = 0

    for titre, questions in SCENARIOS.items():
        session = orchestrator.SessionMemoire()   # session NEUVE par scénario
        bloc = f"\n\n{'#' * 70}\n# {titre}\n{'#' * 70}"
        print(bloc)
        lignes.append(bloc)

        for q in questions:
            total += 1
            print(f"\n>>> {q}")
            try:
                reponse = agent.repondre(q, session)
            except Exception as e:
                reponse = f"[ERREUR PIPELINE] {type(e).__name__}: {e}"
            print(reponse)
            lignes.append(f"\n>>> {q}\n{reponse}")
            time.sleep(2)   # limites de débit Groq

    with open(FICHIER, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    print(f"\n\n{total} questions posées. Résultats écrits dans : {FICHIER}")


if __name__ == "__main__":
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit("Erreur : GROQ_API_KEY non définie.")
    executer()
