"""
TEST DE COUVERTURE — envoie toutes les catégories de questions du cahier des
charges au chatbot, dans UNE MÊME session (pour que "ce produit", "cet
article"... soient résolus par la mémoire de conversation), et écrit les
réponses dans resultats_tests_questions.txt.

Usage :
    py test_questions.py
"""

import os
import time

from dotenv import load_dotenv

import orchestrator

load_dotenv()

FICHIER_RESULTATS = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "resultats_tests_questions.txt"
)

# Toutes les catégories de questions supportées (ou hors périmètre assumé)
QUESTIONS_PAR_CATEGORIE =  {
    "Conversation complète sur un seul produit alimentaire": [
        # 1. Recherche & découverte (identifie le produit une seule fois)
        "Je cherche du miel biologique",
        "Avez-vous ce produit dans un conditionnement plus grand ?",
        "Montrez-moi des alternatives moins chères à ce produit",
 
        # 2. Informations produit
        "Quels sont les ingrédients de ce produit ?",
        "Quels sont les allergènes dans ce produit alimentaire ?",
        "Quelle est sa date limite de consommation ?",
        "Y a-t-il des avis clients sur ce produit ?",
 
        # 3. Disponibilité & stock
        "Ce produit est-il en stock ?",
        "Quand sera-t-il de nouveau disponible ?",
        "Combien de temps avant rupture de stock ?",
 
        # 4. Prix & promotions
        "Y a-t-il une réduction sur ce produit ?",
        "Pourquoi le prix a-t-il changé ?",
        "Avez-vous des codes promo actuellement sur ce produit ?",
        "Quel est le prix le plus bas pour les produits de cette catégorie ?",
 
        # 5. Commande (liée au produit en cours)
        "Comment passer une commande pour ce produit ?",
        "Puis-je modifier ma commande après validation ?",
        "Quels moyens de paiement acceptez-vous pour cet article ?",
        "Puis-je payer ce produit en plusieurs fois ?",
 
        # 6. Livraison (liée au produit en cours)
        "Quel est le délai de livraison pour ce produit ?",
        "Livrez-vous ce produit à l'international ?",
        "Combien coûte la livraison de cet article ?",
        "Où est mon colis ?",
 
        # 7. Retours & remboursements (liée au produit en cours)
        "Comment retourner ce produit ?",
        "Quelle est la politique de remboursement pour cet article ?",
        "Ce produit ne me convient pas, que faire ?",
        "Combien de temps pour être remboursé ?",
    ],
}
 
 


def executer_tests():
    session = orchestrator.SessionMemoire()
    lignes = ["=" * 70, "TEST DE COUVERTURE DES TYPES DE QUESTIONS", "=" * 70]

    for categorie, questions in QUESTIONS_PAR_CATEGORIE.items():
        bloc = f"\n\n{'#' * 70}\n# {categorie}\n{'#' * 70}"
        print(bloc)
        lignes.append(bloc)

        for q in questions:
            print(f"\n>>> {q}")
            try:
                reponse = orchestrator.repondre(q, session)
            except Exception as e:
                reponse = f"[ERREUR PIPELINE] {type(e).__name__}: {e}"
            print(reponse)
            lignes.append(f"\n>>> {q}\n{reponse}")
            lignes.append(f"    [debug session] dernier_produit_id = {session.dernier_produit_id}")
            lignes.append(f"    [debug intention] {getattr(session, 'derniere_intention', None)}")
            # Petite pause pour respecter les limites de débit de l'API Groq
            time.sleep(2)

    with open(FICHIER_RESULTATS, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    print(f"\n\nRésultats écrits dans : {FICHIER_RESULTATS}")


if __name__ == "__main__":
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit("Erreur : GROQ_API_KEY non définie.")
    executer_tests()
