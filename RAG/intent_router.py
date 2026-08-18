"""
ROUTEUR D'INTENTION — première étape du pipeline.

Utilise un LLM léger pour classer la question dans une catégorie ET extraire
les 3 entités essentielles (produit mentionné, catégorie, budget), en sortie
JSON minimale. Le reste (type de classement, en stock, alternatives,
sous-thème FAQ) est dérivé par du code déterministe ou par la cascade FAQ.

C'est CE routeur — pas la recherche vectorielle — qui décide quelle stratégie
de récupération utiliser derrière. C'est la clé pour éviter l'hallucination :
chaque catégorie a une source de données précise et vérifiable, jamais du texte
générique produit par le LLM seul.

Robustesse : la sortie du LLM est TOUJOURS validée (JSON parsable, catégorie
appartenant à la liste, entités normalisées). En cas de sortie invalide, on
retombe sur AUTRE au lieu de crasher ou de router au hasard.
"""

import json
import os
import re
import time

from dotenv import load_dotenv
from groq import Groq

import faq_data
import pipeline_log as plog

load_dotenv()
client_groq = Groq(api_key=os.environ.get("GROQ_API_KEY"))


# IDs EXACTS du catalogue Groq (pas les noms d'affichage — "Qwen 3.6 27B"
# ferait une erreur "model not found"). La liste des IDs valides s'obtient
# avec client.models.list().
# Le SECOURS doit être un modèle DIFFÉRENT du principal : chaque modèle Groq
# a son propre quota, et le secours sert justement à basculer quand le
# principal est épuisé.
MODELE_ROUTEUR = "qwen/qwen3.6-27b"
# Le secours doit savoir faire du TOOL CALLING et du jugement : le 8b fuyait
# les balises d'outils, inventait des arguments et recopiait le pool sans
# choisir — le 70b est fiable pour ça et a son propre quota journalier.
MODELE_SECOURS = "llama-3.3-70b-versatile"


def _adapter_params_modele(kwargs):
    """Qwen est un modèle À RAISONNEMENT : sans ce paramètre, ses blocs
    <think>...</think> polluent (voire remplacent entièrement, quand le
    raisonnement épuise la limite de tokens) la réponse rendue au client.
    reasoning_effort='none' DÉSACTIVE le raisonnement — mieux que
    reasoning_format='hidden' qui le génère quand même en interne.
    Le paramètre est retiré pour les autres modèles (erreur 400 sur Llama)."""
    if "qwen" in str(kwargs.get("model", "")).lower():
        kwargs.setdefault("reasoning_effort", "none")
    else:
        kwargs.pop("reasoning_effort", None)
    return kwargs


# DEBUG : modèle du dernier appel LLM RÉUSSI. Permet de savoir, pour chaque
# réponse envoyée au client, si elle a été rédigée par le modèle principal ou
# par le secours après une bascule 429 — indispensable pour interpréter la
# qualité des réponses pendant les tests (le secours est moins fiable).
MODELE_DERNIER_APPEL = None


