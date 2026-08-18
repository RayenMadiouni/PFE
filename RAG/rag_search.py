"""
Pipeline de recherche RAG — combine ChromaDB (pertinence sémantique) et la
base source de vérité (toutes les données réelles, toujours à jour).

Flux :
  1. ChromaDB retourne des product_id pertinents sémantiquement (sur-échantillonné,
     car aucun filtre prix/stock n'est possible à ce stade), AVEC leurs distances.
     Un SEUIL DE PERTINENCE écarte les candidats trop éloignés : une question
     sans rapport avec le catalogue ne doit PAS remonter de produits.
  2. Un SEUL lookup groupé (WHERE product_id IN (...)) va chercher les données
     ACTUELLES de ces produits dans produits_source.db
  3. Les filtres volatils (stock disponible, budget max) sont
     appliqués ICI, sur les données fraîches
  4. Le texte final envoyé au LLM est régénéré à la volée avec les valeurs
     actuelles (jamais depuis un texte pré-calculé et stocké), et inclut les
     attributs de catégorie (matière, allergènes, garantie...) pour que les
     questions INFO_PRODUIT soient réellement répondables.
"""

import json
import os
import re
import sqlite3

import chromadb

import embeddings
import pipeline_log as plog

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "produits_source.db")
CHROMA_PATH = os.path.join(BASE_DIR, "chroma_db")
COLLECTION_NAME = "produits_ecommerce"

# Distance cosine maximale pour qu'un candidat soit considéré pertinent.
# (cosine distance = 1 - similarité ; plus c'est petit, plus c'est proche)
# Calibré empiriquement sur le catalogue avec le modèle multilingue :
#   requêtes produit pertinentes  : 0.33 – 0.58
#   questions hors catalogue      : 0.59 – 0.86
# Si tu changes de modèle d'embedding, recalibre ce seuil.
SEUIL_DISTANCE = 0.58

# Client/collection ChromaDB en singleton : ne PAS recréer un PersistentClient
# à chaque requête (coûteux et inutile).
_chroma_client = None
_collection = None


def _obtenir_collection():
    global _chroma_client, _collection
    if _collection is None:
        _chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
        _collection = _chroma_client.get_collection(COLLECTION_NAME)
    return _collection


# ---------------------------------------------------------------------------
# 1. Recherche vectorielle (sur-échantillonnée + seuil de pertinence)
# ---------------------------------------------------------------------------

def rechercher_candidats(question, n_candidats=15, category=None, seuil_distance=SEUIL_DISTANCE):
    """Retourne les product_id pertinents, triés par pertinence.

    Les candidats dont la distance dépasse le seuil sont écartés : mieux vaut
    répondre "rien trouvé" que de fournir au LLM des produits hors sujet
    présentés comme contexte vérifié.
    """
    collection = _obtenir_collection()
    vecteur_question = embeddings.embed_query(question)

    filtre = {"category": category} if category else None
    resultats = collection.query(
        query_embeddings=[vecteur_question],
        n_results=n_candidats,
        where=filtre,
        include=["distances"],
    )
    ids = resultats["ids"][0]
    distances = resultats["distances"][0]
    gardes = [pid for pid, dist in zip(ids, distances) if dist <= seuil_distance]
    if ids:
        plog.etape("RETRIEVAL", f"ChromaDB : {len(ids)} candidats "
                   f"(distances {min(distances):.2f} à {max(distances):.2f}), "
                   f"{len(gardes)} sous le seuil de pertinence {seuil_distance}")
    else:
        plog.etape("RETRIEVAL", "ChromaDB : aucun candidat")
    return gardes


# ---------------------------------------------------------------------------
# 2. Lookups dans la base source
# ---------------------------------------------------------------------------

