"""
AGENT À OUTILS (tool calling) — nouveau pipeline de réponse.

Principe : au lieu d'un routeur à catégories fermées + branches codées, le LLM
reçoit la conversation COMPLÈTE (historique inclus) et une BOÎTE À OUTILS.
Il choisit lui-même quel(s) outil(s) appeler et avec quels arguments ; le code
exécute (nos fonctions déjà testées : recherche hybride, agrégats, FAQ...) et
le LLM rédige la réponse à partir des résultats.

Ce qui reste déterministe (anti-hallucination) :
  - les IMPLÉMENTATIONS des outils (prix effectif, accents, tri, fraîcheur SQL)
  - les textes FAQ (retournés mot pour mot à l'agent)
  - la vérification des prix cités dans la réponse finale
  - l'outil SQL : vue propre + connexion LECTURE SEULE + SELECT uniquement

Utilisation :
    import agent, orchestrator
    session = orchestrator.SessionMemoire()
    print(agent.repondre("je cherche un jean", session))

Ou en chat : py agent.py
"""

import difflib
import json
import re
import sqlite3

import aggregate_queries
import faq_data
import intent_router          # appel_llm_avec_retry (retries + secours + reasoning)
import orchestrator           # SessionMemoire, vérif prix, nettoyage raisonnement
import pipeline_log as plog
import rag_search

MODELE_AGENT = "qwen/qwen3.6-27b"
MAX_TOURS_OUTILS = 3          # garde-fou anti-boucle d'appels d'outils

# ---------------------------------------------------------------------------
# Étape 1 du plan : VUE SQL PROPRE (colonnes plates + logique métier encodée)
# ---------------------------------------------------------------------------
# Le prix_effectif (promo appliquée SEULEMENT si promo_active) est calculé ICI,
# une seule fois — le LLM qui écrit du SQL ne peut plus se tromper sur les promos.

VUE_PRODUITS = """
CREATE VIEW IF NOT EXISTS produits_vue AS
SELECT
    product_id,
    json_extract(data_json, '$.nom')                AS nom,
    json_extract(data_json, '$.brand')              AS marque,
    category                                        AS univers,
    json_extract(data_json, '$.description_courte') AS description,
    json_extract(data_json, '$.prix.unit_price')    AS prix_normal,
    json_extract(data_json, '$.prix.promo_active')  AS promo_active,
    json_extract(data_json, '$.prix.prix_promo')    AS prix_promo,
    CASE
        WHEN json_extract(data_json, '$.prix.promo_active')
             AND json_extract(data_json, '$.prix.prix_promo') IS NOT NULL
        THEN json_extract(data_json, '$.prix.prix_promo')
        ELSE json_extract(data_json, '$.prix.unit_price')
    END                                             AS prix_effectif,
    json_extract(data_json, '$.stock.stock_qty_total') AS stock,
    json_extract(data_json, '$.rating')             AS note,
    json_extract(data_json, '$.review_count')       AS nb_avis
FROM produits
"""


def _assurer_vue():
    conn = sqlite3.connect(rag_search.DB_PATH)
    conn.execute(VUE_PRODUITS)
    conn.commit()
    conn.close()


_assurer_vue()

# ---------------------------------------------------------------------------
# GARDE-FOU ANTI-HALLUCINATION 1b : traçabilité des produits.
# Chaque outil enregistre les NOMS des produits qu'il a réellement retournés
# (session.noms_produits_outils). Après génération, tout produit cité dans la
# réponse doit figurer dans cet ensemble — sinon le LLM l'a inventé (constaté
# en test : "Enceinte Zenlite SoundBox", "Pulsar Watch Pro"... avec prix et
# notes plausibles mais fictifs) et on force une régénération avec outil.
# ---------------------------------------------------------------------------

def _norm(texte):
    return aggregate_queries._sans_accents(str(texte)).lower().strip()


_cache_noms_catalogue = None


def _noms_catalogue():
    """Ensemble des noms de produits du catalogue (normalisés), pour détecter
    un nom réel cité sans passage par un outil. Calculé une fois."""
    global _cache_noms_catalogue
    if _cache_noms_catalogue is None:
        conn = sqlite3.connect(f"file:{rag_search.DB_PATH}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT json_extract(data_json, '$.nom') FROM produits")
        _cache_noms_catalogue = {_norm(r[0]) for r in cur.fetchall() if r[0]}
        conn.close()
    return _cache_noms_catalogue


def _enregistrer_noms(session, produits):
    """Trace les produits réellement servis par un outil (pour la vérification
    des citations ET l'anti-répétition des suggestions)."""
    if session is None:
        return
    noms = getattr(session, "noms_produits_outils", None)
    if noms is None:
        noms = session.noms_produits_outils = set()
    for p in produits:
        if p.get("nom"):
            noms.add(_norm(p["nom"]))


def _produits_cites_non_autorises(reponse, session):
    """Liste des produits cités dans la réponse qui ne proviennent d'aucun
    outil de la session. Deux détections complémentaires :
    - les lignes de la réponse contenant un prix (TND) : leurs segments en
      **gras** sont des produits présentés -> doivent être connus des outils ;
    - tout nom RÉEL du catalogue présent dans la réponse -> idem."""
    autorises = getattr(session, "noms_produits_outils", set())

    def est_autorise(candidat):
        c = _norm(candidat)
        return any(a in c or c in a for a in autorises)

    # Étiquettes de mise en forme, PAS des produits : "**Prix :** 99 TND"
    # déclenchait un faux positif et une régénération inutile.
    etiquettes = re.compile(
        r"^(prix|note|disponibilit[ée]|stock|livraison|paiement|retour|promo|garantie|"
        r"attention|conseil|astuce|important|remarque|bon [àa] savoir|[àa] noter|total)\b",
        re.IGNORECASE,
    )

    violations = []
    lignes = reponse.splitlines()
    for i, ligne in enumerate(lignes):
        avec_prix = bool(re.search(r"\d\s*(TND|DT)\b", ligne, re.IGNORECASE))
        est_liste = bool(re.match(r"\s*(?:[-*•]|\d+\.)\s", ligne))
        # Depuis la règle "prix sur demande", une liste de produits peut ne
        # contenir AUCUN prix : le prix n'est plus le seul signal "cette ligne
        # présente un produit" (constaté : 3 miels inventés passés sans prix,
        # le contrôle sautait toutes les lignes). Les listes sont donc
        # examinées aussi, avec ou sans prix.
        if not avec_prix and not est_liste:
            continue
        for m_gras in re.finditer(r"\*\*(.+?)\*\*", ligne):
            gras = m_gras.group(1)
            if not re.search(r"[A-Za-zÀ-ÿ]{4,}", gras) or etiquettes.match(gras.strip()):
                continue  # prix/chiffre ou étiquette de mise en forme
            if not avec_prix:
                # Sans prix sur la ligne, on ne contrôle que les gras qui
                # PRÉSENTENT un produit (3 formats constatés en test :
                # "**Miel de fleurs bio (NaturePure)**", "**Pâtes Barilla**
                # (Barilla)", "1. **Enceinte JBL Flip 6** : ...") — pas le
                # gras d'emphase ("**Attention**") ni les intitulés de
                # section ("**Pour le pull chaud :**").
                marque_apres = ligne[m_gras.end():m_gras.end() + 2].lstrip().startswith("(")
                debut_item = bool(re.match(r"\s*(?:[-*•]|\d+\.)\s*$", ligne[:m_gras.start()]))
                nom_produit_probable = (
                    "(" in gras or marque_apres
                    or (debut_item and len(gras.split()) >= 2
                        and not gras.rstrip().endswith(":"))
                )
                if not nom_produit_probable:
                    continue
            if not est_autorise(gras):
                violations.append(gras.strip())
        # Ligne de LISTE de produit (puce/numéro) avec un prix : un produit
        # connu des outils doit apparaître dans la ligne OU dans les 2 lignes
        # précédentes (mise en forme "1. **Produit**" puis "* Prix : X TND").
        # Exception : les lignes de POLITIQUE ("livraison gratuite dès 80
        # TND") portent un montant sans être des produits — les contrôler
        # déclenchait une régénération à tort.
        if avec_prix and est_liste and not re.search(
                r"livraison|paiement|retour|garantie|frais|gratuit", ligne, re.IGNORECASE):
            fenetre = _norm(" ".join(lignes[max(0, i - 4):i + 1]))
            if not any(a in fenetre for a in autorises):
                violations.append(ligne.strip()[:60])
    reponse_norm = _norm(reponse)
    for nom in _noms_catalogue():
        if len(nom) >= 8 and nom in reponse_norm and not est_autorise(nom):
            violations.append(nom)
    return violations


