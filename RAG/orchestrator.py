"""
ORCHESTRATEUR — relie routeur d'intention, sources de données, et génération LLM.

Principe anti-hallucination central : le LLM ne reçoit JAMAIS la question
seule. Il reçoit toujours (question + faits déjà récupérés depuis une source
vérifiée), avec l'instruction stricte de ne répondre qu'à partir de ces faits.
S'il n'y a pas de faits pour une catégorie (HISTORIQUE_PRIX, SUIVI_COLIS), le
LLM n'est même pas appelé pour "deviner" : une réponse honnête toute faite est
renvoyée directement.

Garde-fous ajoutés :
  - SALUTATION / AUTRE ne déclenchent JAMAIS de recherche produit (avant, un
    simple "bonjour" partait en recherche vectorielle et répondait avec des
    produits aléatoires).
  - Une référence contextuelle ("il coûte combien ?") SANS produit mémorisé
    demande une clarification au lieu de vectoriser un pronom et de répondre
    avec assurance sur le mauvais produit.
  - Un produit nommé explicitement est d'abord cherché par correspondance SQL
    exacte sur le nom (plus fiable qu'un embedding pour un nom précis).
  - Les politiques FAQ dont le sous-thème est identifié sont servies MOT POUR
    MOT, sans reformulation LLM.
  - Après génération, les prix cités dans la réponse sont vérifiés contre le
    contexte : un prix qui n'apparaît pas dans les faits déclenche une
    régénération avec rappel strict.
  - Mémoire de session : dernier produit discuté + derniers résultats montrés,
    pour résoudre "ce produit", "il", "le deuxième"... sur plusieurs tours.
"""

import os
import re

from dotenv import load_dotenv
from groq import Groq

import intent_router
import faq_data
import aggregate_queries
import pipeline_log as plog
import rag_search

load_dotenv()
client_groq = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# ID exact du catalogue Groq. En cas de saturation/quota, bascule automatique
# sur MODELE_SECOURS (intent_router) qui a un quota séparé.
MODELE_GENERATION = "qwen/qwen3.6-27b"

SYSTEM_PROMPT_REPONSE = """Tu es l'assistant d'une boutique en ligne.
Règles STRICTES :
- Réponds UNIQUEMENT à partir des faits fournis dans le contexte ci-dessous.
- N'invente JAMAIS un prix, un stock, une caractéristique ou une politique qui n'est pas dans le contexte.
- Si le contexte ne contient pas l'information demandée, dis clairement que tu ne l'as pas, ne comble pas le vide par une supposition.
- Recopie les prix, délais et quantités EXACTEMENT tels qu'ils apparaissent dans le contexte, sans les recalculer ni les arrondir.
- Si une note du contexte indique que des produits ont été écartés par les filtres, explique-le à l'utilisateur et propose d'élargir les critères.
- Sois concis et concret, cite les noms de produits exacts tels que fournis.
- Ne mentionne le PRIX d'un produit QUE si la question du client porte sur le prix, le budget ou une promotion ; recopie-le alors exactement. Sinon, présente les produits sans prix.
- Ne révèle JAMAIS de quantité exacte en stock : dis uniquement « disponible » ou « en rupture de stock ».
- Ne mentionne JAMAIS d'identifiant technique (ID produit, code interne type ELEC_00xxxx, code-barre) dans ta réponse : le client n'en a pas besoin.
"""

# Catégories pour lesquelles on n'a structurellement AUCUNE donnée fiable :
# on répond honnêtement sans même appeler le LLM pour "habiller" une réponse vide.
CATEGORIES_HORS_PERIMETRE = {
    "HISTORIQUE_PRIX": (
        "Je n'ai pas accès à l'historique des prix de ce produit. "
        "Je peux te confirmer son prix actuel si tu veux."
    ),
    "SUIVI_COLIS": (
        "Je n'ai pas accès au suivi de commande depuis cette conversation. "
        "Merci de consulter la section 'Mes commandes' de ton compte, ou de contacter le support avec ton numéro de commande."
    ),
}

REPONSE_SALUTATION = (
    "Bonjour ! Je suis l'assistant de la boutique. Je peux t'aider à trouver un produit, "
    "vérifier un prix, un stock, une promotion, ou répondre à tes questions sur la "
    "commande, la livraison et les retours. Que cherches-tu ?"
)

REPONSE_AUTRE = (
    "Je ne suis pas sûr d'avoir compris ta demande. Je peux t'aider à chercher un produit "
    "(vêtements, alimentation, électronique), vérifier un prix ou un stock, ou t'informer "
    "sur la commande, la livraison et les retours. Peux-tu reformuler ?"
)

REPONSE_CLARIFICATION_PRODUIT = (
    "De quel produit parles-tu exactement ? Donne-moi son nom (ou refais une recherche) "
    "et je te réponds tout de suite."
)

REPONSE_ERREUR_TECHNIQUE = (
    "Je rencontre un problème technique momentané (service saturé). "
    "Merci de réessayer dans quelques minutes."
)

# Dérivé automatiquement de faq_data.FAQ : toute nouvelle catégorie FAQ
# ajoutée dans faq_data.py est prise en charge sans modifier ce fichier.
FAQ_CATEGORIES = tuple(faq_data.FAQ.keys())


# ---------------------------------------------------------------------------
# Mémoire de session (multi-tours)
# ---------------------------------------------------------------------------