def appel_llm_avec_retry(**kwargs):
    """Appel Groq avec retries + backoff, puis bascule sur le modèle de
    secours (quota séparé) si le modèle demandé reste indisponible.

    Sans ça, une limite de débit (429) — par minute ou quota journalier —
    fait retomber silencieusement le routeur sur AUTRE et le chatbot répond
    "je n'ai pas compris" à une question parfaitement claire.
    Utilisé aussi par l'orchestrateur pour la génération."""
    global MODELE_DERNIER_APPEL
    derniere_erreur = None
    _adapter_params_modele(kwargs)

    def _tracer_succes(reponse, debut):
        usage = getattr(reponse, "usage", None)
        tokens = (f", {usage.prompt_tokens} tokens in / {usage.completion_tokens} out"
                  if usage else "")
        mode = "avec outils" if kwargs.get("tools") else "texte"
        plog.etape("LLM", f"{kwargs.get('model')} ({mode}) -> "
                          f"{time.time() - debut:.1f}s{tokens}")

    for attente in (0, 3, 10, 20):
        if attente:
            plog.etape("LLM", f"retry dans {attente}s ({str(derniere_erreur)[:80]})")
            time.sleep(attente)
        debut = time.time()
        try:
            reponse = client_groq.chat.completions.create(**kwargs)
            MODELE_DERNIER_APPEL = kwargs.get("model")
            _tracer_succes(reponse, debut)
            return reponse
        except Exception as e:
            derniere_erreur = e
            # Quota JOURNALIER épuisé : attendre quelques secondes ne changera
            # rien, on bascule directement sur le modèle de secours.
            if "per day" in str(e).lower() or "tpd" in str(e).lower():
                break
    if kwargs.get("model") != MODELE_SECOURS:
        # Visible dans le journal : sans cette trace, une dégradation de
        # qualité (secours moins bon en tool calling) est indiagnosticable.
        plog.etape("LLM", f"⚠ bascule sur le modèle de secours {MODELE_SECOURS} "
                          f"(cause : {str(derniere_erreur)[:100]})")
        kwargs["model"] = MODELE_SECOURS
        _adapter_params_modele(kwargs)
        # Le secours a droit à ses propres retries : il peut être simplement
        # ralenti par sa limite par minute au moment de la bascule.
        for attente in (0, 5, 15):
            if attente:
                time.sleep(attente)
            debut = time.time()
            try:
                reponse = client_groq.chat.completions.create(**kwargs)
                MODELE_DERNIER_APPEL = kwargs.get("model")
                _tracer_succes(reponse, debut)
                return reponse
            except Exception:
                pass
    plog.etape("ERREUR", f"échec de tous les modèles : {str(derniere_erreur)[:100]}")
    raise derniere_erreur

# Catégories NON-FAQ. Les catégories FAQ sont dérivées automatiquement de
# faq_data.FAQ : ajouter une catégorie ou un sous-thème dans faq_data.py
# suffit pour que le routeur la connaisse — aucun code à modifier ici.
CATEGORIES_METIER = [
    "RECHERCHE_PRODUIT",       # découverte sémantique ouverte
    "CLASSEMENT_PRODUIT",      # meilleurs vendeurs, prix le plus bas/élevé, mieux notés -> agrégat SQL
    "INFO_PRODUIT",            # caractéristiques, matière, allergènes, garantie, avis -> lookup direct
    "STOCK_PRODUIT",           # disponibilité, réappro -> lookup direct
    "PRIX_PRODUIT",            # prix/promo d'un produit précis -> lookup direct
    "HISTORIQUE_PRIX",         # "pourquoi le prix a changé" -> HORS PÉRIMÈTRE (pas de données)
    "SUIVI_COLIS",             # "où est MON colis" (statut personnel) -> HORS PÉRIMÈTRE
]

CATEGORIES = (
    CATEGORIES_METIER
    + list(faq_data.FAQ.keys())    # FAQ_COMMANDE, FAQ_PAIEMENT, FAQ_LIVRAISON...
    + ["SALUTATION", "AUTRE"]
)

_SOUS_THEMES_FAQ = faq_data.sous_themes_disponibles()

