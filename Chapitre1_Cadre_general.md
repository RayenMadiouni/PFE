# Chapitre 1. Cadre général du projet

## Introduction

Ce chapitre a pour vocation de situer notre projet dans son environnement professionnel et technologique. Nous y présentons dans un premier temps l'organisme d'accueil ainsi que ses domaines d'intervention. Nous exposons ensuite le contexte dans lequel s'inscrit ce travail, avant de mener une étude analytique des solutions ERP intégrant l'intelligence artificielle disponibles sur le marché. Cette analyse nous conduira à formuler la problématique du projet et à introduire la solution que nous proposons. Le chapitre se clôture par la présentation de la démarche méthodologique retenue pour piloter le développement.

## 1. Présentation de l'organisme d'accueil

Cette section est dédiée à la présentation de la société HNCDEV, au sein de laquelle ce projet de fin d'études a été réalisé, ainsi qu'à la description de ses principaux champs d'activité.

### 1.1 Présentation générale de HNCDEV

HNCDEV est une société tunisienne opérant dans le secteur des technologies de l'information. Elle conçoit et réalise des solutions logicielles sur mesure, en particulier des applications web et mobiles destinées aux entreprises souhaitant digitaliser leurs processus métiers.

Son offre couvre l'ensemble du cycle de vie d'un produit logiciel : de l'étude des besoins à la maintenance évolutive, en passant par la conception, le développement et le déploiement. Pour cela, elle s'appuie sur une équipe d'ingénieurs maîtrisant les frameworks récents du développement web et mobile ainsi que les architectures logicielles modernes.

HNCDEV se démarque par une démarche centrée sur la qualité des livrables, une forte capacité d'adaptation aux spécificités métiers de ses clients et une volonté constante d'intégrer les technologies émergentes, notamment l'intelligence artificielle, dans ses réalisations [1].

La figure 1 présente le logo de la société :

*(Figure 1 : Logo de HNCDEV [1])*

### 1.2 Les secteurs d'activité de HNCDEV

Les interventions de HNCDEV s'organisent autour des axes suivants :

- La conception et le développement d'applications web personnalisées (React, Angular, Vue.js) ;
- La réalisation d'applications mobiles multiplateformes (React Native, Flutter) ;
- La mise en place de systèmes d'information d'entreprise (ERP, CRM, plateformes métiers) ;
- L'intégration de briques d'intelligence artificielle et d'automatisation dans les solutions logicielles ;
- La maintenance, le support et l'évolution des systèmes déployés.

À travers ces activités, HNCDEV participe activement à la transformation numérique des PME et des micro-entreprises tunisiennes, en leur fournissant des outils qui améliorent leur productivité et renforcent leur compétitivité.

## 2. Contexte général du projet

Les systèmes ERP (Enterprise Resource Planning) constituent aujourd'hui la colonne vertébrale de la gestion d'entreprise : ils centralisent au sein d'une plateforme unique les données et les processus liés aux ventes, aux achats, aux stocks, aux clients et aux fournisseurs. En unifiant les flux d'information, ils réduisent la redondance des données, limitent les erreurs de saisie et offrent une vision consolidée de l'activité.

Néanmoins, la grande majorité des ERP actuellement en exploitation demeurent des systèmes **réactifs** : ils enregistrent et restituent l'information, mais l'initiative reste entièrement à la charge de l'utilisateur. C'est l'opérateur humain qui doit surveiller les niveaux de stock, anticiper les besoins de réapprovisionnement, analyser les historiques de vente pour en dégager des tendances, ou encore répondre manuellement aux sollicitations des clients. Cette dépendance à l'intervention humaine engendre des tâches répétitives chronophages, des délais de réaction importants et des décisions parfois prises sur la base d'intuitions plutôt que de données.

L'essor récent de l'intelligence artificielle — apprentissage automatique (Machine Learning), grands modèles de langage (LLM) et outils d'automatisation de workflows — ouvre la voie à une nouvelle génération d'ERP dits **proactifs et intelligents**. Un tel système est capable de :