class SessionMemoire:
    """État de conversation : historique + dernier produit discuté + derniers
    résultats montrés. À créer une fois par utilisateur/session de chat et à
    passer à chaque appel de repondre()."""

    def __init__(self, max_echanges=10):
        self.max_echanges = max_echanges
        self.echanges = []          # [(question, reponse), ...]
        self.dernier_produit_id = None
        self.derniers_resultats_ids = []
        # DEBUG : modèle LLM ayant rédigé la DERNIÈRE réponse du tour
        # ("code (sans LLM)" pour les branches déterministes). Exposé par
        # l'API pour savoir qui répond réellement (principal vs secours).
        self.modele_derniere_reponse = None

    def historique_texte(self, n=3):
        """Résumé des n derniers échanges, injecté dans le routeur pour
        résoudre 'ce produit', 'il', 'le deuxième'..."""
        if not self.echanges:
            return None
        parties = []
        for question, reponse in self.echanges[-n:]:
            parties.append(f"Client : {question}\nAssistant : {reponse[:300]}")
        if self.dernier_produit_id:
            parties.append(f"(Dernier produit discuté : {self.dernier_produit_id})")
        return "\n".join(parties)

    def enregistrer(self, question, reponse):
        self.echanges.append((question, reponse))
        self.echanges = self.echanges[-self.max_echanges:]

    def memoriser_produits(self, produits, definir_referent=True):
        """À appeler avec la liste de produits candidats du tour courant.

        definir_referent=False : mémorise la liste montrée (pour "le deuxième
        de la liste") SANS changer le produit en cours de discussion. Utilisé
        pour les classements : "quel est le moins cher de la catégorie ?" est
        une parenthèse informative — le "ce produit" du tour suivant doit
        toujours désigner le produit dont le client parlait avant."""
        self._derniers_produits = [
            (p.get("product_id"), p.get("nom", ""), p.get("brand", ""))
            for p in produits if p.get("product_id")
        ]
        ids = [pid for pid, _, _ in self._derniers_produits]
        if ids:
            self.derniers_resultats_ids = ids
            if definir_referent or not self.dernier_produit_id:
                self.dernier_produit_id = ids[0]

    def caler_sur_reponse(self, reponse):
        """Aligne le produit mémorisé sur celui que la réponse MENTIONNE
        réellement. Sans ça, la mémoire garde le top-1 du retrieval alors que
        le LLM a pu mettre en avant un autre produit de la liste — et le
        "Il coûte combien ?" suivant répondrait sur le mauvais produit."""
        if not getattr(self, "_derniers_produits", None):
            return
        reponse_bas = reponse.lower()
        mentionnes = []
        for pid, nom, brand in self._derniers_produits:
            if not nom:
                continue
            pos = reponse_bas.find(nom.lower())
            if pos == -1:
                continue
            # Départage les produits homonymes par la mention de la marque
            pos_marque = reponse_bas.find(brand.lower()) if brand else -1
            mentionnes.append((pos, 0 if pos_marque != -1 else 1, pid))
        if mentionnes:
            mentionnes.sort()
            self.dernier_produit_id = mentionnes[0][2]
            self.derniers_resultats_ids = [m[2] for m in mentionnes]


# ---------------------------------------------------------------------------
# Vérification post-génération des prix (anti-hallucination de chiffres)
# ---------------------------------------------------------------------------

def _prix_cites(texte):
    """Extrait les montants 'X TND', 'X DT' ou 'X dinars' cités dans un texte.
    (Le LLM écrit parfois 'DT' au lieu de 'TND' — sans cette variante, des
    prix inventés en DT passaient sous le radar de la vérification.)"""
    montants = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:TND|DT|dinars?)\b", texte, flags=re.IGNORECASE)
    return {m.replace(",", ".") for m in montants}


def _verifier_prix(reponse, contexte):
    """Vrai si tous les prix cités dans la réponse existent dans le contexte.
    Cible l'hallucination la plus grave en e-commerce : annoncer un prix faux
    engage commercialement la boutique."""
    prix_contexte = _prix_cites(contexte)
    # On compare aussi les nombres bruts du contexte (un prix peut y être
    # écrit sans la devise juste à côté)
    nombres_contexte = {n.replace(",", ".") for n in re.findall(r"\d+(?:[.,]\d+)?", contexte)}
    return all(p in prix_contexte or p in nombres_contexte for p in _prix_cites(reponse))


def _nettoyer_raisonnement(texte):
    """Filet de sécurité pour les modèles à raisonnement (Qwen) : retire tout
    bloc <think>...</think> qui aurait fui dans la réponse malgré
    reasoning_format='hidden'. Un bloc non fermé (raisonnement tronqué par la
    limite de tokens) rend la réponse inutilisable -> on la vide pour que
    l'appelant la traite comme un échec."""
    texte = re.sub(r"<think>.*?</think>\s*", "", texte or "", flags=re.DOTALL)
    if "<think" in texte:
        return ""
    return texte.strip()