# PROMPT MINIMAL — le routeur ne fait plus qu'UNE chose : classer + extraire
# 3 entités. Tout le reste (type de classement, en stock, alternatives,
# sous-thème FAQ) est dérivé par du code déterministe ou par la cascade FAQ
# (choisir_sous_theme_faq). Un prompt surchargé faisait oublier des champs au
# petit modèle de façon aléatoire — moins on lui demande, plus il est fiable.
SYSTEM_PROMPT_ROUTEUR = f"""Tu es un classifieur d'intentions pour un chatbot e-commerce.
Catégories possibles : {", ".join(CATEGORIES)}

Règles :
- SALUTATION = bonjour, merci, au revoir, small-talk. Mais "quel est le nom de ta boutique / qui êtes-vous" = FAQ_CONTACT.
- Toute intention d'achat ou de recherche ("je veux acheter X", "je cherche X", "j'ai un budget de X", "des alternatives à ce produit") = RECHERCHE_PRODUIT, jamais une catégorie FAQ.
- Tout superlatif ("le moins cher", "le plus vendu", "le mieux noté", "le prix le plus bas de la catégorie") = CLASSEMENT_PRODUIT, avec produit_mentionne rempli si un type de produit est cité ("téléphone", "robe").
- Caractéristiques / stock / prix d'UN produit précis = INFO_PRODUIT / STOCK_PRODUIT / PRIX_PRODUIT.
- "codes promo", "soldes", "fidélité" en général = FAQ_PROMOTIONS ; mais "une promo sur CE produit" = PRIX_PRODUIT.
- "où est MON colis" (statut personnel) = SUIVI_COLIS ; "comment suivre une commande" (procédure) = FAQ_COMMANDE.
- produit_reference_contextuelle = true si la question désigne un produit déjà discuté sans le nommer ("il", "ce produit", "cet article", "le deuxième").
- produit_mentionne : le nom ou type de produit écrit DANS LA QUESTION ("Smartphone Orbex X", "veste en jean", "téléphone"). Ne JAMAIS le recopier depuis l'historique. Ne JAMAIS y mettre "ce produit"/"cet article" : ce sont des références (produit_reference_contextuelle=true, produit_mentionne omis).
- budget_max : uniquement si un montant chiffré est écrit dans la question ("200 dt" -> 200). "pas cher" n'est PAS un budget.
- categorie_produit : Vêtement, Alimentation ou Électronique si identifiable (y compris via "cette catégorie" et le contexte de conversation).
Réponds UNIQUEMENT en JSON valide, sans aucun texte autour :
{{
  "categorie": "...",
  "produit_reference_contextuelle": true/false,
  "entites": {{
    "produit_mentionne": "...",
    "categorie_produit": "...",
    "budget_max": 0
  }}
}}
Omets les clés d'entites qui ne s'appliquent pas."""


INTENTION_PAR_DEFAUT = {
    "categorie": "AUTRE",
    "categorie_secondaire": None,
    "produit_reference_contextuelle": False,
    "entites": {},
}


def _normaliser_budget(valeur):
    """Le LLM peut renvoyer 100, "100", "100 TND"... -> float ou None."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)
    match = re.search(r"\d+(?:[.,]\d+)?", str(valeur))
    return float(match.group().replace(",", ".")) if match else None


def _normaliser_entites(entites, question=""):
    """Valide et normalise chaque entité — on ne fait JAMAIS confiance
    aveuglément à la sortie du LLM.

    ANCRAGE : produit et budget ne sont gardés que s'ils apparaissent
    RÉELLEMENT dans la question. Les petits modèles inventent facilement un
    budget ('pas chère' -> budget_max=100) ou recopient le produit de
    l'historique, et ces valeurs fantômes faussent le retrieval."""
    if not isinstance(entites, dict):
        return {}
    propres = {}
    question_bas = (question or "").lower()

    if entites.get("produit_mentionne"):
        pm = str(entites["produit_mentionne"]).strip()
        # Un DÉMONSTRATIF n'est pas un nom de produit : "ce produit",
        # "cet article"... sont des références au produit discuté — les
        # laisser passer ferait chercher LIKE '%ce produit%' (voire '%ce%'
        # en correspondance progressive) et remonterait n'importe quoi.
        pm_reduit = re.sub(r"^(ce|cet|cette|ces|le|la|les|mon|ma)\s+", "", pm.lower()).strip()
        if pm_reduit in ("produit", "article", "produits", "articles", "modele", "modèle", ""):
            pm = None
        # ANCRAGE : le produit doit être nommé dans la QUESTION COURANTE.
        # Avec l'historique en contexte, le petit LLM recopie parfois le
        # produit du tour précédent ici ("Il coûte combien ?" ->
        # produit_mentionne="Smartphone TechNova X") — ce qui écraserait le
        # produit réellement discuté. Les références au passé passent par
        # produit_reference_contextuelle, pas par ce champ.
        if pm:
            mots_significatifs = re.findall(r"\w{3,}", pm.lower())
            if any(m in question_bas for m in mots_significatifs):
                propres["produit_mentionne"] = pm

    categorie_produit = str(entites.get("categorie_produit") or "").strip().capitalize()
    if categorie_produit in ("Vêtement", "Alimentation", "Électronique"):
        propres["categorie_produit"] = categorie_produit

    # Un budget n'est crédible que si la question contient un chiffre
    budget = _normaliser_budget(entites.get("budget_max"))
    if budget is not None and budget > 0 and re.search(r"\d", question_bas):
        propres["budget_max"] = budget

    return propres