def recuperer_produits_frais(product_ids):
    """Lookup GROUPÉ (un seul aller-retour, jamais un par un)."""
    if not product_ids:
        return {}
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    placeholders = ",".join("?" for _ in product_ids)
    cur.execute(
        f"SELECT product_id, data_json FROM produits WHERE product_id IN ({placeholders})",
        product_ids,
    )
    lignes = cur.fetchall()
    conn.close()
    return {pid: json.loads(data) for pid, data in lignes}


def correspondances_nom(terme, n=15):
    """Correspondance de nom PROGRESSIVE : essaie le terme complet, puis en
    retirant les derniers mots un à un. "robe d'été pas chère" ne matche aucun
    nom, mais "robe d'été" si. S'arrête à la première longueur qui matche.

    Garde-fous : un préfixe trop court ou sans mot significatif ("ce", "un")
    n'est jamais tenté — LIKE '%ce%' matcherait la moitié du catalogue. Et si
    le terme d'origine a 3 mots ou plus, on ne descend jamais à UN seul mot :
    "Smartphone Galaxy Ultra 25" ne doit pas finir par matcher tous les
    smartphones — mieux vaut "introuvable" honnête."""
    # "Nom (Marque)" : format exact des textes montrés au LLM ("Miel de thym
    # biologique 250g (DeliciaBio)"). Sans ce traitement, les parenthèses font
    # échouer le LIKE sur le terme complet, la correspondance progressive
    # retire alors la marque, et le premier HOMONYME d'une autre marque est
    # retourné — le client reçoit le stock/prix du mauvais produit (constaté
    # en test : fiche GourmetPlus servie pour une question sur le DeliciaBio).
    # On matche donc nom ET marque quand ce format est présent.
    m = re.match(r"^(?P<nom>[^()]+?)\s*\((?P<marque>[^()]+)\)\s*$", str(terme).strip())
    if m:
        hits = rechercher_par_nom(m.group("nom"), n=n, marque=m.group("marque"))
        if hits:
            return hits
        # Marque introuvable pour ce nom : on retombe sur la recherche par nom
        # seul (comportement d'origine), qui reste honnête via le texte de fiche
        terme = m.group("nom")

    mots = str(terme).split()[:6]
    k_minimum = 2 if len(mots) >= 3 else 1
    for k in range(len(mots), k_minimum - 1, -1):
        prefixe = " ".join(mots[:k])
        if len(prefixe) < 4 or not re.search(r"\w{3,}", prefixe):
            continue
        hits = rechercher_par_nom(prefixe, n=n)
        if hits:
            return hits
        # Tolérance au PLURIEL : "vestes" ne matche pas "Veste en jean" en
        # LIKE (constaté en test : la recherche hybride perdait son volet
        # lexical et le vectoriel montrait des robes). On retente au
        # singulier — même logique que _correspond_au_terme côté agrégats.
        # Les mots-outils ne se dé-pluralisent pas : "pâtes SANS gluten"
        # deviendrait "pâte SAN gluten" et ne matcherait plus rien. Les
        # pluriels en -eaux (manteaux, chapeaux) perdent leur x — ils ne se
        # terminent pas par s et échappaient à la règle.
        _INVARIABLES = {"sans", "des", "les", "ses", "mes", "tes", "nos", "vos",
                        "plus", "moins", "gros", "bas", "pas", "gris", "prix"}

        def _au_singulier(mot):
            if mot.lower() in _INVARIABLES:
                return mot
            if len(mot) > 4 and mot.lower().endswith("eaux"):
                return mot[:-1]                     # manteaux -> manteau
            if len(mot) > 3 and mot.endswith("s"):
                return mot[:-1]                     # vestes -> veste
            return mot

        singulier = " ".join(_au_singulier(m) for m in prefixe.split())
        if singulier != prefixe:
            hits = rechercher_par_nom(singulier, n=n)
            if hits:
                return hits
    return []