def _generer(contexte, question):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT_REPONSE},
        {"role": "user", "content": f"Contexte (données vérifiées) :\n{contexte}\n\nQuestion : {question}"},
    ]
    response = intent_router.appel_llm_avec_retry(
        model=MODELE_GENERATION,
        messages=messages,
        temperature=0,  # réponses factuelles contraintes au contexte : zéro créativité
    )
    reponse = _nettoyer_raisonnement(response.choices[0].message.content)
    if not reponse:
        # Réponse vide (raisonnement tronqué) : une chance au modèle de secours
        response = intent_router.appel_llm_avec_retry(
            model=intent_router.MODELE_SECOURS, messages=messages, temperature=0
        )
        reponse = _nettoyer_raisonnement(response.choices[0].message.content)
    if not reponse:
        raise RuntimeError("Réponse vide (raisonnement tronqué)")

    if _verifier_prix(reponse, contexte):
        plog.etape("VÉRIF", "prix cités : OK — tous présents dans le contexte fourni")
    if not _verifier_prix(reponse, contexte):
        # Un prix cité n'existe pas dans les faits fournis : une seule
        # régénération avec rappel explicite, plutôt que de laisser passer.
        plog.etape("GARDE-FOU", "un prix cité n'existe pas dans le contexte -> régénération avec rappel strict")
        messages.append({"role": "assistant", "content": reponse})
        messages.append({
            "role": "user",
            "content": (
                "ATTENTION : ta réponse contient un montant qui n'apparaît pas dans le "
                "contexte fourni. Réécris ta réponse en recopiant les prix STRICTEMENT "
                "tels qu'ils figurent dans le contexte, sans aucun calcul ni arrondi."
            ),
        })
        response = intent_router.appel_llm_avec_retry(
            model=MODELE_GENERATION,
            messages=messages,
            temperature=0,
        )
        reponse = _nettoyer_raisonnement(response.choices[0].message.content) or reponse
    return reponse


# ---------------------------------------------------------------------------
# Orchestration principale
# ---------------------------------------------------------------------------

def _reference_explicite(question):
    """Détection DÉTERMINISTE d'une référence au dernier produit discuté.
    Le flag du routeur LLM est instable (le petit modèle oublie parfois de le
    mettre) ; ces expressions, elles, ne trompent pas."""
    return bool(re.search(
        r"\b(ce produit|cet article|ce mod[eè]le|celui[- ]ci|celle[- ]ci|"
        r"alternatives?|similaires?|la m[eê]me chose)\b",
        question,
        re.IGNORECASE,
    ))


def _terme_produit(question):
    """Extraction de secours du terme produit depuis la question, quand le
    routeur n'a pas rempli produit_mentionne ("je cherche une veste en jean"
    -> "veste en jean"). Alimente le volet lexical de la recherche hybride ;
    sans correspondance de nom, c'est simplement sans effet."""
    t = question.lower().strip().rstrip(" ?!.")
    t = re.sub(
        r"^(je cherche|je recherche|je veux|je voudrais|j'aimerais|il me faut|"
        r"montrez?[- ]moi|montre[- ]moi|avez[- ]vous|vous avez|y a[- ]t[- ]il|proposez[- ]moi)\s+",
        "", t)
    t = re.sub(r"^(un|une|des|du|de la|le|la|les|l')\s+", "", t)
    return t if len(t) >= 4 else None


def _type_classement_depuis_question(question):
    """Détection déterministe du type de classement depuis la question (le
    champ n'est plus demandé au routeur LLM). Les superlatifs canoniques sont
    suffisamment univoques pour un simple motif."""
    q = question.lower()
    if re.search(r"moins cher|prix le plus bas|moins co[ûu]teux|meilleur prix|"
                 r"minimum (du|des|de) prix|prix minimum|\bmin\b.*prix|prix.*\bmin\b|prix le plus faible", q):
        return "prix_croissant"
    if re.search(r"plus cher|haut de gamme|prix le plus [ée]lev[ée]|"
                 r"maximum (du|des|de) prix|prix maximum|\bmax\b.*prix|prix.*\bmax\b", q):
        return "prix_decroissant"
    if re.search(r"mieux not|meilleures? notes?|meilleurs? avis", q):
        return "mieux_note"
    if re.search(r"vendeur|vendu|populaire|achet[ée]s|top vente|best", q):
        return "meilleures_ventes"
    return None


# Détection d'une demande d'idées/cadeau (utilisée aussi sur l'historique :
# "plutôt un produit alimentaire" reste une conversation cadeau)
_MOTIF_CADEAU = re.compile(r"cadeau|offrir|id[ée]es?|sugg[ée]r|recommand|conseil", re.IGNORECASE)

# Consigne d'adaptation au DESTINATAIRE : "ce qui s'offre" dépend de la
# personne (un clavier est un mauvais cadeau pour une mère mais un bon cadeau
# pour un ingénieur informatique) — aucune liste fixe ne peut être juste pour
# tous. Le POOL de produits reste déterministe (agrégat sur la base, prix et
# stocks réels) ; le LLM ne fait que CHOISIR dedans selon la personne décrite,
# ce qui est une tâche de jugement, pas un fait.
_CONSIGNE_ADAPTATION_CADEAU = (
    "Choisis les pistes les PLUS ADAPTÉES à la personne décrite par le client "
    "(sa relation, ses goûts, son métier : pour une mère, privilégie ce qui se "
    "fait plaisir — vêtement, gourmandise, montre ; pour un passionné "
    "d'informatique, un clavier ou un ordinateur sont pertinents). Évite "
    "l'épicerie du quotidien (fromage, lentilles, conserves) sauf si le profil "
    "du destinataire le justifie. "
)