# ---------------------------------------------------------------------------
# Implémentation des OUTILS (enveloppes des fonctions existantes)
# ---------------------------------------------------------------------------

def _resume(produits, session=None, referent=True):
    if session is not None and produits:
        session.memoriser_produits(produits, definir_referent=referent)
        _enregistrer_noms(session, produits)
    return [rag_search.construire_texte_resume(p) for p in produits]


def outil_rechercher_produits(session, texte, univers=None, prix_max=None, en_stock=False):
    recherche = rag_search.rechercher(
        texte,
        n_resultats=5,
        category=univers,
        prix_max=prix_max,
        en_stock_uniquement=bool(en_stock),
        mode_contexte="resume",
        nom_produit=orchestrator._terme_produit(texte),
    )
    produits = [r["produit"] for r in recherche["resultats"]]
    if session is not None and produits:
        session.memoriser_produits(produits)
        _enregistrer_noms(session, produits)
    return {
        "resultats": [r["texte_contexte"] for r in recherche["resultats"]],
        "note": recherche["note"],
    }


def outil_fiche_produit(session, nom):
    correspondances = rag_search.correspondances_nom(nom, n=3)
    if not correspondances:
        return {"erreur": f"Aucun produit dont le nom correspond à « {nom} »."}
    if session is not None:
        session.memoriser_produits(correspondances)
        _enregistrer_noms(session, correspondances)
    return {"fiches": [rag_search.construire_texte_contexte(p) for p in correspondances[:2]]}


def outil_produit_en_discussion(session):
    if session is None or not session.dernier_produit_id:
        return {"erreur": "Aucun produit n'est en cours de discussion. Demande au client de préciser le produit."}
    frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
    produit = frais.get(session.dernier_produit_id)
    if not produit:
        return {"erreur": "Le produit discuté n'existe plus au catalogue."}
    _enregistrer_noms(session, [produit])
    return {"fiche": rag_search.construire_texte_contexte(produit)}


def outil_classement(session, critere, univers=None, type_produit=None, n=5):
    n = max(1, min(int(n or 5), 10))
    if critere == "prix_croissant":
        produits = aggregate_queries.prix_le_plus_bas(univers, n=n, terme=type_produit)
    elif critere == "prix_decroissant":
        produits = aggregate_queries.prix_le_plus_eleve(univers, n=n, terme=type_produit)
    elif critere == "mieux_note":
        produits = aggregate_queries.mieux_notes(category=univers, n=n, terme=type_produit)
    else:
        produits = aggregate_queries.meilleurs_vendeurs(category=univers, n=n, terme=type_produit)
    if not produits:
        return {"erreur": f"Aucun produit trouvé pour ce classement (type={type_produit}, univers={univers})."}
    lignes = _resume(produits, session, referent=False)
    return {
        "important": "Liste DÉJÀ TRIÉE — la présenter dans cet ordre exact, sans en omettre.",
        "classement": [f"{i}. {l}" for i, l in enumerate(lignes, start=1)],
    }


# Gourmandises qui s'offrent — le reste de l'Alimentation est de l'épicerie
# du quotidien (fromage, lentilles, sardines...) et n'a rien à faire dans un
# pool de cadeaux, sauf si le PROFIL du destinataire le justifie explicitement.
_MOTIF_GOURMAND_CADEAU = re.compile(
    r"miel|chocolat|datte|caf[ée]|th[ée]\b|confiture", re.IGNORECASE
)
_MOTIF_PROFIL_ALIMENTAIRE = re.compile(
    r"cuisin|gourmand|gourmet|chef|aliment|manger|p[âa]tisser", re.IGNORECASE
)


_cache_types_catalogue = None