def rechercher_par_nom(nom, n=3, marque=None):
    """Recherche LEXICALE par nom/marque dans la base source.

    Complète la recherche vectorielle : quand l'utilisateur nomme un produit
    précis ("le Jean slim Zalyn"), un match SQL direct est plus fiable qu'un
    embedding. Retourne une liste de produits (données fraîches).

    marque : filtre supplémentaire sur la marque — indispensable pour départager
    les HOMONYMES du catalogue (plusieurs "Miel de thym biologique 250g" de
    marques différentes, avec des prix et stocks différents).
    """
    if not nom or not nom.strip():
        return []
    motif = f"%{nom.strip()}%"
    requete = """
        SELECT data_json FROM produits
        WHERE (json_extract(data_json, '$.nom') LIKE ?
           OR (json_extract(data_json, '$.nom') || ' ' || json_extract(data_json, '$.brand')) LIKE ?)
        """
    params = [motif, motif]
    if marque and str(marque).strip():
        requete += " AND json_extract(data_json, '$.brand') LIKE ?"
        params.append(f"%{str(marque).strip()}%")
    requete += " LIMIT ?"
    params.append(n)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute(requete, params)
    lignes = cur.fetchall()
    conn.close()
    return [json.loads(row[0]) for row in lignes]


# ---------------------------------------------------------------------------
# 3. Filtres volatils (appliqués sur les données FRAÎCHES, pas dans ChromaDB)
# ---------------------------------------------------------------------------

def prix_effectif(produit):
    """Prix réellement payé : le prix promo UNIQUEMENT si la promo est active.
    (Ne jamais faire `prix_promo or unit_price` : un prix promo résiduel d'une
    promo terminée fausserait les filtres et les classements.)
    """
    prix = produit.get("prix", {})
    if prix.get("promo_active") and prix.get("prix_promo") is not None:
        return prix["prix_promo"]
    return prix.get("unit_price", 0)


def filtrer_produits(produits, en_stock_uniquement=False, prix_max=None):
    """Filtres volatils : stock et budget uniquement. Taille et couleur ne
    sont plus des filtres durs : les variantes (avec leur stock) figurent dans
    le texte de contexte, et le LLM de réponse s'appuie dessus — décision
    prise après que l'extraction taille/couleur par le routeur a causé plus de
    bugs (filtres fantômes) que de bénéfices."""
    resultat = []
    for p in produits:
        if en_stock_uniquement and p.get("stock", {}).get("stock_qty_total", 0) <= 0:
            continue
        if prix_max is not None and prix_effectif(p) > prix_max:
            continue
        resultat.append(p)
    return resultat


# ---------------------------------------------------------------------------
# 4. Régénération du texte final à partir des données fraîches
# ---------------------------------------------------------------------------

def _formater_attributs(attrs):
    """Formate les attributs de catégorie (matière, allergènes, garantie,
    variantes...) en texte lisible. Les données viennent du lookup live, donc
    même le stock par variante est frais."""
    parties = []
    for cle, valeur in attrs.items():
        nom_cle = cle.replace("_", " ")
        if isinstance(valeur, dict):
            sous = "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in valeur.items())
            parties.append(f"{nom_cle} : {sous}")
        elif isinstance(valeur, list):
            if valeur and isinstance(valeur[0], dict):
                lignes = []
                for v in valeur:
                    # Jamais de quantité exacte par variante non plus : le
                    # stock chiffré devient disponible/épuisé.
                    morceaux = []
                    for k in v.keys():
                        if k == "code_barre":
                            continue
                        if k == "stock":
                            morceaux.append("disponible" if (v[k] or 0) > 0 else "épuisé")
                        else:
                            morceaux.append(f"{k}={v[k]}")
                    lignes.append(", ".join(morceaux))
                parties.append(f"{nom_cle} : {' / '.join(lignes)}")
            elif valeur:
                parties.append(f"{nom_cle} : {', '.join(str(v) for v in valeur)}")
        elif valeur not in (None, ""):
            parties.append(f"{nom_cle} : {valeur}")
    return ". ".join(parties)