def _contexte_suggestions(session, category=None, cadeau=False, demande_initiale=None):
    """Comportement VENDEUR quand la recherche ne trouve rien d'exploitable :
    - demande d'idées ("un cadeau pour ma mère") sans type de produit -> pool
      des mieux notés de CHAQUE univers, le LLM choisit selon le destinataire ;
    - univers connu mais description trop vague ("je veux électronique") ->
      pool des mieux notés de CET univers.
    Le pool est DÉTERMINISTE (agrégat) ; le LLM choisit dedans et pose des
    questions de qualification — jamais d'impasse sèche."""
    lignes = []
    produits = []
    if category:
        for p in aggregate_queries.mieux_notes(category=category, n=8):
            produits.append(p)
            lignes.append(f"- {rag_search.construire_texte_resume(p)}")
        consigne = (
            f"Le client cherche {'un CADEAU' if cadeau else 'un produit'} dans "
            f"l'univers {category}, sans produit précis identifiable au catalogue. "
            f"Joue le rôle d'un vendeur : propose 2-3 pistes parmi les produits "
            f"ci-dessous (une ligne chacun : nom, prix, un atout), "
            f"{_CONSIGNE_ADAPTATION_CADEAU if cadeau else ''}"
            f"PUIS pose une ou deux questions pour affiner "
            f"(type de produit précis ? budget ?). "
        )
    else:
        for cat in ("Vêtement", "Électronique", "Alimentation"):
            for p in aggregate_queries.mieux_notes(category=cat, n=5):
                produits.append(p)
                lignes.append(f"- [{cat}] {rag_search.construire_texte_resume(p)}")
        consigne = (
            "Le client cherche une IDÉE DE CADEAU sans préciser de type de produit. "
            "Joue le rôle d'un vendeur attentionné : propose brièvement 2-3 pistes "
            "parmi les produits ci-dessous (une ligne chacun, en variant les "
            "univers). " + _CONSIGNE_ADAPTATION_CADEAU +
            "PUIS pose une ou deux questions pour affiner : quels sont ses goûts ? "
            "quel univers l'intéresse (vêtements, gourmandises, électronique) ? "
            "quel budget ? "
        )
    if not produits:
        return ""
    # Le destinataire est souvent décrit dans un tour PRÉCÉDENT ("un cadeau
    # pour ma mère" puis "je veux electronique") : la génération ne recevant
    # pas l'historique, on rappelle la demande d'origine dans le contexte.
    if demande_initiale:
        consigne = f"Demande du client : « {demande_initiale} ». " + consigne
    # La liste est mémorisée (pour "le premier m'intéresse") mais sans changer
    # le référent : ce ne sont que des pistes.
    session.memoriser_produits(produits, definir_referent=False)
    return consigne + "Ne dis JAMAIS que tu n'as rien trouvé.\n" + "\n".join(lignes)


def _reponse_classement(question, entites, session):
    """Classements : réponse construite PAR LE CODE, sans appel LLM.
    La liste d'un agrégat est déjà structurée et exacte — la faire reformuler
    par un LLM ne peut qu'introduire des erreurs (produit n°2 annoncé comme
    'le moins cher', produits omis ou réordonnés, constaté en test)."""
    cat_produit = entites.get("categorie_produit")
    # "cette catégorie" sans catégorie extraite : on prend celle du dernier
    # produit discuté plutôt qu'un rayon codé en dur (répondre "Vêtement" à
    # un client qui parlait d'un produit alimentaire est incohérent).
    if not cat_produit and session.dernier_produit_id:
        frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
        referent = frais.get(session.dernier_produit_id)
        if referent:
            cat_produit = referent.get("category")
    type_classement = (
        entites.get("type_classement")
        or _type_classement_depuis_question(question)
        or "meilleures_ventes"
    )
    cat_txt = f" en {cat_produit}" if cat_produit else ""

    # Terme produit ("le téléphone le moins cher") : le classement doit être
    # restreint à ce type de produit, pas à toute la catégorie — sinon "le
    # téléphone le moins cher" répond avec des claviers et des écouteurs.
    terme = entites.get("produit_mentionne")
    terme_affiche = ""
    if terme:
        terme_affiche = re.sub(r"^(le|la|les|un|une|des|du)\s+", "", terme.strip(), flags=re.IGNORECASE)
        cat_txt = f" pour « {terme_affiche} »" + cat_txt

    # Sans catégorie détectée : rayon par défaut seulement s'il n'y a pas de
    # terme produit (avec un terme, on cherche dans tout le catalogue — "le
    # téléphone le moins cher" ne doit pas être limité au rayon Vêtement)
    cat_prix = cat_produit or (None if terme else "Vêtement")

    if type_classement == "prix_croissant":
        produits = aggregate_queries.prix_le_plus_bas(cat_prix, n=5, terme=terme)
        entete = f"Voici les prix les plus bas{cat_txt}, du moins cher au plus cher :"
    elif type_classement == "prix_decroissant":
        produits = aggregate_queries.prix_le_plus_eleve(cat_prix, n=5, terme=terme)
        entete = f"Voici les produits les plus chers{cat_txt} :"
    elif type_classement == "mieux_note":
        produits = aggregate_queries.mieux_notes(category=cat_produit, n=5, terme=terme)
        entete = f"Voici les produits les mieux notés par nos clients{cat_txt} :"
    else:
        produits = aggregate_queries.meilleurs_vendeurs(category=cat_produit, n=5, terme=terme)
        entete = (
            f"Voici nos produits les plus populaires{cat_txt} "
            f"(selon le volume d'avis clients pondéré par leur note) :"
        )

    if not produits:
        return f"Je n'ai trouvé aucun produit{cat_txt} pour établir ce classement."

    # Un classement ne change pas le produit en cours de discussion
    session.memoriser_produits(produits, definir_referent=False)
    lignes = [
        f"{i}. {rag_search.construire_texte_resume(p)}"
        for i, p in enumerate(produits, start=1)
    ]
    return (
        entete + "\n" + "\n".join(lignes)
        + "\n\nSouhaitez-vous plus de détails sur l'un de ces produits ?"
    )