def _types_catalogue():
    """{univers: [types de produits]} dérivé du catalogue (premier mot des
    noms : Montre, Robe, Miel...). Sert au CIBLAGE : savoir ce qu'on cherche
    avant de chercher. Calculé une fois, déterministe."""
    global _cache_types_catalogue
    if _cache_types_catalogue is None:
        conn = sqlite3.connect(f"file:{rag_search.DB_PATH}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute("SELECT DISTINCT category, json_extract(data_json, '$.nom') FROM produits")
        types = {}
        for cat, nom in cur.fetchall():
            if not nom:
                continue
            premier_mot = nom.split()[0]
            if len(premier_mot) >= 3:
                types.setdefault(cat, set()).add(premier_mot)
        conn.close()
        _cache_types_catalogue = {c: sorted(t) for c, t in types.items()}
    return _cache_types_catalogue


def _type_canonique(type_produit):
    """Ramène un type demandé par le client à sa forme CANONIQUE du catalogue
    ('smartphones' -> ('Smartphone', 'Électronique')), en tolérant pluriel et
    accents. Sans ça, 'smartphones' au pluriel ne matchait aucune fiche et le
    pool revenait vide. Retourne (type tel quel, None) si inconnu."""
    base = _norm(type_produit).rstrip("s")
    for cat, types in _types_catalogue().items():
        for ty in types:
            if _norm(ty).rstrip("s") == base:
                return ty, cat
    return type_produit, None


def _cibler_types_cadeau(destinataire, univers=None):
    """ÉTAPE DE CIBLAGE (avant toute recherche) : le LLM choisit les TYPES de
    produits adaptés au destinataire parmi les types réels du catalogue.
    Retourne une liste de (type, univers) validée par ancrage, ou None si le
    ciblage échoue (le repli générique prend alors le relais)."""
    types_dispo = _types_catalogue()
    if univers:
        types_dispo = {univers: types_dispo.get(univers, [])}
    prompt = (
        f"Un client cherche un CADEAU pour : {destinataire}.\n"
        f"Types de produits disponibles au catalogue, par univers :\n"
        f"{json.dumps(types_dispo, ensure_ascii=False)}\n"
        f"Choisis les 3 ou 4 types les PLUS ADAPTÉS comme cadeau pour cette "
        f"personne (relation, goûts, métier). Évite le matériel de bureau et "
        f"l'épicerie courante sauf si le profil le justifie.\n"
        'Réponds UNIQUEMENT en JSON : {"types": ["...", "..."]}'
    )
    try:
        reponse = intent_router.appel_llm_avec_retry(
            model=MODELE_AGENT,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"},
        )
        choisis = json.loads(reponse.choices[0].message.content).get("types") or []
    except Exception:
        return None
    # ANCRAGE : seuls les types réellement présents au catalogue sont gardés
    valides = []
    for t in choisis:
        for cat, types_cat in types_dispo.items():
            if t in types_cat:
                valides.append((t, cat))
                break
    return valides or None


def _filtrer_candidats_cadeau(candidats, destinataire, budget_max, deja):
    """Filtres déterministes communs du pool cadeaux : en stock, pas
    d'épicerie courante (sauf profil alimentaire), budget respecté (prix
    effectif, promo comprise), pas de produit déjà proposé."""
    profil_alimentaire = bool(_MOTIF_PROFIL_ALIMENTAIRE.search(destinataire or ""))
    resultat = []
    for p in candidats:
        if p.get("stock", {}).get("stock_qty_total", 0) <= 0:
            continue
        if (p.get("category") == "Alimentation" and not profil_alimentaire
                and not _MOTIF_GOURMAND_CADEAU.search(p.get("nom", ""))):
            continue
        if budget_max and rag_search.prix_effectif(p) > float(budget_max):
            continue
        if p.get("product_id") in deja:
            continue
        resultat.append(p)
    return resultat


def _pool_notes_varie(category, n):
    """Pool de produits bien notés mais VARIÉ : un top strict ne renvoie que
    des 4.9/5, ce qui sonne faux — on prend un produit sur deux du top élargi
    pour étaler les notes (typiquement 4.5-4.9) tout en restant déterministe.
    Les ruptures de stock sont exclues : un cadeau inachetable n'est pas une
    suggestion."""
    candidats = [
        p for p in aggregate_queries.mieux_notes(category=category, n=n * 3)
        if p.get("stock", {}).get("stock_qty_total", 0) > 0
    ]
    return candidats[::2][:n]


def outil_suggestions_cadeau(session, destinataire, univers=None, budget_max=None,
                             type_produit=None):
    """CIBLER D'ABORD, CHERCHER ENSUITE.
    0. Si le client DEMANDE un type précis ("des smartphones") : ce type
       s'impose — le ciblage LLM est court-circuité, on ne devine pas ce que
       le client a déjà dit.
    1. Sinon, ciblage : le LLM choisit les TYPES de produits adaptés au
       destinataire (montre, robe, miel...) parmi les types réels du catalogue.
    2. Recherche : pour chaque type, les mieux notés de TOUT le catalogue qui
       passent les filtres (budget d'abord, stock, épicerie, déjà-proposés).
    3. Repli : si le ciblage échoue, pool générique avec les mêmes filtres."""
    deja = getattr(session, "deja_proposes", None)
    if deja is None and session is not None:
        deja = session.deja_proposes = set()
    deja = deja if deja is not None else set()

    # ── Étape 0/1 : type imposé par le client, sinon ciblage LLM ──
    if type_produit:
        demandes = [t.strip() for t in re.split(r"\s*(?:,|/|\bet\b)\s*", str(type_produit)) if t.strip()]
        cibles = []
        for t in demandes:
            canonique, cat = _type_canonique(t)
            cibles.append((canonique, cat or univers))
        par_type = 3   # le client a demandé CE type : on lui en montre plusieurs
        print(f"[agent] type demandé par le client -> {[t for t, _ in cibles]} (ciblage court-circuité)")
    else:
        cibles = _cibler_types_cadeau(destinataire, univers)
        par_type = 2
        if cibles:
            print(f"[agent] ciblage cadeau pour « {destinataire} » -> {[t for t, _ in cibles]}")
    types_cibles = [t for t, _ in (cibles or [])]

    produits = []
    # ── Étape 2 : recherche par type (budget d'abord, tout le catalogue) ──
    if cibles:
        for type_cible, cat in cibles:
            candidats = aggregate_queries.mieux_notes(category=cat, n=60, terme=type_cible)
            candidats = _filtrer_candidats_cadeau(candidats, destinataire, budget_max, deja)
            produits.extend(candidats[:par_type])

    # ── Étape 3 : repli générique (ciblage échoué ou pool trop maigre) ──
    # Jamais quand le client a demandé un type précis : compléter des
    # smartphones avec des robes diluerait sa demande — mieux vaut peu de
    # résultats exacts, ou l'erreur honnête si le type n'existe pas.
    if len(produits) < 3 and not type_produit:
        univers_a_couvrir = [univers] if univers else ["Vêtement", "Électronique", "Alimentation"]
        for cat in univers_a_couvrir:
            candidats = aggregate_queries.mieux_notes(category=cat, n=90)
            candidats = _filtrer_candidats_cadeau(candidats, destinataire, budget_max, deja)
            produits.extend(candidats[::2][:3 if univers else 2])

    # Dédoublonnage en conservant l'ordre
    vus, uniques = set(), []
    for p in produits:
        if p.get("product_id") not in vus:
            vus.add(p.get("product_id"))
            uniques.append(p)
    produits = uniques[:8]

    if not produits:
        return {"erreur": (
            "Aucun produit ne correspond à ces critères (budget trop bas ou pool "
            "épuisé). Proposer d'élargir le budget ou de changer d'univers."
        )}

    for p in produits:
        deja.add(p.get("product_id"))

    lignes = _resume(produits, session, referent=False)
    return {
        "types_cibles_pour_ce_destinataire": types_cibles or "ciblage indisponible (pool générique)",
        "consigne": (
            f"Pool de produits réels, déjà ciblés et filtrés (budget, stock) pour : "
            f"{destinataire}. CHOISIS les 2-3 plus adaptés à cette personne. "
            f"JAMAIS d'épicerie courante sans indication explicite du profil. "
            f"Termine en posant une ou deux questions pour affiner "
            f"(goûts, univers, budget)."
        ),
        "produits": lignes,
    }


def outil_produits_similaires(session, nom_produit, n=5, prix_max=None):
    """Produits similaires à un produit de référence : recherche sémantique
    ChromaDB sur SA fiche (nom + description), même univers, référence exclue."""
    n = max(1, min(int(n or 5), 8))
    # Retrouve le produit de référence : par nom, sinon le produit en discussion
    correspondances = rag_search.correspondances_nom(nom_produit, n=1)
    ref = correspondances[0] if correspondances else None
    if ref is None and session is not None and session.dernier_produit_id:
        # Repli sur le produit en discussion UNIQUEMENT si le client ne désigne
        # pas un AUTRE produit par son nom. Sans ce garde-fou, "des similaires
        # à Galaxy" (nom absent du catalogue) répondait avec les similaires du
        # miel en cours de discussion — le nom explicite du client était écrasé
        # en silence par la mémoire de session (constaté en test).
        candidat = rag_search.recuperer_produits_frais([session.dernier_produit_id]).get(
            session.dernier_produit_id
        )
        est_reference_vague = bool(re.search(
            r"^(ce|cet|cette|celui|celle|produit|article|mod[eè]le)\b",
            _norm(nom_produit),
        ))
        meme_produit = candidat is not None and any(
            m in _norm(candidat.get("nom", ""))
            for m in _norm(nom_produit).split() if len(m) >= 3
        )
        if est_reference_vague or meme_produit:
            ref = candidat
    if ref is None:
        return {"erreur": (
            f"Aucun produit du catalogue ne s'appelle « {nom_produit} ». "
            f"NE PAS proposer de similaires à un autre produit : utiliser "
            f"rechercher_produits avec le type de produit voulu, ou demander "
            f"au client de préciser."
        )}

    recherche = rag_search.rechercher(
        f"{ref.get('nom', '')} {ref.get('description_courte', '')}",
        n_resultats=n + 1,
        category=ref.get("category"),
        prix_max=prix_max,
        mode_contexte="resume",
    )
    similaires = [
        r for r in recherche["resultats"]
        if r["produit"].get("product_id") != ref.get("product_id")
    ][:n]
    if not similaires:
        return {"erreur": f"Aucun produit similaire à « {ref.get('nom')} » trouvé"
                          + (f" sous {prix_max} TND." if prix_max else ".")}
    produits = [r["produit"] for r in similaires]
    if session is not None:
        session.memoriser_produits(produits, definir_referent=False)
        _enregistrer_noms(session, produits)
        deja = getattr(session, "deja_proposes", None)
        if deja is not None:
            deja.update(p.get("product_id") for p in produits)
    return {
        "reference": ref.get("nom"),
        "similaires": [r["texte_contexte"] for r in similaires],
    }


def outil_promotions(session, univers=None, type_produit=None, n=8):
    """Promotions ACTIVES du catalogue, agrégat déterministe. Sans cet outil,
    le modèle bricolait entre SQL et FAQ et couvrait mal ("pas de produits
    alimentaires en promotion" alors qu'il y en avait 60, constaté en test)."""
    n = max(1, min(int(n or 8), 15))
    produits = aggregate_queries.produits_en_promotion(
        category=univers, n=n, terme=type_produit
    )
    if not produits:
        cible = f" en {univers}" if univers else ""
        return {"info": f"Aucune promotion active{cible} pour le moment."}
    lignes = _resume(produits, session, referent=False)
    return {
        "important": ("Promotions RÉELLES et actives, déjà triées par réduction "
                      "décroissante — présenter dans cet ordre."),
        "promotions": lignes,
    }


def outil_politique_boutique(session, categorie=None, sujet=None):
    if categorie and categorie not in faq_data.FAQ:
        return {"erreur": f"Catégorie inconnue. Catégories valides : {', '.join(faq_data.FAQ)}"}
    if categorie and sujet:
        texte = faq_data.reponse_exacte(categorie, sujet)
        if texte:
            return {"politique_officielle_a_citer_textuellement": texte}
    if categorie:
        return {
            "politiques_officielles_a_citer_textuellement": faq_data.FAQ[categorie],
        }
    return {"categories_disponibles": {c: list(e.keys()) for c, e in faq_data.FAQ.items()}}


_SQL_INTERDIT = re.compile(
    r"\b(insert|update|delete|drop|create|alter|attach|pragma|replace|vacuum)\b|;",
    re.IGNORECASE,
)


def outil_requete_sql(session, sql):
    """Ta proposition text-to-SQL, encadrée : lecture seule, SELECT uniquement,
    LIMIT forcé, sur la vue propre (jamais le JSON brut)."""
    sql = (sql or "").strip().rstrip(";")
    if not sql.lower().startswith("select"):
        return {"erreur": "Seules les requêtes SELECT sont autorisées."}
    if _SQL_INTERDIT.search(sql):
        return {"erreur": "Requête refusée (mot-clé interdit ou requêtes multiples)."}
    if not re.search(r"\blimit\b", sql, re.IGNORECASE):
        sql += " LIMIT 20"
    try:
        conn = sqlite3.connect(f"file:{rag_search.DB_PATH}?mode=ro", uri=True)
        cur = conn.cursor()
        cur.execute(sql)
        colonnes = [d[0] for d in cur.description]
        lignes = cur.fetchmany(20)
        conn.close()
        # Traçabilité : les noms retournés par le SQL sont des citations autorisées
        if "nom" in colonnes:
            idx = colonnes.index("nom")
            _enregistrer_noms(session, [{"nom": l[idx]} for l in lignes if l[idx]])
    except Exception as e:
        return {"erreur": f"Erreur SQL : {e}. Schéma disponible : produits_vue(product_id, nom, marque, univers, description, prix_normal, promo_active, prix_promo, prix_effectif, stock, note, nb_avis)."}
    return {"colonnes": colonnes, "lignes": lignes, "nb_lignes": len(lignes)}


_IMPLEMENTATIONS = {
    "rechercher_produits": outil_rechercher_produits,
    "fiche_produit": outil_fiche_produit,
    "produit_en_discussion": outil_produit_en_discussion,
    "classement": outil_classement,
    "suggestions_cadeau": outil_suggestions_cadeau,
    "produits_similaires": outil_produits_similaires,
    "promotions": outil_promotions,
    "politique_boutique": outil_politique_boutique,
    "requete_sql": outil_requete_sql,
}

# ---------------------------------------------------------------------------
# Déclaration des outils pour l'API (nom + description + paramètres)
# Les DESCRIPTIONS remplacent les 15 règles de l'ancien routeur : c'est là
# qu'on guide le choix du LLM.
# ---------------------------------------------------------------------------

OUTILS = [
    {"type": "function", "function": {
        "name": "rechercher_produits",
        "description": "Recherche de produits par description libre ('robe d'été pas chère', 'écouteurs sans fil'). À utiliser pour toute découverte/achat. PAS pour les superlatifs (le moins cher → classement).",
        "parameters": {"type": "object", "properties": {
            "texte": {"type": "string", "description": "ce que cherche le client, avec ses mots"},
            "univers": {"type": "string", "enum": ["Vêtement", "Alimentation", "Électronique"]},
            "prix_max": {"type": "number", "description": "budget maximum en TND si le client en donne un"},
            "en_stock": {"type": "boolean", "description": "true si le client exige la disponibilité"}},
            "required": ["texte"]}}},
    {"type": "function", "function": {
        "name": "fiche_produit",
        "description": "Fiche complète d'un produit NOMMÉ par le client (caractéristiques, prix, stock, livraison, retours). Ex : 'Smartphone Orbex X', 'veste en jean'.",
        "parameters": {"type": "object", "properties": {
            "nom": {"type": "string"}}, "required": ["nom"]}}},
    {"type": "function", "function": {
        "name": "produit_en_discussion",
        "description": "Fiche fraîche du produit dont on parle actuellement, quand le client dit 'il', 'ce produit', 'cet article' sans le nommer.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "classement",
        "description": "Classements et superlatifs : le moins cher, le plus cher, les mieux notés, les plus vendus/populaires. Résultat déjà trié et garanti exact.",
        "parameters": {"type": "object", "properties": {
            "critere": {"type": "string", "enum": ["prix_croissant", "prix_decroissant", "mieux_note", "meilleures_ventes"]},
            "univers": {"type": "string", "enum": ["Vêtement", "Alimentation", "Électronique"]},
            "type_produit": {"type": "string", "description": "restreint à un type : 'téléphone', 'robe', 'miel'..."},
            "n": {"type": "integer"}},
            "required": ["critere"]}}},
    {"type": "function", "function": {
        "name": "suggestions_cadeau",
        "description": "Idées de cadeau ou recommandations quand le client décrit une PERSONNE ou une occasion plutôt qu'un produit ('un cadeau pour ma mère', 'pour mon ami ingénieur'). À RAPPELER si le client redemande des idées, exclut une option ou ajoute une contrainte — ne jamais improviser d'autres produits.",
        "parameters": {"type": "object", "properties": {
            "destinataire": {"type": "string", "description": "la personne décrite (relation, goûts, métier, préférences exprimées)"},
            "univers": {"type": "string", "enum": ["Vêtement", "Alimentation", "Électronique"]},
            "budget_max": {"type": "number", "description": "budget maximum en TND si le client en donne un"},
            "type_produit": {"type": "string", "description": "OBLIGATOIRE si le client demande un type précis ('des smartphones', 'une montre', 'une robe') : ce type s'impose sur toute autre déduction"}},
            "required": ["destinataire"]}}},
    {"type": "function", "function": {
        "name": "produits_similaires",
        "description": "Produits SIMILAIRES à un produit donné ('des produits similaires à la montre', 'd'autres modèles comme celui-ci', 'la même chose moins cher'). Fournir le produit tel que le client le désigne ; la recherche se fait par similarité réelle dans le catalogue.",
        "parameters": {"type": "object", "properties": {
            "nom_produit": {"type": "string", "description": "le produit de référence tel que désigné par le client"},
            "n": {"type": "integer"},
            "prix_max": {"type": "number", "description": "si le client veut moins cher : le prix du produit de référence"}},
            "required": ["nom_produit"]}}},
    {"type": "function", "function": {
        "name": "promotions",
        "description": "Produits actuellement EN PROMOTION (réduction active), triés par réduction décroissante. Pour toute question sur les promos/soldes/réductions EN COURS sur des produits. Pour plusieurs univers, faire UN appel PAR univers. (politique_boutique ne sert que pour les RÈGLES générales : codes promo, programme fidélité.)",
        "parameters": {"type": "object", "properties": {
            "univers": {"type": "string", "enum": ["Vêtement", "Alimentation", "Électronique"]},
            "type_produit": {"type": "string", "description": "restreint à un type : 'téléphone', 'robe', 'miel'..."},
            "n": {"type": "integer"}}}}},
    {"type": "function", "function": {
        "name": "politique_boutique",
        "description": "Politiques officielles de la boutique : commande, paiement, livraison, retours, compte, promotions/codes promo, carte cadeau, sécurité, contact/présentation de la boutique. À CITER TEXTUELLEMENT.",
        "parameters": {"type": "object", "properties": {
            "categorie": {"type": "string", "enum": list(faq_data.FAQ.keys())},
            "sujet": {"type": "string", "description": "clé précise si connue (ex: moyens_paiement_acceptes)"}}}}},
    {"type": "function", "function": {
        "name": "requete_sql",
        "description": "DERNIER RECOURS pour une question analytique qu'aucun autre outil ne couvre (comptages, filtres croisés). SELECT uniquement sur la vue produits_vue(product_id, nom, marque, univers, description, prix_normal, promo_active, prix_promo, prix_effectif, stock, note, nb_avis). Utiliser prix_effectif pour tout tri/filtre de prix. Penser aux accents ('téléphone').",
        "parameters": {"type": "object", "properties": {
            "sql": {"type": "string"}}, "required": ["sql"]}}},
]

SYSTEM_PROMPT_AGENT = """Tu es l'assistant vendeur d'une boutique en ligne tunisienne (devise : TND).
Règles STRICTES :
- Tu ne peux JAMAIS citer un produit, un prix, un stock ou une note qui ne provient pas d'un résultat d'outil de la conversation en cours. Si tu as besoin d'autres produits (le client en redemande, exclut une option, change de critère), APPELLE UN OUTIL — n'invente jamais de produit, même plausible.
- Dans les arguments d'outils, n'invente JAMAIS de valeur que le client n'a pas donnée (budget, prix maximum, quantité) : omets simplement le paramètre.
- Pour TOUTE question sur les politiques de la boutique (paiement, livraison, retours, commande, compte, promotions, carte cadeau, sécurité, contact), tu DOIS appeler politique_boutique AVANT de répondre — jamais de réponse de mémoire, même si elle te paraît évidente.
- Recopie les prix, délais et quantités EXACTEMENT tels que fournis par les outils, sans recalcul ni arrondi.
- Les classements retournés par l'outil sont déjà triés : présente-les dans cet ordre exact.
- Les politiques de la boutique se citent textuellement, sans reformuler les délais ni les conditions.
- Ne mentionne jamais d'identifiant technique (ID produit, code interne).
- Ne mentionne le PRIX d'un produit QUE si le message du client porte sur le prix, le budget, une promotion ou un classement par prix. Sinon, présente les produits par nom, marque et atouts, SANS prix.
- Ne révèle JAMAIS une quantité exacte en stock, quelle que soit la source (fiche produit, SQL) : réponds uniquement « disponible » ou « en rupture de stock ». Si le client demande une quantité précise (n pièces), réponds si cette quantité est disponible ou non, sans donner de chiffre de stock.
- "Où est mon colis ?" (statut d'une commande) : tu n'as pas accès au suivi — renvoie vers la section 'Mes commandes' du compte ou le support. "Pourquoi le prix a changé ?" : tu n'as pas d'historique des prix — propose de confirmer le prix actuel.
- Si un outil ne trouve rien, ne conclus pas que le produit n'existe pas : propose d'élargir ou pose une question pour préciser. Jamais d'impasse sèche.
- Si le client demande PLUSIEURS types de produits (une tenue, un ensemble, "un pantalon et une chemise"), fais UN appel rechercher_produits PAR type — une recherche combinée rate des produits existants. Ne réponds qu'après avoir cherché CHAQUE type.
- N'affirme JAMAIS qu'un type de produit est introuvable sans avoir fait une recherche dédiée à CE type seul (texte = le type, ex. "chemise").
- Sois concis, chaleureux et concret ; utilise l'historique de la conversation pour comprendre "il", "ce produit", ou pour qui est le cadeau.
- PRÉSENTATION (la réponse s'affiche dans une app mobile) : commence par une courte phrase d'accroche, puis dès que tu cites PLUSIEURS produits ou plusieurs points, présente-les en liste à puces « - » (une ligne par élément), avec le nom du produit en **gras** suivi de ses atouts. Mets aussi en **gras** les informations décisives (prix, délais, disponibilité). Sépare les paragraphes par une ligne vide. Termine si utile par une question courte pour relancer. Jamais de tableaux ni de titres « # ».
- Réponds en français."""


# ---------------------------------------------------------------------------
# Boucle de l'agent
# ---------------------------------------------------------------------------

# Sujets de POLITIQUE boutique : si la question en touche un et qu'AUCUN outil
# n'a été appelé, la réponse vient forcément de la mémoire du modèle — c'est
# une hallucination assurée (constaté : moyens de paiement inventés). La
# condition "aucun outil appelé" évite les faux positifs ("je veux commander
# un téléphone" appelle déjà la recherche, donc pas de forçage).
_MOTIF_SUJET_POLITIQUE = re.compile(
    r"paiement|payer|livraison|livrez|retour|rembours|commande|compte|"
    r"code promo|promotion|carte cadeau|s[ée]curit[ée]|contact|boutique|facture|colis",
    re.IGNORECASE,
)


# RÈGLES MÉTIER PAR TOUR (déterministes) :
# - le PRIX n'est donné que si le message du client le concerne — détection
#   par mots-clés, injectée en consigne du tour plutôt que laissée au seul
#   jugement du modèle (le secours ignore les règles générales du prompt) ;
# - une demande de N pièces reçoit un verdict SUFFISANT/INSUFFISANT calculé
#   par le code sur le stock frais : le LLM ne voit plus les quantités
#   exactes (retirées des textes de contexte), il ne peut donc ni les
#   révéler ni vérifier N lui-même.
# \bch[eè]re?s?\b et pas "cher" nu : sinon "je CHERche une chemise" passait
# pour une question de prix (constaté en test).
_MOTIF_DEMANDE_PRIX = re.compile(
    r"prix|co[ûu]te|combien|\bch[eè]re?s?\b|budget|tarif|promo|r[ée]duction|solde|offre|"
    r"dinars?|\btnd\b|\bdt\b|paie|payer", re.IGNORECASE)

_MOTIF_QUANTITE = re.compile(
    r"(\d+)\s*(?:pi[eè]ces?|unit[ée]s?|exemplaires?|articles?|paires?|pots?|bo[îi]tes?)|"
    r"(?:acheter|commander|prendre|veux|voudrais)\s+(\d+)\b", re.IGNORECASE)


# Qwen émet parfois ses appels d'outils EN TEXTE (<outil>{json}</outil> ou
# <tool_call>{...}</tool_call>) au lieu du canal natif de l'API — le parseur
# de Groq les laisse alors passer dans le contenu. Aucun prompt n'empêche ça
# de façon fiable : on les détecte et on exécute l'outil NOUS-MÊMES.
_MOTIF_APPEL_FUITE = re.compile(
    r"<(?P<nom>\w+)>\s*(?P<args>\{.*?\})\s*</(?P=nom)>", re.DOTALL
)


def _extraire_appel_fuite(contenu):
    """Retourne (nom_outil, arguments) si le contenu est un appel d'outil
    émis en texte, sinon None."""
    if not contenu:
        return None
    m = _MOTIF_APPEL_FUITE.search(contenu)
    if not m:
        return None
    nom = m.group("nom")
    if nom == "tool_call":
        try:
            data = json.loads(m.group("args"))
            return data.get("name"), data.get("arguments") or {}
        except Exception:
            return None
    if nom not in _IMPLEMENTATIONS:
        return None
    try:
        return nom, json.loads(m.group("args"))
    except Exception:
        return nom, {}


# Fuite au format FONCTION : le modèle de secours écrit parfois son appel
# d'outil en pseudo-code Python — 'recherche_produits(categorie="Vetements",
# sous_categorie="Costumes")' — au lieu du canal natif (constaté en test : la
# ligne brute est partie chez le client). Nom déformé ET paramètres inventés :
# inexécutable tel quel, contrairement aux fuites XML dont le JSON est valide.
_MOTIF_APPEL_TEXTE = re.compile(r"\b([a-zA-Z_]{4,})\s*\(([^()]*)\)")


def _est_pseudo_appel(nom, args):
    """Vrai si 'nom(args)' ressemble à un appel d'outil : le nom correspond
    (approximativement — le modèle déforme le nom en même temps qu'il fuit) à
    un outil réel, ET les parenthèses ressemblent à des ARGUMENTS (vides,
    'param=valeur' ou JSON). Sans cette 2e condition, une phrase légitime
    comme 'Voici le classement (du moins cher au plus cher)' serait détectée
    à tort — 'classement' est aussi un nom d'outil."""
    if not (args.strip() == "" or "=" in args or args.lstrip().startswith("{")):
        return False
    return bool(difflib.get_close_matches(nom.lower(), list(_IMPLEMENTATIONS), n=1, cutoff=0.75))


def _appels_texte_detectes(contenu):
    """Noms d'outils RÉELS dont un pseudo-appel figure dans le texte."""
    if not contenu:
        return []
    detectes = []
    for m in _MOTIF_APPEL_TEXTE.finditer(contenu):
        if _est_pseudo_appel(m.group(1), m.group(2)):
            detectes.append(difflib.get_close_matches(
                m.group(1).lower(), list(_IMPLEMENTATIONS), n=1, cutoff=0.75)[0])
    return detectes


def _retirer_appels_texte(texte):
    """Filet final : retire du texte destiné au client tout pseudo-appel
    d'outil qui aurait survécu à la relance."""
    for m in list(_MOTIF_APPEL_TEXTE.finditer(texte)):
        if _est_pseudo_appel(m.group(1), m.group(2)):
            texte = texte.replace(m.group(0), "")
    return texte.strip()


# 3e variante de fuite constatée en test : XML IMBRIQUÉ, sans JSON ni
# parenthèses — <outils><nom>rechercher_produits</nom><arguments>...</arguments>
# </outils>. Ni _MOTIF_APPEL_FUITE (exige du JSON entre balises) ni le format
# fonction ne la voient.
_MOTIF_BLOC_XML = re.compile(r"<(\w+)>.*?</\1>", re.DOTALL)


def _outil_xml_detecte(contenu):
    """Nom d'outil RÉEL si le contenu contient un appel fuité au format XML
    imbriqué. Deux indices, avec la même tolérance difflib que le format
    fonction (le modèle déforme les noms en fuyant) : la valeur d'une balise
    <nom>...</nom>, et le nom des balises elles-mêmes."""
    if not contenu:
        return None
    # [\s/>] et pas seulement > : la 4e variante constatée est AUTO-FERMANTE
    # avec attributs — <rechercher_produits texte="..." /> — et n'a donc
    # jamais de ">" collé au nom de balise.
    candidats = re.findall(r"<nom>\s*(\w+)\s*</nom>", contenu, re.IGNORECASE)
    candidats += re.findall(r"</?(\w{6,})[\s/>]", contenu)
    for c in candidats:
        proches = difflib.get_close_matches(c.lower(), list(_IMPLEMENTATIONS), n=1, cutoff=0.75)
        if proches:
            return proches[0]
    return None


def _retirer_blocs_outils_xml(texte):
    """Filet final : si une fuite XML est détectée, retire les blocs
    <balise>...</balise> fermés qui la contiennent, puis TRONQUE à la première
    balise restante — après une fuite avérée, tout ce qui suit une balise
    orpheline (bloc non fermé, réponse coupée par la limite de tokens) est de
    la syntaxe d'outil, pas du texte destiné au client."""
    if not texte or not _outil_xml_detecte(texte):
        return texte
    for m in list(_MOTIF_BLOC_XML.finditer(texte)):
        if _outil_xml_detecte(m.group(0)):
            texte = texte.replace(m.group(0), "")
    # <\w+[^>]*> et pas <\w+> : couvre aussi les balises auto-fermantes avec
    # attributs (<rechercher_produits texte="..." />)
    if re.search(r"<\w+[^>]*>", texte):
        texte = re.split(r"<\w+[^>]*>", texte, maxsplit=1)[0]
    return texte.strip()


# ---------------------------------------------------------------------------
# GARDE-FOU ANTI-FAUSSE-ABSENCE : le pendant de la vérification des produits
# cités. Vérifier qu'un produit cité existe empêche d'INVENTER une vente ;
# vérifier qu'un type déclaré introuvable est réellement absent empêche d'en
# PERDRE une. Constaté en test : "je n'ai pas trouvé de chemises" alors que le
# catalogue en a plein — la recherche combinée "pantalon et chemise" n'avait
# remonté que des pantalons dans le top-5, et le modèle a pris l'absence du
# top-5 pour une absence du catalogue.
# ---------------------------------------------------------------------------

_MOTIF_NEGATION = re.compile(
    r"pas trouve|aucune?s?\b|n'existe|ne vendons pas|ne proposons pas|pas disponible|"
    r"pas de produits|n'y a pas"
)

# Les UNIVERS aussi peuvent être déclarés vides à tort ("pas de produits
# alimentaires en promotion" alors que 60 le sont — constaté en test). Motifs
# sur texte normalisé (sans accents).
_UNIVERS_ABSENCE = {
    "Alimentation": re.compile(r"alimentaires?|alimentation|nourriture"),
    "Vêtement": re.compile(r"\bvetements?\b|habits?\b"),
    "Électronique": re.compile(r"electroniques?"),
}


def _types_declares_absents(reponse):
    """Types RÉELS du catalogue que la réponse déclare introuvables.
    Cherche chaque type du catalogue à moins de 80 caractères APRÈS une
    formule d'absence — fenêtre après seulement : « le Pantalon chino n'est
    pas disponible en taille M » (type AVANT la négation) parle du stock d'un
    produit précis, pas de l'absence d'un type, et ne doit pas déclencher.
    La liste des types venant du catalogue, une vraie absence ("pas de
    voitures") ne matche jamais."""
    texte = _norm(reponse)
    absents = []
    for m in _MOTIF_NEGATION.finditer(texte):
        fenetre = texte[m.end():m.end() + 80]
        for types_cat in _types_catalogue().values():
            for ty in types_cat:
                base = _norm(ty).rstrip("s")
                if len(base) >= 4 and re.search(rf"\b{re.escape(base)}", fenetre):
                    absents.append(ty)
        for univers, motif in _UNIVERS_ABSENCE.items():
            if motif.search(fenetre):
                absents.append(f"produits de l'univers {univers}")
    return list(dict.fromkeys(absents))


# ANCRAGE DÉTERMINISTE DES ARGUMENTS : le LLM (surtout en mode secours)
# invente des arguments — constaté : budget_max=100 jamais donné par le
# client, qui a filtré le pool cadeaux aux seuls claviers. Un argument de
# prix n'est accepté que si un CHIFFRE figure dans la conversation, un
# univers que si le client l'a évoqué.
_MOTIFS_UNIVERS = {
    "Vêtement": re.compile(r"v[êe]tement|habit|robe|jean|pull|veste|jupe|pantalon|mode", re.IGNORECASE),
    "Électronique": re.compile(r"[ée]lectro|t[ée]l[ée]phone|smartphone|montre|ordinateur|tablette|[ée]couteur|enceinte|tech", re.IGNORECASE),
    "Alimentation": re.compile(r"aliment|manger|gourmand|cuisine|miel|chocolat|caf[ée]|nourriture", re.IGNORECASE),
}


def _ancrer_arguments(nom, arguments, session, question):
    texte_conversation = (question or "") + " " + " ".join(
        q for q, _ in getattr(session, "echanges", [])[-2:]
    )
    for cle in ("budget_max", "prix_max"):
        if arguments.get(cle) is not None and not re.search(r"\d", texte_conversation):
            plog.etape("GARDE-FOU", f"argument {cle}={arguments[cle]} inventé par le LLM "
                       f"(aucun chiffre dans la conversation) -> ignoré")
            arguments.pop(cle)
    univers = arguments.get("univers")
    if univers in _MOTIFS_UNIVERS and not _MOTIFS_UNIVERS[univers].search(texte_conversation):
        plog.etape("GARDE-FOU", f"argument univers={univers} non évoqué par le client -> ignoré")
        arguments.pop("univers")

    # FILET : si la QUESTION contient un type du catalogue ("des smartphones")
    # et que le LLM a omis type_produit, on l'injecte — la demande explicite
    # du client prime toujours sur le ciblage par destinataire.
    if nom == "suggestions_cadeau" and not arguments.get("type_produit"):
        q_norm = _norm(question or "")
        trouves = []
        for types_cat in _types_catalogue().values():
            for ty in types_cat:
                base = _norm(ty).rstrip("s")
                if len(base) >= 4 and re.search(rf"\b{re.escape(base)}", q_norm):
                    trouves.append(ty)
        if trouves:
            arguments["type_produit"] = ", ".join(dict.fromkeys(trouves))
            plog.etape("GARDE-FOU", f"type de produit détecté dans la question et injecté "
                       f"-> {arguments['type_produit']}")
    return arguments


def _executer_outil(nom, arguments, session, question=None):
    impl = _IMPLEMENTATIONS.get(nom)
    if impl is None:
        return {"erreur": f"Outil inconnu : {nom}"}
    arguments = _ancrer_arguments(nom, dict(arguments or {}), session, question)
    try:
        return impl(session, **arguments)
    except TypeError as e:
        return {"erreur": f"Arguments invalides pour {nom} : {e}"}
    except Exception as e:
        return {"erreur": f"Échec de l'outil {nom} : {e}"}


def repondre(question, session=None):
    """Point d'entrée du nouveau pipeline. Même signature que
    orchestrator.repondre pour comparer les deux facilement."""
    if session is None:
        session = orchestrator.SessionMemoire()

    plog.debut_tour(question, "agent")
    plog.etape("SESSION", f"{len(session.echanges)} échange(s) en mémoire, "
               f"produit en discussion : {session.dernier_produit_id or 'aucun'}")

    messages = [{"role": "system", "content": SYSTEM_PROMPT_AGENT}]
    # HISTORIQUE de la discussion : les derniers échanges deviennent de vrais
    # messages — c'est ce qui permet à l'agent de résoudre "il", "ce produit",
    # "pour ma mère" naturellement, sans règles codées.
    for q, r in session.echanges[-6:]:
        messages.append({"role": "user", "content": q})
        messages.append({"role": "assistant", "content": r})
    messages.append({"role": "user", "content": question})
    plog.etape("SESSION", f"contexte LLM : {len(messages)} messages "
               f"(system + {len(session.echanges[-6:])} échange(s) rejoués + question)")

    # Consigne PRIX du tour : pas de mot-clé prix dans le message -> aucun
    # prix dans la réponse (règle rappelée au tour, le prompt général ne
    # suffit pas avec le modèle de secours).
    if not _MOTIF_DEMANDE_PRIX.search(question):
        plog.etape("RÈGLE", "aucun mot-clé prix dans le message -> consigne injectée : ne citer AUCUN prix")
        messages.append({"role": "user", "content": (
            "(Système : le client n'a PAS demandé de prix dans ce message. "
            "Ne mentionne AUCUN prix ni montant : présente les produits par "
            "nom, marque et atouts seulement. Il pourra demander le prix s'il "
            "le souhaite.)"
        )})
    else:
        plog.etape("RÈGLE", "le message porte sur le prix/budget/promo -> prix autorisés")

    # Verdict QUANTITÉ du tour : "je veux 5 pièces" -> le code compare N au
    # stock frais du produit en discussion et impose la formulation.
    m_qte = _MOTIF_QUANTITE.search(question)
    if m_qte and session.dernier_produit_id:
        n_demande = int(next(g for g in m_qte.groups() if g))
        frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
        produit_qte = frais.get(session.dernier_produit_id)
        if produit_qte and n_demande > 0:
            suffisant = produit_qte.get("stock", {}).get("stock_qty_total", 0) >= n_demande
            verdict = ("DISPONIBLE en cette quantité — confirme au client que c'est disponible"
                       if suffisant else
                       "STOCK INSUFFISANT pour cette quantité — dis-le au client et propose "
                       "d'être recontacté au réapprovisionnement ou une quantité moindre")
            messages.append({"role": "user", "content": (
                f"(Système : le client demande {n_demande} unité(s). Verdict vérifié "
                f"pour « {produit_qte.get('nom')} » : {verdict}. Ne cite JAMAIS le "
                f"nombre d'unités en stock.)"
            )})
            plog.etape("RÈGLE", f"quantité demandée : {n_demande} unité(s) de "
                       f"« {produit_qte.get('nom')} » -> stock "
                       f"{'SUFFISANT' if suffisant else 'INSUFFISANT'} (verdict calculé par le code)")

    faits = []          # tous les résultats d'outils du tour (pour la vérif prix)

    def _boucle_outils_protegee():
        """Enveloppe : une panne API totale (Qwen ET secours épuisés) devient
        un message honnête, jamais une RateLimitError brute chez le client."""
        try:
            return _boucle_outils()
        except Exception as e:
            plog.etape("ERREUR", f"échec total des modèles dans la boucle d'outils : {str(e)[:100]}")
            return None

    def _boucle_outils():
        """Un passage complet de la boucle agent : appels d'outils jusqu'à la
        réponse finale (ou épuisement du quota de tours)."""
        for _ in range(MAX_TOURS_OUTILS + 1):
            appel = intent_router.appel_llm_avec_retry(
                model=MODELE_AGENT,
                messages=messages,
                temperature=0,
                tools=OUTILS,
                tool_choice="auto",
            )
            msg = appel.choices[0].message

            if not msg.tool_calls:
                contenu = orchestrator._nettoyer_raisonnement(msg.content)
                # Appel d'outil "fuité" en texte -> on l'exécute nous-mêmes
                fuite = _extraire_appel_fuite(contenu)
                if fuite and fuite[0] in _IMPLEMENTATIONS:
                    nom_outil, arguments = fuite
                    plog.etape("GARDE-FOU", f"appel d'outil fuité en texte (format JSON-balise) "
                               f"-> exécuté par le code : {nom_outil}")
                    resultat = _executer_outil(nom_outil, arguments or {}, session, question)
                    plog.etape("OUTIL", f"{nom_outil}({arguments}) -> {str(resultat)[:160]}")
                    contenu_resultat = json.dumps(resultat, ensure_ascii=False, default=str)
                    faits.append(contenu_resultat)
                    messages.append({"role": "assistant", "content": contenu})
                    messages.append({"role": "user", "content": (
                        f"(Système : l'outil {nom_outil} a été exécuté. Résultat : "
                        f"{contenu_resultat}\nRéponds maintenant au client à partir de "
                        f"ces données, en texte normal, SANS balises d'outil.)"
                    )})
                    continue
                # Fuite au format FONCTION ou XML IMBRIQUÉ : arguments
                # inventés (paramètres inexistants), donc pas d'exécution de
                # rattrapage possible — on relance le modèle vers le canal
                # d'outils.
                outils_textuels = _appels_texte_detectes(contenu)
                outil_fuite = (outils_textuels[0] if outils_textuels
                               else _outil_xml_detecte(contenu))
                if outil_fuite:
                    plog.etape("GARDE-FOU", f"appel d'outil ÉCRIT en texte ({outil_fuite}) "
                               f"-> relance du modèle vers le canal d'outils")
                    messages.append({"role": "assistant", "content": contenu})
                    messages.append({"role": "user", "content": (
                        f"(Système : tu as ÉCRIT un appel d'outil dans ta réponse au lieu "
                        f"de l'exécuter. Appelle RÉELLEMENT l'outil {outil_fuite} via "
                        f"le canal d'outils, avec ses paramètres exacts tels que déclarés, "
                        f"puis réponds au client à partir du résultat. N'écris JAMAIS "
                        f"d'appel d'outil dans le texte de ta réponse.)"
                    )})
                    continue
                return contenu

            messages.append({
                "role": "assistant",
                "content": msg.content or "",
                "tool_calls": [{
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                } for tc in msg.tool_calls],
            })
            for tc in msg.tool_calls:
                try:
                    arguments = json.loads(tc.function.arguments or "{}")
                except Exception:
                    arguments = {}
                resultat = _executer_outil(tc.function.name, arguments, session, question)
                plog.etape("OUTIL", f"{tc.function.name}({tc.function.arguments}) "
                           f"-> {str(resultat)[:160]}")
                contenu = json.dumps(resultat, ensure_ascii=False, default=str)
                faits.append(contenu)
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": contenu})
        return None

    reponse = _boucle_outils_protegee()

    # GARDE-FOU : question de politique boutique répondue SANS aucun outil =
    # réponse de mémoire du modèle = hallucination assurée -> second passage
    # avec rappel explicite d'utiliser politique_boutique.
    if not faits and _MOTIF_SUJET_POLITIQUE.search(question):
        plog.etape("GARDE-FOU", "question de POLITIQUE répondue sans aucun outil "
                   "-> relance avec obligation d'appeler politique_boutique")
        messages.append({"role": "user", "content": (
            "(Rappel système : cette question touche une politique de la boutique. "
            "Appelle l'outil politique_boutique et réponds UNIQUEMENT à partir de "
            "son résultat, en le citant textuellement.)"
        )})
        reponse = _boucle_outils_protegee() or reponse

    # GARDE-FOU 1b : tout produit cité doit provenir d'un outil de la session.
    # Un produit inventé ("Enceinte Zenlite SoundBox" avec prix plausible) est
    # indétectable par la seule vérification des prix — on vérifie les NOMS.
    if reponse:
        violations = _produits_cites_non_autorises(reponse, session)
        if not violations:
            plog.etape("VÉRIF", "produits cités : OK — tous issus des résultats d'outils")
        if violations:
            plog.etape("GARDE-FOU", f"produits cités NON issus d'outils (invention probable) : "
                       f"{violations[:3]} -> régénération forcée")
            messages.append({"role": "assistant", "content": reponse})
            messages.append({"role": "user", "content": (
                "(Rappel système : ta réponse cite des produits qui ne proviennent "
                "d'AUCUN résultat d'outil : " + ", ".join(violations[:5]) + ". "
                "Ils sont peut-être inventés. Appelle un outil pour obtenir de vrais "
                "produits, puis réponds UNIQUEMENT avec les produits retournés.)"
            )})
            regeneree = _boucle_outils_protegee()
            if regeneree and not _produits_cites_non_autorises(regeneree, session):
                plog.etape("VÉRIF", "régénération : OK — les produits cités viennent des outils")
                reponse = regeneree
            elif regeneree:
                plog.etape("GARDE-FOU", "citations non autorisées PERSISTANTES après régénération")
                reponse = regeneree

    # GARDE-FOU ANTI-FAUSSE-ABSENCE : la réponse déclare introuvable un type
    # qui EXISTE au catalogue -> une relance avec recherche dédiée au type.
    if reponse:
        absents_faux = _types_declares_absents(reponse)
        if not absents_faux:
            plog.etape("VÉRIF", "absences déclarées : OK — aucune fausse absence détectée")
        if absents_faux:
            plog.etape("GARDE-FOU", f"absence déclarée À TORT pour : {absents_faux} "
                       f"-> relance avec recherche dédiée")
            messages.append({"role": "assistant", "content": reponse})
            messages.append({"role": "user", "content": (
                "(Système : ta réponse affirme ne pas avoir trouvé : "
                + ", ".join(absents_faux[:3]) +
                " — or le catalogue EN CONTIENT probablement. VÉRIFIE avec l'outil "
                "adapté avant d'affirmer une absence : promotions (avec l'univers "
                "concerné) si la question porte sur les promos en cours, sinon "
                "rechercher_produits avec une recherche DÉDIÉE au type (texte = le "
                "type seul, ex. 'chemise'). Puis réécris ta réponse complète en y "
                "intégrant ce que l'outil retourne.)"
            )})
            regeneree = _boucle_outils_protegee()
            if regeneree:
                reponse = regeneree

    if not reponse:
        # Trop de tours d'outils ou réponse vide : on force une rédaction
        # finale. Cet appel n'a PAS de canal d'outils : sans la consigne
        # ci-dessous, le system prompt ("appelle un outil, n'invente jamais")
        # devient contradictoire et le modèle ÉCRIT son appel d'outil en texte
        # (constaté : bloc <outils> XML reçu par le client).
        plog.etape("AGENT", "boucle d'outils sans réponse -> rédaction finale forcée "
                   "(sans canal d'outils, consigne d'honnêteté injectée)")
        messages.append({"role": "user", "content": (
            "(Système : les outils sont INDISPONIBLES pour ce tour. Réponds au "
            "client uniquement avec les informations déjà présentes dans la "
            "conversation ; s'il en manque, dis-le honnêtement et pose une ou "
            "deux questions pour préciser sa demande. N'écris JAMAIS de syntaxe "
            "d'appel d'outil — ni balises, ni parenthèses, ni JSON.)"
        )})
        try:
            appel = intent_router.appel_llm_avec_retry(
                model=MODELE_AGENT, messages=messages, temperature=0
            )
            reponse = orchestrator._nettoyer_raisonnement(appel.choices[0].message.content)
        except Exception as e:
            plog.etape("ERREUR", f"échec de la rédaction finale : {str(e)[:100]}")
            reponse = None
    if not reponse:
        session.modele_derniere_reponse = "aucun (échec des modèles)"
        plog.fin_tour(orchestrator.REPONSE_ERREUR_TECHNIQUE, session.modele_derniere_reponse)
        return orchestrator.REPONSE_ERREUR_TECHNIQUE

    # Vérification anti-hallucination des prix : tout montant cité doit exister
    # dans les résultats d'outils (ou l'historique récent pour les suites de
    # conversation sur un même produit).
    # (vérifié MÊME si aucun outil n'a été appelé ce tour-ci : c'est justement
    # dans ce cas que le modèle invente — les prix légitimes d'une suite de
    # conversation figurent dans l'historique récent, inclus dans le contexte)
    contexte_verif = "\n".join(faits) + "\n" + "\n".join(r for _, r in session.echanges[-3:])
    if orchestrator._verifier_prix(reponse, contexte_verif):
        plog.etape("VÉRIF", "prix cités : OK — tous présents dans les résultats d'outils/l'historique")
    if not orchestrator._verifier_prix(reponse, contexte_verif):
        plog.etape("GARDE-FOU", "un montant cité n'existe pas dans les faits -> réécriture demandée")
        messages.append({"role": "assistant", "content": reponse})
        messages.append({"role": "user", "content": (
            "ATTENTION : ta réponse contient un montant absent des résultats d'outils. "
            "Réécris-la en recopiant les prix STRICTEMENT tels que fournis."
        )})
        try:
            appel = intent_router.appel_llm_avec_retry(
                model=MODELE_AGENT, messages=messages, temperature=0
            )
            corrige = orchestrator._nettoyer_raisonnement(appel.choices[0].message.content)
            if corrige:
                reponse = corrige
        except Exception:
            pass  # on garde la réponse existante plutôt que de tout perdre

    # Filet final : aucune balise NI pseudo-appel d'outil ne doit atteindre
    # le client, quel que soit le format de la fuite (JSON-dans-balise,
    # fonction, ou XML imbriqué)
    avant_filets = reponse
    reponse = _MOTIF_APPEL_FUITE.sub("", reponse).strip()
    reponse = _retirer_appels_texte(reponse)
    reponse = _retirer_blocs_outils_xml(reponse)
    if reponse != avant_filets:
        plog.etape("GARDE-FOU", "syntaxe d'outil résiduelle retirée de la réponse finale")
    if not reponse:
        session.modele_derniere_reponse = "aucun (échec des modèles)"
        plog.fin_tour(orchestrator.REPONSE_ERREUR_TECHNIQUE, session.modele_derniere_reponse)
        return orchestrator.REPONSE_ERREUR_TECHNIQUE

    session.modele_derniere_reponse = intent_router.MODELE_DERNIER_APPEL
    session.caler_sur_reponse(reponse)
    session.enregistrer(question, reponse)
    plog.fin_tour(reponse, session.modele_derniere_reponse)
    return reponse


if __name__ == "__main__":
    import os
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit("Erreur : GROQ_API_KEY non définie.")
    print("=" * 42)
    print(" Chatbot (agent à outils) démarré")
    print(" Tapez 'stop' pour quitter.")
    print("=" * 42)
    session = orchestrator.SessionMemoire()
    while True:
        q = input("\nVous : ").strip()
        if q.lower() in ("stop", "exit", "quit"):
            break
        if q:
            print("Chatbot :", repondre(q, session))