def choisir_sous_theme_faq(question, categorie_faq):
    """CASCADE FAQ : deuxième appel LLM ultra-léger, déclenché UNIQUEMENT
    pour les questions FAQ. Le prompt principal du routeur n'a plus à porter
    les ~60 sous-thèmes de toutes les catégories : on ne présente ici que les
    clés de LA catégorie concernée (~10), ce qui est plus court ET plus
    précis. Retourne une clé valide de faq_data.FAQ[categorie_faq], ou None
    (auquel cas l'orchestrateur passera toutes les politiques de la catégorie
    au LLM de réponse avec consigne de citer textuellement)."""
    cles = _SOUS_THEMES_FAQ.get(categorie_faq)
    if not cles:
        return None
    prompt = (
        f"Question d'un client de boutique en ligne : {question}\n"
        f"Choisis le sous-thème qui correspond exactement à cette question, parmi : "
        f"{', '.join(cles)}.\n"
        'Réponds UNIQUEMENT en JSON : {"sous_theme": "..."} — mets null si aucun ne correspond précisément.'
    )
    try:
        response = appel_llm_avec_retry(
            model=MODELE_ROUTEUR,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            response_format={"type": "json_object"},
        )
        sous_theme = json.loads(response.choices[0].message.content).get("sous_theme")
    except Exception:
        return None
    return sous_theme if sous_theme in cles else None


def classifier_intention(question, historique_conversation=None):
    """Retourne un dict {categorie, categorie_secondaire,
    produit_reference_contextuelle, entites} — TOUJOURS valide, même si le
    LLM renvoie du JSON malformé ou une catégorie inventée."""
    messages = [{"role": "system", "content": SYSTEM_PROMPT_ROUTEUR}]
    if historique_conversation:
        # Donne un peu de contexte récent pour résoudre "ce produit", "il", etc.
        messages.append({
            "role": "user",
            "content": f"Contexte de la conversation récente : {historique_conversation}",
        })
    messages.append({"role": "user", "content": question})

    try:
        response = appel_llm_avec_retry(
            model=MODELE_ROUTEUR,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
    except Exception:
        # API réellement indisponible (quota épuisé, panne) : à distinguer
        # d'une question incomprise — l'orchestrateur affichera un message
        # honnête "service saturé" au lieu de "je n'ai pas compris".
        intention = dict(INTENTION_PAR_DEFAUT)
        intention["categorie"] = "ERREUR_TECHNIQUE"
        return intention

    try:
        brut = json.loads(response.choices[0].message.content)
    except Exception:
        # JSON invalide : repli sûr, pas de crash
        return dict(INTENTION_PAR_DEFAUT)

    categorie = brut.get("categorie")
    if categorie not in CATEGORIES:
        categorie = "AUTRE"

    entites = _normaliser_entites(brut.get("entites"), question)

    # Entité DÉRIVÉE PAR CODE (déterministe — plus un champ demandé au LLM) :
    # exigence de disponibilité exprimée dans la question.
    if re.search(r"\ben stock\b|disponibles?\b", question.lower()):
        entites["en_stock_uniquement"] = True

    plog.etape("ROUTAGE", f"intention={categorie}, entités={entites}, "
                          f"réf. contextuelle={bool(brut.get('produit_reference_contextuelle'))}")
    return {
        "categorie": categorie,
        "categorie_secondaire": None,  # multi-intentions retiré du routeur (cas rare)
        "produit_reference_contextuelle": bool(brut.get("produit_reference_contextuelle")),
        "entites": entites,
    }