def _contexte_produit_precis(question, intention, entites, session):
    """INFO/STOCK/PRIX sur un produit : référence contextuelle, nom exact,
    ou recherche vectorielle en dernier recours.
    Retourne (contexte, reponse_directe) — si reponse_directe n'est pas None,
    elle est renvoyée telle quelle (clarification)."""

    produit_mentionne = entites.get("produit_mentionne")

    # a) Produit NOMMÉ explicitement -> le nom PRIME sur la mémoire de session.
    # "Donne plus de détails sur ce téléphone Smartphone Orbex X" : même si la
    # question contient "ce téléphone", le client désigne l'Orbex X par son
    # nom — répondre sur le produit mémorisé (un TechNova) serait un
    # contresens. Correspondance progressive : nom complet, puis en retirant
    # les derniers mots.
    if produit_mentionne:
        correspondances = rag_search.correspondances_nom(produit_mentionne, n=3)
        if correspondances:
            session.memoriser_produits(correspondances)
            return "\n".join(
                rag_search.construire_texte_contexte(p) for p in correspondances
            ), None

    # b) Référence contextuelle PURE ("il", "ce produit", sans nom) -> produit
    # mémorisé de la session (flag du routeur OU détection regex de secours).
    # Si un nom était mentionné mais n'a rien matché, on ne tombe PAS ici :
    # la recherche vectorielle (c) le signalera honnêtement.
    if not produit_mentionne and (
        intention.get("produit_reference_contextuelle") or _reference_explicite(question)
    ):
        if session.dernier_produit_id:
            produits_frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
            if produits_frais:
                produit = list(produits_frais.values())[0]
                return rag_search.construire_texte_contexte(produit), None
        # Aucun produit mémorisé : on demande, on ne devine JAMAIS
        return "", REPONSE_CLARIFICATION_PRODUIT

    # c) Dernier recours : recherche vectorielle sur la question
    recherche = rag_search.rechercher(
        question, n_resultats=3, category=entites.get("categorie_produit")
    )
    session.memoriser_produits([r["produit"] for r in recherche["resultats"]])
    contexte = "\n".join(r["texte_contexte"] for r in recherche["resultats"])
    if produit_mentionne and contexte:
        # Le nom exact n'a pas matché : le LLM doit le dire au lieu d'affirmer
        contexte += (
            f"\nNote : aucun produit ne s'appelle exactement '{produit_mentionne}'. "
            f"Les produits ci-dessus sont les plus proches — préciser à l'utilisateur "
            f"qu'il s'agit peut-être d'un de ceux-là."
        )
    if recherche["note"]:
        contexte += f"\nNote : {recherche['note']}"
    return contexte, None


