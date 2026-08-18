"""
REQUÊTES AGRÉGÉES — pour les questions de classement/comparaison qui n'ont
PAS de sens sémantique à chercher (ex: "meilleurs vendeurs", "prix le plus
bas d'une catégorie"). Une recherche vectorielle ne peut pas répondre à ça
correctement ; il faut une vraie requête sur la base source.

Note : cet exemple lit le JSON produit stocké dans SQLite et trie en Python.
En production avec 120k+ lignes, ces champs (sales_30d, unit_price...)
devraient être des colonnes SQL indexées séparément pour des requêtes
ORDER BY / MIN() natives et rapides, plutôt que de charger et parser le JSON
à chaque appel.
"""

import json
import os
import re
import sqlite3
import unicodedata

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "produits_source.db")


def _sans_accents(texte):
    return "".join(
        c for c in unicodedata.normalize("NFD", str(texte)) if not unicodedata.combining(c)
    )


def _correspond_au_terme(produit, terme):
    """Vrai si le produit correspond au terme demandé ("téléphone", "robe
    d'été"...). Cherche chaque mot significatif du terme dans le nom, la
    description et les tags, sans tenir compte des accents ("telephon" doit
    matcher "téléphone android" — les produits s'appellent "Smartphone ..."
    mais leurs descriptions/tags contiennent bien "téléphone")."""
    if not terme:
        return True
    champs = _sans_accents(" ".join([
        produit.get("nom", ""),
        produit.get("description_courte", ""),
        " ".join(produit.get("tags_recherche", []) or []),
    ]).lower())
    mots = re.findall(r"\w{3,}", _sans_accents(str(terme).lower()))
    # Tolérance au pluriel : "smartphones" doit matcher "smartphone"
    return all(
        m in champs or (len(m) > 4 and m.rstrip("s") in champs) for m in mots
    ) if mots else True


def _charger_produits(category=None, terme=None):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if category:
        cur.execute("SELECT data_json FROM produits WHERE category = ?", (category,))
    else:
        cur.execute("SELECT data_json FROM produits")
    produits = [json.loads(row[0]) for row in cur.fetchall()]
    conn.close()
    if terme:
        produits = [p for p in produits if _correspond_au_terme(p, terme)]
    return produits


def _prix_effectif(produit):
    """Prix réellement payé : le prix promo UNIQUEMENT si la promo est active.
    (Ne jamais faire `prix_promo or unit_price` : un prix promo résiduel d'une
    promo terminée fausserait les classements.)
    """
    prix = produit.get("prix", {})
    if prix.get("promo_active") and prix.get("prix_promo") is not None:
        return prix["prix_promo"]
    return prix.get("unit_price", float("inf"))


def _dedupe_par_nom(produits):
    """Le jeu de démo contient des produits distincts portant EXACTEMENT le
    même nom (ex: deux 'Tablette SoundWave Tab 2'). Dans un top-N affiché au
    client, on ne garde que le mieux classé de chaque nom — sinon le LLM
    fusionne les doublons et la liste paraît incohérente."""
    vus = set()
    uniques = []
    for p in produits:
        cle = (p.get("nom"), p.get("brand"))
        if cle in vus:
            continue
        vus.add(cle)
        uniques.append(p)
    return uniques


def meilleurs_vendeurs(category=None, n=5, terme=None):
    """Classement de POPULARITÉ, à défaut de vraies données de ventes dans le
    JSON de démo (en production : trier sur sales_30d, colonne SQL indexée).

    Le nombre d'avis seul est un mauvais critère ici : les review_count du jeu
    de démo sont quasi uniformes (beaucoup d'égalités à ~490-497), donc un tri
    brut remonte des produits arbitraires, parfois mal notés (3.4/5) — ce qui
    rend le "top vendeurs" illogique pour l'utilisateur. On pondère donc le
    volume d'avis par la note : popularité = review_count × (rating / 5).

    terme : restreint le classement à un type de produit ("téléphone",
    "robe"...) — "le téléphone le plus vendu" ne doit pas classer les claviers.
    """
    produits = _charger_produits(category, terme)

    def score_popularite(p):
        return p.get("review_count", 0) * (p.get("rating", 0) / 5)

    produits_tries = sorted(produits, key=score_popularite, reverse=True)
    return _dedupe_par_nom(produits_tries)[:n]


def mieux_notes(category=None, n=5, min_avis=10, terme=None):
    """Produits les mieux notés. Un minimum d'avis évite qu'un produit avec
    une seule note 5/5 batte un produit à 4.8/5 sur 300 avis. Le nombre
    d'avis départage les égalités de note."""
    produits = [
        p for p in _charger_produits(category, terme) if p.get("review_count", 0) >= min_avis
    ]
    produits_tries = sorted(
        produits,
        key=lambda p: (p.get("rating", 0), p.get("review_count", 0)),
        reverse=True,
    )
    return _dedupe_par_nom(produits_tries)[:n]


def prix_le_plus_bas(category, n=3, terme=None):
    produits = _charger_produits(category, terme)
    return sorted(produits, key=_prix_effectif)[:n]


def prix_le_plus_eleve(category, n=3, terme=None):
    produits = _charger_produits(category, terme)
    return sorted(produits, key=_prix_effectif, reverse=True)[:n]


def produits_en_promotion(category=None, n=10, terme=None):
    """Produits avec une promotion ACTIVE, triés par réduction décroissante.
    "Quelles promos ?" est un agrégat déterministe : la recherche vectorielle
    n'a aucun sens sémantique à chercher, et le LLM livré à lui-même invente
    ou nie des promos (constaté en test : 60 promos alimentaires niées)."""
    produits = [
        p for p in _charger_produits(category, terme)
        if p.get("prix", {}).get("promo_active")
    ]
    produits.sort(
        key=lambda p: p.get("prix", {}).get("pourcentage_reduction") or 0,
        reverse=True,
    )
    return _dedupe_par_nom(produits)[:n]


def compter_produits(category=None, brand=None):
    """Comptage simple ("combien de produits Nike avez-vous ?")."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    requete = "SELECT COUNT(*) FROM produits WHERE 1=1"
    params = []
    if category:
        requete += " AND category = ?"
        params.append(category)
    if brand:
        requete += " AND json_extract(data_json, '$.brand') LIKE ?"
        params.append(f"%{brand}%")
    cur.execute(requete, params)
    total = cur.fetchone()[0]
    conn.close()
    return total