- **automatiser** les tâches répétitives et les enchaînements de processus métier ;
- **prédire** les ventes futures et recommander des décisions d'approvisionnement ;
- **interagir** en langage naturel avec les clients et les employés à travers des assistants conversationnels connectés aux données de l'entreprise.

C'est précisément dans cette perspective que s'inscrit notre projet de fin d'études, réalisé au sein de HNCDEV. Il vise à enrichir un ERP existant, développé par l'entreprise et destiné aux micro-entrepreneurs tunisiens, par un ensemble de modules d'intelligence artificielle transformant cet outil de gestion classique en un véritable assistant de pilotage de l'activité.

## 3. Étude et critique de l'existant

Avant de concevoir notre solution, il est indispensable d'examiner la manière dont les principaux éditeurs d'ERP du marché intègrent l'intelligence artificielle dans leurs produits. Cette étude permet d'identifier les bonnes pratiques du domaine et de mettre en évidence les limites qui justifieront notre proposition.

### 3.1 Étude de l'existant

Nous examinons dans cette section quatre solutions représentatives du marché : **SAP S/4HANA**, **Oracle ERP Cloud**, **Microsoft Dynamics 365** et **Odoo**.

#### 3.1.1 SAP S/4HANA et l'assistant Joule

SAP S/4HANA figure parmi les ERP les plus déployés à l'échelle mondiale. Édité par la société allemande SAP SE, il s'appuie sur une base de données en mémoire (HANA) garantissant des performances de traitement élevées. Sur le volet de l'intelligence artificielle, SAP a introduit **Joule**, un copilote conversationnel intégré à l'ensemble de la suite, ainsi que des fonctions d'apprentissage automatique embarquées couvrant la prévision de la demande, la détection d'anomalies et l'automatisation de la saisie. Ces capacités restent toutefois réservées aux éditions cloud les plus onéreuses, et leur mise en œuvre exige des projets d'intégration longs et coûteux, hors de portée des petites structures [2].

*(Figure 2 : Interface principale de SAP S/4HANA)*

#### 3.1.2 Oracle ERP Cloud

Oracle ERP Cloud est une suite de gestion proposée en mode SaaS par Oracle Corporation. Elle se distingue par ses capacités analytiques natives et par l'intégration progressive d'agents d'intelligence artificielle dans ses modules de finance, d'approvisionnement et de gestion de projet : prévisions budgétaires assistées, traitement intelligent des documents et recommandations automatisées. En contrepartie, son modèle de licence par abonnement génère des coûts récurrents élevés, et l'exploitation avancée de ses fonctions d'IA suppose une expertise technique confirmée [3].