def repondre(question, session=None):
    """Point d'entrée du chatbot. Passer le MÊME objet SessionMemoire à chaque
    tour d'une conversation pour que 'ce produit', 'il', etc. soient résolus."""
    if session is None:
        session = SessionMemoire()  # session jetable (mono-tour)

    # Par défaut, la réponse du tour est construite par le code (salutation,
    # classement, FAQ mot pour mot...) ; écrasé plus bas si un LLM rédige.
    session.modele_derniere_reponse = "code (sans LLM)"

    plog.debut_tour(question, "routeur")
    plog.etape("SESSION", f"{len(session.echanges)} échange(s) en mémoire, "
               f"produit en discussion : {session.dernier_produit_id or 'aucun'}")

    intention = intent_router.classifier_intention(question, session.historique_texte())
    session.derniere_intention = intention  # trace de debug/évaluation
    categorie = intention.get("categorie", "AUTRE")
    entites = intention.get("entites", {})

    # 0. API indisponible (quota/panne) : message honnête, pas "j'ai pas compris"
    if categorie == "ERREUR_TECHNIQUE":
        plog.etape("BRANCHE", "ERREUR_TECHNIQUE (API LLM indisponible)")
        session.modele_derniere_reponse = "aucun (échec des modèles)"
        plog.fin_tour(REPONSE_ERREUR_TECHNIQUE, session.modele_derniere_reponse)
        return REPONSE_ERREUR_TECHNIQUE

    # GARDE-FOUS DÉTERMINISTES sur le routage (le petit LLM se trompe) :
    # a) Une intention d'ACHAT explicite ne part JAMAIS en FAQ, salutation ou
    #    lookup produit ("je veux acheter un téléphone" classé FAQ_CONTACT ou
    #    "je cherche une robe" classé INFO_PRODUIT = mauvaise branche)
    question_bas = question.lower()
    if categorie not in ("RECHERCHE_PRODUIT", "CLASSEMENT_PRODUIT"):
        if re.search(
            r"je (veux|voudrais|souhaite) (acheter|commander|trouver)|"
            r"je (cherche|recherche)\b|montrez?[- ]moi|propose[z]?[- ]moi",
            question_bas,
        ) and not re.search(
            # "je cherche à retourner un article" : sujet SAV, pas produit
            r"retourn|rembours|ma commande|livraison|colis|paiement|facture",
            question_bas,
        ):
            categorie = "RECHERCHE_PRODUIT"

    # a-bis) Un SUPERLATIF de classement ("le moins cher", "le minimum des
    #    prix", "le plus vendu") force CLASSEMENT_PRODUIT — sauf si la
    #    question fait référence au produit en cours ("des alternatives moins
    #    chères à ce produit" reste une recherche de similaires).
    if (categorie not in ("CLASSEMENT_PRODUIT",) and categorie not in FAQ_CATEGORIES
            and not _reference_explicite(question)
            and _type_classement_depuis_question(question)):
        categorie = "CLASSEMENT_PRODUIT"

    # a-ter) Un problème de RETOUR/REMBOURSEMENT ne finit jamais en "je n'ai
    #    pas compris" ("ce produit ne me convient pas, que faire ?" doit
    #    aboutir aux politiques de retour).
    if categorie in ("AUTRE", "SALUTATION") and re.search(
        r"retourn|rembours|ne (me |lui |nous )?convient pas|[ée]changer", question.lower()
    ):
        categorie = "FAQ_RETOURS"

    # b) "J'ai un budget de 200 dt" : ce n'est PAS une question sur le prix du
    #    produit en cours ni une question FAQ, c'est une CONTRAINTE de
    #    recherche. On force la référence contextuelle : la recherche doit
    #    porter sur des produits SIMILAIRES à ce dont on parlait (des
    #    téléphones si on parlait de téléphones), sous ce budget — vectoriser
    #    la phrase "j'ai un budget 200dt" seule ne trouverait rien.
    if (entites.get("budget_max")
            and not entites.get("produit_mentionne")
            and categorie not in ("CLASSEMENT_PRODUIT",)
            and re.search(r"\bbudget\b|moins de|maximum|\bmax\b|\bdt\b|\btnd\b|dinars?", question.lower())):
        categorie = "RECHERCHE_PRODUIT"
        if session.dernier_produit_id:
            intention["produit_reference_contextuelle"] = True

    # 1. Salutations / small-talk / incompris : réponse fixe, JAMAIS de retrieval
    if categorie == "SALUTATION":
        plog.etape("BRANCHE", "SALUTATION -> réponse fixe, aucun retrieval ni LLM")
        session.enregistrer(question, REPONSE_SALUTATION)
        plog.fin_tour(REPONSE_SALUTATION, session.modele_derniere_reponse)
        return REPONSE_SALUTATION
    if categorie == "AUTRE":
        plog.etape("BRANCHE", "AUTRE (incompris) -> réponse fixe de reformulation")
        session.enregistrer(question, REPONSE_AUTRE)
        plog.fin_tour(REPONSE_AUTRE, session.modele_derniere_reponse)
        return REPONSE_AUTRE

    # 2. Cas hors périmètre : réponse honnête directe, pas d'appel LLM inutile
    if categorie in CATEGORIES_HORS_PERIMETRE:
        plog.etape("BRANCHE", f"{categorie} -> hors périmètre, réponse honnête directe")
        reponse = CATEGORIES_HORS_PERIMETRE[categorie]
        session.enregistrer(question, reponse)
        plog.fin_tour(reponse, session.modele_derniere_reponse)
        return reponse

    contexte = ""

    # 3. FAQ statique : sous-thème identifié -> politique servie MOT POUR MOT.
    # EXCEPTION : si la question de politique porte sur LE produit en cours
    # ("combien coûte la livraison de cet article ?"), la FICHE PRODUIT prime —
    # ses valeurs exactes (coût 3.37 TND, international ou non, moyens de
    # paiement...) peuvent contredire la politique générique, et servir la
    # politique seule ferait citer un montant faux pour ce produit.
    if categorie in FAQ_CATEGORIES:
        plog.etape("BRANCHE", f"FAQ ({categorie})")
        ref_produit = None
        if session.dernier_produit_id and (
            intention.get("produit_reference_contextuelle") or _reference_explicite(question)
        ):
            frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
            ref_produit = frais.get(session.dernier_produit_id)

        # CASCADE FAQ : le sous-thème n'est plus extrait par le prompt
        # principal (trop lourd : ~60 clés) mais par un 2e appel LLM léger,
        # limité aux clés de LA catégorie concernée. Appelé seulement quand
        # il servira (pas de fiche produit prioritaire).
        reponse_exacte = None
        if not ref_produit:
            sous_theme = intent_router.choisir_sous_theme_faq(question, categorie)
            reponse_exacte = faq_data.reponse_exacte(categorie, sous_theme) if sous_theme else None
        if reponse_exacte:
            plog.etape("BRANCHE", "sous-thème FAQ identifié -> politique servie MOT POUR MOT")
            session.enregistrer(question, reponse_exacte)
            plog.fin_tour(reponse_exacte, session.modele_derniere_reponse)
            return reponse_exacte

        contexte = (
            "Politiques officielles de la boutique (à citer textuellement, sans reformuler "
            "les délais ni les conditions) :\n" + faq_data.toutes_les_entrees(categorie)
        )
        if ref_produit:
            contexte = (
                "Le client pose une question de politique (livraison, paiement, retour...) "
                "SUR un produit précis. Les valeurs de la FICHE PRODUIT ci-dessous PRIMENT "
                "sur les politiques générales : réponds d'abord avec les données exactes du "
                "produit (coût de livraison, délai, international ou non, moyens de "
                "paiement, conditions de retour), et n'utilise la politique générale que "
                "pour ce que la fiche ne couvre pas. Ne mélange JAMAIS les montants des "
                "deux sources.\n\nFICHE PRODUIT :\n"
                + rag_search.construire_texte_contexte(ref_produit)
                + "\n\n" + contexte
            )

    # 4. Classement / agrégat : réponse déterministe construite par le code
    elif categorie == "CLASSEMENT_PRODUIT":
        plog.etape("BRANCHE", "CLASSEMENT_PRODUIT -> réponse construite par le CODE (agrégat SQL, sans LLM)")
        reponse = _reponse_classement(question, entites, session)
        session.enregistrer(question, reponse)
        plog.fin_tour(reponse, session.modele_derniere_reponse)
        return reponse

    # 5. Infos produit / stock / prix sur un produit précis
    elif categorie in ("INFO_PRODUIT", "STOCK_PRODUIT", "PRIX_PRODUIT"):
        plog.etape("BRANCHE", f"{categorie} -> produit précis (nom exact > mémoire de session > vectoriel)")
        contexte, reponse_directe = _contexte_produit_precis(question, intention, entites, session)
        plog.etape("CONTEXTE", f"contexte produit : {len(contexte)} caractères"
                   + (f" | réponse directe : {reponse_directe[:60]}..." if reponse_directe else ""))
        if reponse_directe:
            session.enregistrer(question, reponse_directe)
            plog.fin_tour(reponse_directe, session.modele_derniere_reponse)
            return reponse_directe

    # 6. Recherche produit ouverte (avec TOUS les filtres extraits par le routeur).
    # Contexte RÉSUMÉ + consigne de brièveté : une question de découverte
    # attend une liste d'options courte et comparative, pas la fiche technique
    # complète d'un produit (les détails viennent quand le client choisit).
    else:
        requete = question
        category = entites.get("categorie_produit")
        prix_max = entites.get("budget_max")
        entete_recherche = (
            "Question de DÉCOUVERTE produit. Présente les options ci-dessous de façon "
            "COURTE et comparative : nom, prix, disponibilité et 1-2 atouts chacune, "
            "en 1-2 lignes par produit maximum. Ne recopie PAS tous les détails. "
            "Termine en proposant d'en dire plus sur celui qui intéresse le client. "
            "Ces résultats sont les plus pertinents du catalogue mais pas forcément les "
            "seuls : ne JAMAIS affirmer qu'aucun autre produit n'existe.\n"
        )

        # "Des alternatives (moins chères) à ce produit" : on cherche des
        # produits SIMILAIRES au produit mémorisé (même texte descriptif, même
        # catégorie), pas le sens littéral de la phrase "alternatives moins
        # chères" — sinon la recherche vectorielle remonte n'importe quoi.
        referent = None
        if (intention.get("produit_reference_contextuelle")
                or _reference_explicite(question)) and session.dernier_produit_id:
            frais = rag_search.recuperer_produits_frais([session.dernier_produit_id])
            referent = frais.get(session.dernier_produit_id)
        if referent:
            requete = f"{referent.get('nom', '')} {referent.get('description_courte', '')}"
            category = referent.get("category") or category
            prix_ref = rag_search.prix_effectif(referent)
            if prix_max is None and re.search(r"moins ch|pas ch|meilleur prix|moins co[ûu]teu", question.lower()):
                prix_max = prix_ref
            entete_recherche = (
                f"Le client cherche des ALTERNATIVES à « {referent.get('nom')} "
                f"({referent.get('brand')}) », dont le prix actuel est {prix_ref} TND. "
                f"Présente les options ci-dessous brièvement (nom, prix, dispo, 1-2 atouts), "
                f"en comparant leur prix à celui du produit de référence. "
                f"Ne JAMAIS affirmer qu'aucune autre alternative n'existe.\n"
            )

        recherche = rag_search.rechercher(
            requete,
            n_resultats=6 if referent else 5,
            category=category,
            prix_max=prix_max,
            en_stock_uniquement=entites.get("en_stock_uniquement", False),
            mode_contexte="resume",
            # Recherche hybride : le terme produit (extrait par le routeur, ou
            # dérivé de la question en secours) met les correspondances de nom
            # en tête (pas pour les alternatives, où la requête est déjà
            # construite depuis le produit de référence)
            nom_produit=None if referent else (
                entites.get("produit_mentionne") or _terme_produit(question)
            ),
        )
        resultats = recherche["resultats"]
        if referent:
            # Le produit de référence lui-même n'est pas une "alternative"
            resultats = [
                r for r in resultats
                if r["produit"].get("product_id") != referent.get("product_id")
            ][:5]

            # Repli : aucun produit similaire sous le plafond de prix. On
            # montre quand même les similaires, en le disant honnêtement —
            # un contexte vide donnerait une réponse confuse. Deux cas
            # distincts (à ne pas confondre, les messages sont opposés) :
            #   - plafond = budget du CLIENT ("j'ai 200 dt") -> "rien dans ce
            #     budget, voici les moins chers au-dessus"
            #   - plafond = prix du produit de référence ("alternatives moins
            #     chères") -> "c'est déjà l'un des moins chers"
            if not resultats and prix_max is not None:
                budget_client = entites.get("budget_max")
                if budget_client is not None:
                    # Cas budget dépassé : le client veut LE MOINS CHER de ce
                    # type de produit. C'est un CLASSEMENT déterministe (comme
                    # "le téléphone le moins cher") — pas une recherche par
                    # similarité, qui ne remontait que les voisins du produit
                    # de référence (des Quantia à 639-855 TND) en ratant les
                    # vrais moins chers du rayon (TechNova à 294 TND).
                    terme_type = (referent.get("nom") or "").split()[0] or None
                    moins_chers = aggregate_queries.prix_le_plus_bas(
                        referent.get("category") or category, n=6, terme=terme_type
                    )
                    resultats = [
                        {"produit": p, "texte_contexte": rag_search.construire_texte_resume(p)}
                        for p in moins_chers
                        if p.get("product_id") != referent.get("product_id")
                    ][:5]
                    plog.etape("BRANCHE", f"repli budget dépassé -> les moins chers du type : "
                               f"{[r['produit'].get('nom') for r in resultats]}")
                    entete_recherche = (
                        f"AUCUN produit de ce type ne rentre dans le budget de {budget_client} TND "
                        f"du client. Dis-le clairement, puis présente les options les moins chères "
                        f"ci-dessous (déjà triées du moins cher au plus cher) DANS CET ORDRE, en "
                        f"précisant que chacune DÉPASSE ce budget. Ne dis JAMAIS qu'un produit est "
                        f"dans le budget si son prix est supérieur à {budget_client} TND.\n"
                    )
                else:
                    recherche = rag_search.rechercher(
                        requete, n_resultats=6, category=category, mode_contexte="resume"
                    )
                    plog.etape("BRANCHE", "repli : aucune alternative moins chère -> similaires plus chers, dit honnêtement")
                    resultats = [
                        r for r in recherche["resultats"]
                        if r["produit"].get("product_id") != referent.get("product_id")
                    ][:5]
                    entete_recherche = (
                        f"Aucun produit similaire n'est MOINS CHER que « {referent.get('nom')} "
                        f"({referent.get('brand')}) » à {rag_search.prix_effectif(referent)} TND — "
                        f"c'est déjà l'un des moins chers de sa catégorie. Dis-le clairement au "
                        f"client, puis présente brièvement les produits similaires ci-dessous "
                        f"(nom, prix, dispo) en précisant qu'ils sont plus chers.\n"
                    )

        # Recherche vide sans référent : comportement VENDEUR au lieu d'une
        # impasse — pool des mieux notés (de l'univers connu, ou de tous les
        # univers pour une demande d'idées/cadeau) + questions pour affiner.
        # La "conversation cadeau" est détectée aussi sur les tours précédents :
        # "je veux electronique" après "un cadeau pour ma mère" reste une
        # recherche de cadeau, adaptée au destinataire.
        questions_cadeau = [
            q for q, _ in session.echanges[-2:] if _MOTIF_CADEAU.search(q)
        ]
        if _MOTIF_CADEAU.search(question_bas):
            questions_cadeau.append(question)
        est_conversation_cadeau = bool(questions_cadeau)
        if not resultats and not referent and (category or est_conversation_cadeau):
            contexte = _contexte_suggestions(
                session,
                category=category,
                cadeau=est_conversation_cadeau,
                demande_initiale=questions_cadeau[0] if questions_cadeau else None,
            )
        else:
            session.memoriser_produits([r["produit"] for r in resultats])
            textes = "\n".join(f"- {r['texte_contexte']}" for r in resultats)
            if textes:
                contexte = entete_recherche + textes
            if recherche["note"]:
                contexte = (contexte + "\n" if contexte else "") + f"Note : {recherche['note']}"

    # 7. Question secondaire (ex: produit + politique de retours) : on ajoute
    # les politiques concernées au contexte au lieu de perdre la moitié de la question
    categorie_secondaire = intention.get("categorie_secondaire")
    if categorie_secondaire in FAQ_CATEGORIES:
        contexte += (
            "\nPolitiques officielles de la boutique (à citer textuellement) :\n"
            + faq_data.toutes_les_entrees(categorie_secondaire)
        )

    if not contexte.strip():
        # Jamais d'impasse sèche : on invite toujours le client à préciser
        plog.etape("BRANCHE", "contexte vide -> invitation à préciser (jamais d'impasse sèche)")
        reponse = (
            "Je n'ai pas trouvé de produit correspondant à ta demande dans notre "
            "catalogue actuel. Peux-tu préciser ce que tu cherches — par exemple un "
            "type de produit (vêtement, alimentation, électronique), une marque ou "
            "un budget ? Je pourrai alors te proposer des options adaptées."
        )
        session.enregistrer(question, reponse)
        plog.fin_tour(reponse, session.modele_derniere_reponse)
        return reponse

    plog.etape("CONTEXTE", f"génération contrainte : {len(contexte)} caractères de faits vérifiés")
    try:
        reponse = _generer(contexte, question)
    except Exception:
        # Génération impossible malgré retries + modèle de secours
        session.modele_derniere_reponse = "aucun (échec des modèles)"
        plog.fin_tour(REPONSE_ERREUR_TECHNIQUE, session.modele_derniere_reponse)
        return REPONSE_ERREUR_TECHNIQUE
    session.modele_derniere_reponse = intent_router.MODELE_DERNIER_APPEL
    session.caler_sur_reponse(reponse)
    session.enregistrer(question, reponse)
    plog.fin_tour(reponse, session.modele_derniere_reponse)
    return reponse


if __name__ == "__main__":
    if not os.environ.get("GROQ_API_KEY"):
        raise SystemExit("Erreur : GROQ_API_KEY non définie.")

    # Création de la session (mémoire de conversation)
    session = SessionMemoire()

    print("==========================================")
    print(" Chatbot démarré")
    print(" Tapez 'stop' pour quitter.")
    print("==========================================")

    while True:
        question = input("\nVous : ").strip()

        # Arrêter la conversation
        if question.lower() == "stop":
            print("Chatbot : Au revoir !")
            break

        # Ignorer les entrées vides
        if not question:
            continue

        try:
            reponse = repondre(question, session)
            print(f"Chatbot : {reponse}")
        except Exception as e:
            print(f"Erreur : {e}")