def construire_texte_resume(produit):
    """Version COURTE pour les LISTES de résultats (recherche découverte,
    classements) : juste ce qu'il faut pour choisir — nom, prix, dispo,
    2-3 atouts, note. La fiche complète (construire_texte_contexte) est
    réservée aux questions sur UN produit précis ; sinon le LLM recopie
    toute la fiche technique dans une simple réponse de recherche."""
    prix = produit.get("prix", {})
    stock = produit.get("stock", {})
    attrs = produit.get("attributs_categorie", {})

    if prix.get("promo_active") and prix.get("prix_promo") is not None:
        prix_txt = f"{prix.get('prix_promo')} TND (promo -{prix.get('pourcentage_reduction')}%, au lieu de {prix.get('unit_price')} TND)"
    else:
        prix_txt = f"{prix.get('unit_price')} TND"

    en_stock = stock.get("stock_qty_total", 0) > 0
    stock_txt = "en stock" if en_stock else "rupture de stock"

    # Quelques attributs clés seulement (pas la fiche technique complète)
    cles_resume = ("matiere", "genre", "saison", "poids_net", "origine", "garantie")
    atouts = [f"{attrs[c]}" for c in cles_resume if attrs.get(c)]

    # Tailles/couleurs réellement disponibles, résumées (pas variante par variante)
    variantes = attrs.get("variantes")
    if isinstance(variantes, list) and variantes:
        tailles = sorted({v["taille"] for v in variantes if v.get("stock", 0) > 0 and v.get("taille")})
        couleurs = sorted({v["couleur"] for v in variantes if v.get("stock", 0) > 0 and v.get("couleur")})
        if tailles:
            atouts.append(f"tailles dispo : {', '.join(tailles)}")
        if couleurs:
            atouts.append(f"couleurs dispo : {', '.join(couleurs)}")

    avis_txt = f", note {produit.get('rating')}/5" if produit.get("rating") is not None else ""
    atouts_txt = f" ({'; '.join(atouts)})" if atouts else ""

    # Pas d'ID produit dans ce texte : il part dans des réponses lues par le
    # client, et un code interne ("ELEC_002272") n'a rien à y faire.
    return (
        f"{produit.get('nom')} ({produit.get('brand')}) : "
        f"{produit.get('description_courte', '')}{atouts_txt}. "
        f"{prix_txt}, {stock_txt}{avis_txt}."
    )