*(Figure 3 : Interface principale d'Oracle ERP Cloud)*

#### 3.1.3 Microsoft Dynamics 365 et Copilot

Microsoft Dynamics 365 est une suite d'applications de gestion couvrant les ventes, la finance, la chaîne logistique et la relation client. Microsoft y a généralisé son assistant **Copilot**, fondé sur les grands modèles de langage, qui permet notamment de générer des synthèses, de rédiger des communications clients et d'interroger les données en langage naturel. La prévision de la demande et le scoring des opportunités commerciales font également partie des fonctions proposées. Cette suite reste cependant conçue pour des organisations de taille intermédiaire à grande, avec une tarification par utilisateur qui pèse rapidement sur le budget d'une petite entreprise [4].

*(Figure 4 : Interface principale de Microsoft Dynamics 365)*

#### 3.1.4 Odoo

Odoo est une suite modulaire open source de gestion d'entreprise, proposant plus d'une trentaine d'applications couvrant la comptabilité, les ventes, les achats, l'inventaire ou encore le commerce électronique. Sa flexibilité, son interface accessible et son modèle économique en font une solution prisée des PME. En matière d'intelligence artificielle, Odoo a introduit quelques fonctionnalités ponctuelles (numérisation de factures par OCR, génération de contenu, scoring de prospects), mais ne propose ni moteur de prévision des ventes réellement personnalisable, ni assistant conversationnel connecté aux données de gestion de l'entreprise [5].

*(Figure 5 : Interface principale de la plateforme Odoo)*

### 3.2 Critique de l'existant

Le tableau 1 synthétise la comparaison des quatre solutions étudiées, au regard des critères les plus pertinents pour notre contexte : la richesse des capacités d'IA, leur accessibilité et leur adéquation aux petites structures [6].

**Tableau 1 : Étude comparative des capacités IA des solutions ERP**

| Critère | SAP S/4HANA | Oracle ERP Cloud | Microsoft Dynamics 365 | Odoo |
|---|---|---|---|---|
| Prédiction des ventes intégrée | Oui (éditions cloud) | Oui | Oui | Non native |
| Assistant conversationnel connecté aux données | Joule | Agents IA en cours de déploiement | Copilot | Absent |
| Automatisation des workflows métier | Avancée (SAP Build) | Avancée | Power Automate | Actions automatisées basiques |
| Personnalisation des modèles IA | Limitée | Limitée | Limitée | — |
| Coût total de possession | Très élevé | Élevé | Élevé | Modéré |
| Complexité de mise en œuvre | Très forte | Forte | Forte | Moyenne |
| Adaptabilité aux micro-entreprises | Faible | Faible | Partielle | Bonne |
| Dépendance à l'éditeur (lock-in) | Forte | Forte | Forte | Faible (open source) |

L'analyse de ce tableau fait ressortir un constat clair : les capacités d'intelligence artificielle les plus abouties (prévision, assistants conversationnels, automatisation intelligente) sont aujourd'hui concentrées dans les suites destinées aux grandes organisations. Leur coût, leur complexité de déploiement et la dépendance qu'elles créent vis-à-vis de l'éditeur les rendent inadaptées aux micro-entreprises. À l'inverse, les solutions accessibles financièrement, telles qu'Odoo, n'offrent que des fonctions d'IA fragmentaires : les modèles ne sont pas personnalisables sur les données propres de l'entreprise, et aucun assistant conversationnel n'est nativement relié au référentiel de gestion.

Par ailleurs, aucune de ces solutions ne répond pleinement aux besoins spécifiques des micro-entrepreneurs tunisiens : interfaces pensées pour des utilisateurs non techniciens, coûts maîtrisés, et possibilité d'interagir avec le système de gestion par des canaux de communication familiers (messageries instantanées, langage naturel).

## 4. Synthèse comparative et justification du choix

Il ressort de l'étude précédente que le marché est structuré autour de deux pôles : d'un côté des suites puissantes mais coûteuses et complexes (SAP, Oracle, Microsoft), de l'autre des solutions abordables mais limitées sur le plan de l'intelligence artificielle (Odoo). Aucun de ces produits ne combine simultanément l'accessibilité financière, la simplicité d'usage et des capacités d'IA personnalisées sur les données réelles de l'entreprise.

Ce constat justifie l'orientation retenue pour notre projet : plutôt que d'adopter une suite du marché, nous choisissons de **doter l'ERP développé par HNCDEV de ses propres modules d'intelligence artificielle**, construits à partir de technologies open source (n8n pour l'automatisation, des algorithmes de Machine Learning pour la prédiction, et l'approche RAG pour l'assistant conversationnel). Cette démarche garantit une maîtrise totale des coûts, une personnalisation complète des modèles sur les données de chaque entreprise, et une indépendance vis-à-vis des éditeurs propriétaires.

## 5. Problématique

Les micro-entrepreneurs utilisateurs d'un ERP classique se heurtent à plusieurs limites : une charge importante de tâches manuelles et répétitives (saisie, vérification des stocks, relances), une incapacité à anticiper la demande future faute d'outils d'analyse prédictive, et une gestion de la relation client entièrement manuelle, qui mobilise un temps précieux et retarde les réponses aux sollicitations.

Les solutions d'IA proposées par les grands éditeurs d'ERP ne constituent pas une réponse viable pour ces profils : leurs coûts d'acquisition et d'exploitation sont prohibitifs, leur déploiement exige des compétences techniques rares, et leurs modèles génériques ne s'adaptent pas finement aux données d'une très petite structure.

La problématique de ce projet peut ainsi être formulée de la manière suivante :

> **Comment intégrer, au sein d'un ERP destiné aux micro-entrepreneurs, des modules d'intelligence artificielle capables d'automatiser les processus métier, de prédire les ventes et d'assurer une interaction client intelligente, tout en respectant les contraintes de coût, de simplicité et de personnalisation propres à ce public ?**

## 6. Solution proposée

Pour répondre à cette problématique, nous proposons d'enrichir l'ERP existant de HNCDEV par trois modules intelligents complémentaires, qui transforment le système d'un outil de gestion réactif en une plateforme proactive d'aide à la décision.

**Axe 1 — Automatisation des processus métier avec n8n.** Ce module s'appuie sur la plateforme d'automatisation open source n8n, couplée à un modèle de langage, pour orchestrer des workflows intelligents : identification et classification automatique des produits lors de leur ajout au catalogue (déduction de la catégorie, de la marque et suggestion d'un prix de référence), enchaînement automatique du traitement des commandes (contrôle du stock et déclenchement d'une demande de réapprovisionnement en cas d'insuffisance), et diffusion de notifications intelligentes (alertes de stock faible, retards de paiement, opportunités commerciales) via email, notification ou WhatsApp.

**Axe 2 — Prédiction et recommandation des ventes par Machine Learning.** Ce module exploite l'historique des ventes enregistré dans l'ERP pour entraîner un modèle d'apprentissage automatique fondé sur l'algorithme **XGBoost**, exposé sous forme d'API et consommé par l'ERP. Il fournit trois services : la prévision des ventes futures par produit en tenant compte de la saisonnalité et des tendances, la recommandation de quantités de réapprovisionnement calculées à partir des ventes moyennes et des délais fournisseurs, et la recommandation de produits aux clients selon le principe du filtrage collaboratif (« les clients ayant acheté X achètent également Y »).

**Axe 3 — Assistant conversationnel intelligent connecté à l'ERP.** Ce module met en œuvre un chatbot fondé sur l'approche **RAG (Retrieval-Augmented Generation)**, qui combine un grand modèle de langage avec une recherche dans les données réelles de l'ERP. L'assistant permet aux clients de consulter le catalogue en langage naturel, de passer commande directement au fil de la conversation (avec vérification de la disponibilité, calcul du montant et confirmation), et de suivre l'état d'avancement de leurs commandes. Il constitue ainsi un canal de vente et de service client disponible en permanence, sans intervention humaine.

À l'issue du projet, l'ERP disposera ainsi de workflows automatisés, d'un moteur de prévision des ventes et d'un assistant conversationnel intégré, formant ensemble un ERP intelligent adapté aux contraintes des micro-entrepreneurs tunisiens.

## 7. Méthodologie de travail adoptée : Scrum

La conduite de ce projet exige un cadre méthodologique capable d'absorber la diversité de ses composantes (automatisation, Machine Learning, traitement du langage naturel) et l'évolution naturelle des besoins au fil des expérimentations. Notre choix s'est porté sur la méthode agile **Scrum**, pour les raisons suivantes :

- elle permet de maîtriser la complexité d'un projet multi-modules en le découpant en incréments cohérents ;
- elle favorise un cycle de développement itératif, particulièrement adapté aux modules d'IA qui nécessitent des phases successives d'expérimentation et d'ajustement ;
- elle autorise une réorientation rapide en cas d'évolution des besoins métier ;
- elle garantit la livraison régulière de fonctionnalités exploitables et démontrables.

### 7.1 Principe de Scrum

Scrum structure le projet en cycles courts appelés **sprints**, d'une durée généralement comprise entre deux et quatre semaines. Chaque sprint aboutit à un incrément fonctionnel du produit : un ensemble cohérent de fonctionnalités analysées, développées et testées. En amont de chaque sprint, l'équipe estime la charge et la complexité des éléments à réaliser afin de dimensionner l'engagement du cycle. À l'issue du sprint, une revue permet de présenter les résultats obtenus, de recueillir les retours des parties prenantes et d'identifier les axes d'amélioration pour le cycle suivant [7].

La figure 6 illustre le déroulement du processus Scrum et l'enchaînement de ses différentes étapes.

*(Figure 6 : Processus Scrum [8])*

### 7.2 Les rôles Scrum

Le cadre Scrum définit trois rôles complémentaires :

- **Le Product Owner** : porteur de la vision métier, il définit et priorise les besoins, gère le Product Backlog et veille à l'alignement du produit avec les objectifs de l'entreprise ;
- **Le Scrum Master** : garant de la bonne application de la méthode, il anime les cérémonies (mêlées quotidiennes, planifications, rétrospectives) et lève les obstacles rencontrés par l'équipe ;
- **L'équipe de développement** : elle assume la conception, la réalisation et les tests des incréments du produit.

### 7.3 Les artefacts Scrum

La mise en œuvre de Scrum dans notre projet repose sur deux artefacts essentiels :

- **Le Product Backlog** : liste ordonnée et évolutive de l'ensemble des user stories exprimant les besoins fonctionnels des trois modules d'IA à développer ;
- **Le Sprint Backlog** : sous-ensemble du Product Backlog retenu pour un sprint donné, décomposé en tâches opérationnelles. Chaque sprint vise à produire une version partielle mais fonctionnelle du système.

### 7.4 Les événements Scrum

Outre le sprint lui-même, la méthode s'articule autour des événements suivants :

- **Sprint Planning** : définition de l'objectif du sprint et sélection des éléments du backlog à réaliser ;
- **Daily Scrum** : brève réunion quotidienne (une quinzaine de minutes) permettant de suivre l'avancement, d'identifier les blocages techniques (API de prédiction, workflows n8n, pipeline RAG, etc.) et de coordonner les actions du jour ;
- **Sprint Review** : démonstration des fonctionnalités développées (par exemple le module de prévision ou l'assistant conversationnel) aux parties prenantes ;
- **Sprint Retrospective** : analyse rétrospective du sprint afin de dégager les points forts et les pistes d'amélioration du fonctionnement de l'équipe.

### 7.5 Équipe Scrum

Dans le cadre de ce projet, les rôles Scrum ont été répartis comme suit :

**Tableau 2 : Présentation de l'équipe Scrum**

| Rôle | Personne |
|---|---|
| Product Owner | Mohamed Hwerthi |
| Scrum Master | Mohamed Hwerthi |
| Équipe de développement | [Nom de l'étudiant] |

## Conclusion

Au terme de ce premier chapitre, nous avons posé le cadre général de notre projet : présentation de l'organisme d'accueil, analyse du contexte technologique marqué par l'émergence des ERP intelligents, étude critique des solutions du marché, formulation de la problématique et présentation de la solution proposée, articulée autour de trois modules d'intelligence artificielle. Nous avons également justifié le choix de la méthodologie Scrum pour la conduite du projet. Le chapitre suivant sera consacré à la phase de planification : spécification des besoins, élaboration du backlog, définition de l'architecture du système et présentation de l'environnement de travail.

---

## Références à ajouter à la bibliographie

[1] Site officiel HNCDEV : https://hncdev.com/
[2] SAP. *SAP S/4HANA Cloud & Joule AI Copilot*. https://www.sap.com/products/erp/s4hana.html
[3] Oracle. *Oracle Fusion Cloud ERP — AI in ERP*. https://www.oracle.com/erp/
[4] Microsoft. *Dynamics 365 & Microsoft Copilot*. https://www.microsoft.com/dynamics-365
[5] Odoo. *Odoo — Open Source ERP and CRM*. https://www.odoo.com/
[6] Étude comparative des solutions ERP : https://www.alumio.com/fr/blog/top-10-erp-solutions-in-2025-compared
[7] Schwaber, K., Sutherland, J. *The Scrum Guide*. https://scrumguides.org/
[8] Illustration du cycle Scrum : https://www.scrum.org/resources/what-scrum-module