def construire_texte_contexte(produit):
    """Reconstruit un texte complet (avec prix/stock ACTUELS) pour le contexte LLM.
    Toujours recalculé à la volée à partir des données live — jamais lu depuis
    un champ pré-stocké qui pourrait être obsolète.

    Inclut les attributs de catégorie et les avis : sans eux, les questions
    INFO_PRODUIT (matière, allergènes, garantie, note...) seraient sans réponse
    et pousseraient le LLM à inventer.
    """
    prix = produit.get("prix", {})
    stock = produit.get("stock", {})
    livraison = produit.get("livraison", {})
    retours = produit.get("retours", {})
    commande = produit.get("commande", {})
    attrs = produit.get("attributs_categorie", {})

    prix_txt = f"{prix.get('unit_price')} TND"
    if prix.get("promo_active") and prix.get("prix_promo") is not None:
        prix_txt += f" (en promotion à {prix.get('prix_promo')} TND, -{prix.get('pourcentage_reduction')}%"
        if prix.get("date_fin_promo"):
            prix_txt += f" jusqu'au {prix.get('date_fin_promo')}"
        prix_txt += ")"

    # RÈGLE MÉTIER : jamais de quantité exacte en stock dans le contexte LLM.
    # Ce qui n'est pas dans le contexte ne peut pas fuiter dans la réponse —
    # plus fiable que d'interdire au modèle de recopier un chiffre qu'il voit.
    stock_txt = "En stock" if stock.get("stock_qty_total", 0) > 0 else "Rupture de stock"
    if stock.get("date_reappro_estimee"):
        stock_txt += f", réapprovisionnement estimé le {stock['date_reappro_estimee']}"

    avis_txt = ""
    if produit.get("rating") is not None:
        avis_txt = f"Avis clients : {produit.get('rating')}/5 ({produit.get('review_count', 0)} avis). "

    attrs_txt = _formater_attributs(attrs)
    if attrs_txt:
        attrs_txt = f"Caractéristiques : {attrs_txt}. "

    paiement_txt = ""
    if commande.get("moyens_paiement"):
        paiement_txt = f"Paiement : {', '.join(commande['moyens_paiement'])}. "

    # Pas d'ID produit ici non plus : le LLM recopierait ce code interne dans
    # la réponse au client. La traçabilité passe par la session, pas par le texte.
    return (
        f"{produit.get('nom')} ({produit.get('brand')}). "
        f"{produit.get('description_courte', '')} "
        f"{attrs_txt}"
        f"Prix actuel : {prix_txt}. Stock actuel : {stock_txt}. "
        f"{avis_txt}"
        f"Livraison : {livraison.get('delai_estime_jours')} jours, {livraison.get('cout_livraison')} TND"
        f"{' (gratuite dès ' + str(livraison.get('livraison_gratuite_a_partir_de')) + ' TND)' if livraison.get('livraison_gratuite_a_partir_de') else ''}"
        f"{', livraison internationale disponible' if livraison.get('international') else ', pas de livraison internationale pour ce produit'}. "
        f"{paiement_txt}"
        f"Retour sous {retours.get('delai_retour_jours')} jours"
        f"{' (' + retours.get('conditions') + ')' if retours.get('conditions') else ''}."
    )


# ---------------------------------------------------------------------------
# 5. Fonction principale du pipeline
# ---------------------------------------------------------------------------

def rechercher(question, n_resultats=5, category=None, en_stock_uniquement=False,
               prix_max=None, prioriser_stock=True,
               mode_contexte="complet", nom_produit=None):
    """Recherche HYBRIDE : lexicale (nom) + sémantique, avec fraîcheur garantie.

    nom_produit : terme produit extrait par le routeur ("veste en jean",
    "pull en laine"...). Les produits dont le NOM contient ce terme passent
    en tête des candidats. Indispensable : l'embedding classe les voisins
    sémantiques (chinos, t-shirts) au coude-à-coude avec le produit demandé,
    et le vrai "pull en laine" peut se faire éjecter du top-N par des t-shirts.

    Sur-échantillonne (3x n_resultats) car le filtrage volatile se fait APRÈS
    le lookup live, donc certains candidats peuvent être écartés.

    prioriser_stock : à pertinence comparable, les produits DISPONIBLES passent
    devant ceux en rupture (tri stable : l'ordre de pertinence est conservé à
    l'intérieur de chaque groupe). On ne cache pas les ruptures — recommander
    en premier un produit inachetable est juste une mauvaise expérience d'achat.

    Retourne un dict :
      {
        "resultats": [{"produit": ..., "texte_contexte": ...}, ...],
        "note": None | str  # explication si des candidats ont été écartés,
                            # à INCLURE dans le contexte LLM pour que la
                            # réponse puisse l'expliquer à l'utilisateur
      }
    """
    plog.etape("RETRIEVAL", f"recherche hybride : {question!r} "
               f"(catégorie={category}, prix_max={prix_max}, "
               f"stock_uniquement={en_stock_uniquement}, terme_nom={nom_produit!r})")
    n_candidats = max(n_resultats * 3, 15)
    candidats_ids = rechercher_candidats(question, n_candidats=n_candidats, category=category)

    # Fusion hybride : les correspondances EXACTES sur le nom passent devant
    # les voisins sémantiques (une correspondance de nom est un signal de
    # pertinence plus fort qu'une proximité d'embedding, et elle n'est pas
    # soumise au seuil de distance). Ordre : produits matchés par le nom ET
    # bien classés en vectoriel d'abord (dans l'ordre vectoriel, qui reflète
    # les qualificatifs de la question comme "d'été"), puis les autres matchs
    # de nom, puis le reste du vectoriel.
    if nom_produit:
        exacts = correspondances_nom(nom_produit, n=n_candidats)
        if category:
            exacts = [p for p in exacts if p.get("category") == category]
        ids_exacts = [p["product_id"] for p in exacts if p.get("product_id")]
        if ids_exacts:
            plog.etape("RETRIEVAL", f"fusion lexicale : {len(ids_exacts)} correspondance(s) "
                       f"de nom pour {nom_produit!r} placée(s) en tête")
        set_exacts = set(ids_exacts)
        set_vec = set(candidats_ids)
        candidats_ids = (
            [i for i in candidats_ids if i in set_exacts]
            + [i for i in ids_exacts if i not in set_vec]
            + [i for i in candidats_ids if i not in set_exacts]
        )

    if not candidats_ids:
        return {
            "resultats": [],
            "note": "Aucun produit du catalogue ne correspond à cette recherche.",
        }

    produits_frais_par_id = recuperer_produits_frais(candidats_ids)

    # Garde l'ordre de pertinence de ChromaDB, en ignorant les produits
    # retirés du catalogue depuis l'indexation (id présent dans Chroma
    # mais absent de la base source)
    produits_ordonnes = [
        produits_frais_par_id[pid] for pid in candidats_ids if pid in produits_frais_par_id
    ]

    produits_filtres = filtrer_produits(
        produits_ordonnes,
        en_stock_uniquement=en_stock_uniquement,
        prix_max=prix_max,
    )

    if prioriser_stock and not en_stock_uniquement:
        produits_filtres = sorted(
            produits_filtres,
            key=lambda p: p.get("stock", {}).get("stock_qty_total", 0) <= 0,
        )

    resultat_final = produits_filtres[:n_resultats]
    plog.etape("RETRIEVAL", f"lookup frais : {len(produits_ordonnes)} produits, "
               f"{len(produits_filtres)} après filtres volatils, "
               f"top {len(resultat_final)} servi : "
               f"{[p.get('nom') for p in resultat_final]}")

    # Repli VISIBLE : si le filtrage a écarté des candidats pertinents, on le
    # dit dans une note destinée au contexte LLM (pas un simple print console
    # que personne ne voit) pour que la réponse puisse l'expliquer.
    note = None
    nb_ecartes = len(produits_ordonnes) - len(produits_filtres)
    if nb_ecartes > 0 and len(resultat_final) < n_resultats:
        criteres = []
        if en_stock_uniquement:
            criteres.append("disponibilité en stock")
        if prix_max is not None:
            criteres.append(f"budget max {prix_max} TND")
        note = (
            f"{nb_ecartes} produit(s) pertinent(s) ont été écartés car ils ne "
            f"respectent pas les critères demandés ({', '.join(criteres) or 'filtres'}). "
            f"Si aucun résultat ne convient, proposer d'élargir les critères."
        )

    formater = construire_texte_resume if mode_contexte == "resume" else construire_texte_contexte
    return {
        "resultats": [
            {"produit": p, "texte_contexte": formater(p)}
            for p in resultat_final
        ],
        "note": note,
    }


if __name__ == "__main__":
    reponse = rechercher(
        "robe légère pour l'été pas chère",
        n_resultats=3,
        category="Vêtement",
        en_stock_uniquement=True,
        prix_max=100,
    )
    for r in reponse["resultats"]:
        print("\n" + r["texte_contexte"])
    if reponse["note"]:
        print("\n[note] " + reponse["note"])

    print("\n--- Question hors catalogue (doit retourner 0 résultat) ---")
    hors_sujet = rechercher("vendez-vous des voitures d'occasion ?", n_resultats=3)
    print(f"Résultats : {len(hors_sujet['resultats'])} — note : {hors_sujet['note']}")
