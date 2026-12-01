# Pipeline Data Engineering — GA4 E-commerce Analytics

## 1. Présentation du projet

Ce projet consiste à concevoir et implémenter un pipeline de données analytique à partir de l'export public Google Analytics 4 (GA4) disponible dans BigQuery.

L'objectif est de construire une chaîne de traitement reproductible permettant de :

- ingérer les événements GA4 sur une période de 92 jours ;
- conserver les données brutes et leurs champs imbriqués ;
- transformer les événements en modèles analytiques adaptés aux usages métier ;
- calculer et vérifier des KPI e-commerce et d'acquisition ;
- exposer les données dans un dashboard Looker Studio interactif.

Le pipeline utilise Python pour l'orchestration, la configuration, les règles métier et les contrôles, et BigQuery SQL pour les traitements volumineux.

### Périmètre des données

| Élément | Valeur |
|---|---|
| Source | `bigquery-public-data.ga4_obfuscated_sample_ecommerce` |
| Table source | `events_*` |
| Début de période | 2020-11-01 |
| Fin de période | 2021-01-31 |
| Durée | 92 jours |
| Événements dans la table brute | 4 295 584 |
| Sessions | 360 129 |
| Commandes dédupliquées | 4 918 |
| Lignes d'articles | 14 615 |
| Devise des revenus | USD |

## 2. Architecture
![Architecture du pipeline](screenshots/architecture_pipeline.png)


### Technologies utilisées

- Python 3.13
- Google Cloud BigQuery
- SQL
- Google Cloud BigQuery Python Client
- pandas
- python-dotenv
- pytest
- Looker Studio
- Git

## 3. Structure du dépôt

```text
eskimoz-data-engineering/
│
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
│
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── setup_bigquery.py
│   ├── ingest.py
│   ├── transform.py
│   ├── kpis.py
│   ├── business_rules.py
│   │
│   └── sql/
│       ├── fct_sessions.sql
│       ├── fct_orders.sql
│       ├── fct_order_items.sql
│       ├── agg_daily_channel.sql
│       └── agg_products.sql
│
├── tests/
│   ├── test_business_rules.py
│   └── test_ingest.py
│
├── logs/
│   └── ingestion_log.csv
│
├── reports/
│   ├── kpis.csv
│   └── kpis.md
│
└── screenshots/
    ├── overview.png
    ├── acquisition.png
    └── products.png
```

Les fichiers de sauvegarde et scripts exploratoires locaux ne sont pas inclus dans le dépôt final.

## 4. Configuration et installation

### Prérequis

- Python 3.10 ou supérieur.
- Un projet Google Cloud.
- Google Cloud SDK installé.
- Accès à BigQuery.
- Une authentification Google Cloud configurée.

### 4.1. Cloner le projet

```bash
git clone https://github.com/Diane-Fadwa/eskimoz-data-engineering.git
cd eskimoz-data-engineering
```

### 4.2. Créer l'environnement virtuel

```bash
python -m venv .venv
source .venv/bin/activate
```

### 4.3. Installer les dépendances

```bash
pip install -r requirements.txt
```

### 4.4. Configurer les variables d'environnement

Créer le fichier `.env` à partir du modèle :

```bash
cp .env.example .env
```

Configuration :

```dotenv
# Google Cloud
GCP_PROJECT_ID=your-gcp-project-id
BQ_LOCATION=US

# BigQuery datasets
BQ_RAW_DATASET=raw
BQ_MARTS_DATASET=marts

# Source GA4
BQ_SOURCE_PROJECT=bigquery-public-data
BQ_SOURCE_DATASET=ga4_obfuscated_sample_ecommerce
BQ_SOURCE_TABLE_PREFIX=events_

# Logging
LOG_LEVEL=INFO
```

Remplacer `your-gcp-project-id` par l'identifiant du projet Google Cloud utilisé.

Les identifiants et variables sensibles ne sont pas versionnés.

### 4.5. Authentification Google Cloud

```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project your-gcp-project-id
```

Le compte utilisé doit disposer des autorisations nécessaires pour créer des datasets, exécuter des requêtes et gérer les tables BigQuery.

### 4.6. Initialiser les datasets

```bash
python -m src.setup_bigquery
```

Cette commande crée les datasets `raw` et `marts` dans la localisation configurée.

## 5. Exécution du pipeline

Le traitement principal se déroule en trois commandes.

### Étape 1 — Ingestion

```bash
python -m src.ingest \
  --start-date 2020-11-01 \
  --end-date 2021-01-31
```

Pour forcer le rechargement des journées déjà présentes dans le staging :

```bash
python -m src.ingest \
  --start-date 2020-11-01 \
  --end-date 2021-01-31 \
  --refresh-existing
```

Le processus :

- génère la liste des dates à traiter ;
- identifie la table source GA4 correspondant à chaque journée ;
- crée une table de staging quotidienne ;
- enregistre le nombre de lignes et les octets facturés ;
- consolide les tables de staging dans la table brute finale.

La table brute est :

`raw.ga4_events`

Elle conserve les champs d'origine de GA4, y compris les structures imbriquées.

**Partitionnement et clustering :**

- Partitionnement : `ingestion_date`.
- Clustering : `event_name`, `user_pseudo_id`.

Dans l'implémentation actuelle, la consolidation utilise `CURRENT_DATE()` pour renseigner `ingestion_date` sur toutes les lignes. Les données se retrouvent donc dans une seule partition.

Le partitionnement est configuré, mais ne permet pas encore un véritable découpage quotidien ni un bénéfice significatif de partition pruning.

L'utilisation d'une date d'ingestion distincte de la date de l'événement permet de distinguer la logique d'arrivée des données de leur date métier. Une évolution possible consisterait à conserver une date d'ingestion propre à chaque journée chargée.

### Étape 2 — Transformations analytiques

```bash
python -m src.transform
```

Cette commande exécute les transformations SQL dans BigQuery et construit les tables analytiques.

Ordre d'exécution :

1. `fct_sessions`
2. `fct_orders`
3. `fct_order_items`
4. `agg_daily_channel`
5. `agg_products`

Les contrôles de qualité sont exécutés à la fin. Si un contrôle bloquant échoue, une exception est levée et l'exécution est signalée comme échouée.

### Étape 3 — Calcul des KPI

```bash
python -m src.kpis
```

Cette commande calcule les indicateurs analytiques et génère les rapports :

- `reports/kpis.md`
- `reports/kpis.csv`

Les calculs sont réalisés à partir des tables analytiques BigQuery, avec des règles métier et fonctions Python réutilisables.

## 6. Modèle de données

Le modèle distingue les faits au niveau session, commande et article, puis les agrégats destinés à l'analyse.

### 6.1. `raw.ga4_events`

**Grain :** un événement GA4 par ligne.

Cette table conserve les données sources, notamment :

- `event_date`
- `event_timestamp`
- `event_name`
- `user_pseudo_id`
- `event_params`
- `items`
- les informations de device et de géographie ;
- les informations de trafic disponibles dans l'export.

Les champs imbriqués sont conservés afin de ne pas perdre d'information pendant l'ingestion.

### 6.2. `fct_sessions`

**Grain :** une ligne par utilisateur et session.

**Clé logique :** `user_pseudo_id` + `ga_session_id`.

Principaux attributs :

- date de session ;
- source, medium et campagne ;
- canal d'acquisition ;
- catégorie d'appareil ;
- pays ;
- session engagée ;
- durée d'engagement ;
- nombre de pages vues ;
- nombre de commandes ;
- revenu.

Cette table constitue la base d'analyse de l'acquisition et du comportement des sessions.

### 6.3. `fct_orders`

**Grain :** une ligne par commande.

La clé de commande repose sur l'identifiant utilisateur et le `transaction_id`.

Les événements `purchase` sont dédupliqués pour éviter de compter plusieurs fois une même commande.

La table conserve notamment :

- la clé de commande ;
- la clé de session ;
- la date ;
- le revenu de commande ;
- les indicateurs de doublons et de conflits de revenus.

### 6.4. `fct_order_items`

**Grain :** une ligne par article dans une commande.

**Clé logique :** `order_key` + `item_position`.

Attributs :

- identifiant de commande ;
- position de l'article ;
- identifiant et nom du produit ;
- catégorie ;
- quantité ;
- prix unitaire ;
- revenu de la ligne.

Cette table permet les analyses détaillées au niveau produit.

### 6.5. `agg_daily_channel`

**Grain :** une ligne par date, canal et catégorie d'appareil.

Indicateurs :

- sessions ;
- sessions engagées ;
- utilisateurs distincts journaliers ;
- commandes ;
- revenu ;
- pages vues ;
- temps d'engagement.

Cette table est utilisée pour les analyses quotidiennes et la page Acquisition.

**Attention :** les utilisateurs distincts journaliers ne sont pas additifs. La somme des utilisateurs de chaque jour ne correspond pas au nombre d'utilisateurs uniques sur une période complète.

### 6.6. `agg_products`

**Grain :** une ligne par produit et catégorie selon la clé d'agrégation définie dans la requête SQL.

Indicateurs :

- quantité totale vendue ;
- revenu total ;
- prix unitaire moyen simple ;
- prix unitaire moyen pondéré par la quantité ;
- quantité moyenne par commande ;
- nombre de commandes.

### 6.7. Vues complémentaires pour Looker Studio

Deux vues supplémentaires sont utilisées.

**`vw_daily_channel_trends`**

Cette vue fournit un calendrier quotidien complet par canal et appareil, avec les indicateurs de tendance et les métriques glissantes sur sept jours.

Elle expose notamment :

- les sessions et commandes quotidiennes ;
- les sommes glissantes des commandes et sessions sur sept jours ;
- le taux de conversion glissant calculé comme le ratio des sommes ;
- la moyenne mobile des sessions.

**`vw_products_by_channel`**

Cette vue relie les articles aux commandes et aux sessions afin d'exposer les dimensions nécessaires aux filtres Looker Studio :

- date de commande ;
- canal ;
- appareil ;
- produit ;
- catégorie ;
- quantité ;
- revenu ;
- clé de commande.

Elle permet de filtrer les analyses produits par période, canal et appareil.

Les tables de faits restent disponibles pour les analyses détaillées. Les sources destinées au dashboard sont les agrégats et vues adaptés à chaque page.

### 6.8. Volumétrie des tables

Les volumes ci-dessous ont été vérifiés dans BigQuery après l'exécution du pipeline.

| Table | Nombre de lignes |
|---|---:|
| `raw.ga4_events` | 4 295 584 |
| `fct_sessions` | 360 129 |
| `fct_orders` | 4 918 |
| `fct_order_items` | 14 615 |
| `agg_daily_channel` | 1 893 |
| `agg_products` | 965 |
| `vw_products_by_channel` | 14 615 |

Le nombre de lignes de `vw_daily_channel_trends` dépend des combinaisons date, canal et appareil produites par la vue.

## 7. Règles métier

Les règles métier sont centralisées dans `src/business_rules.py` afin d'améliorer leur lisibilité, leur réutilisation et leur testabilité.

### 7.1. Classification des canaux

La fonction `classify_channel(source, medium)` applique des règles explicites.

| Condition | Canal |
|---|---|
| Source ou medium Google obfuscated (`<other>`) | Google Obfuscated |
| Source ou medium supprimé (`(data deleted)`) | Unknown |
| Direct / none | Direct |
| Organic / organic search | Organic Search |
| CPC / PPC / paid search | Paid Search |
| Email / E-mail | Email |
| Affiliate | Affiliate |
| Display / banner / CPM | Display |
| Réseaux sociaux reconnus | Social |
| Referral | Referral |
| Source non vide sans règle spécifique | Other |
| Informations absentes | Unknown |

Les règles sont également traduites en expression SQL par `channel_case_sql()` pour conserver une logique cohérente entre Python et BigQuery.

### 7.2. Déduplication des commandes

Les commandes sont identifiées à l'aide d'une clé stable construite à partir de `user_pseudo_id` et `transaction_id`.

Les événements d'achat multiples pour une même commande sont dédupliqués. Les éventuels conflits de revenu entre événements sont signalés.

### 7.3. Self-referrals

Les domaines internes suivants sont identifiés comme self-referrals :

- `shop.googlemerchandisestore.com`
- `googlemerchandisestore.com`

Ils ne doivent pas être interprétés comme une nouvelle acquisition externe.

Le traitement distingue :

- les commandes dans des sessions contenant un self-referral ;
- les commandes avec une source externe antérieure dans la même session ;
- les commandes réattribuées à une dernière source externe connue dans l'historique de l'utilisateur ;
- les commandes sans source externe antérieure connue.

La réattribution historique est une analyse de l'attribution précédente disponible dans les données, et non une modification silencieuse de l'événement GA4 d'origine.

## 8. Contrôles de qualité des données

La fonction `validate_marts()` vérifie la cohérence des tables après les transformations.

### Contrôles sur les clés

- Absence de clés de session nulles.
- Unicité de `session_key`.
- Absence de clés de commande nulles.
- Unicité de `order_key`.
- Absence de clés de session manquantes dans les commandes.
- Unicité des clés d'articles.
- Unicité des clés d'agrégation journalière.
- Unicité des clés d'agrégation produit.

### Contrôles de cohérence

Les contrôles vérifient notamment :

- l'égalité entre les sessions de `fct_sessions` et `agg_daily_channel` ;
- l'égalité des sessions engagées ;
- l'égalité des commandes ;
- l'égalité des pages vues ;
- l'égalité du temps d'engagement ;
- l'égalité des revenus entre sessions et agrégats journaliers ;
- l'égalité du nombre de commandes entre sessions et commandes ;
- la cohérence des quantités entre articles et agrégats produits ;
- la cohérence des revenus entre articles et agrégats produits.

### Réconciliation des revenus

Les revenus des sessions, des commandes et de l'agrégat journalier doivent correspondre à une tolérance de 0,01 USD.

Les revenus des articles et des produits sont également comparés séparément.

| Indicateur | Revenu |
|---|---:|
| Revenu des sessions | 340 145 USD |
| Revenu des commandes | 340 145 USD |
| Revenu des articles | 340 100 USD |
| Écart commandes / articles | 45 USD |

L'écart de 45 USD est signalé comme avertissement et n'est pas corrigé artificiellement.

Il est important de distinguer le revenu au niveau commande du revenu reconstruit à partir des lignes d'articles. Une différence peut provenir de la sémantique ou de la qualité des champs sources ; elle nécessite une investigation métier avant toute correction.

Les doublons d'événements d'achat et les conflits de revenus sont également affichés dans le résumé des validations.

## 9. Résultats analytiques et KPI

Les résultats sont disponibles dans `reports/kpis.md` et `reports/kpis.csv`.

### 9.1. Conversion

**Définition :**

Taux de conversion = Nombre de commandes / Nombre de sessions

| Période | Sessions | Commandes | Conversion |
|---|---:|---:|---:|
| Novembre 2020 | 108 401 | 1 711 | 1,58 % |
| Décembre 2020 | 133 351 | 2 312 | 1,73 % |
| Janvier 2021 | 118 377 | 895 | 0,76 % |
| Global | 360 129 | 4 918 | 1,37 % |

La moyenne arithmétique des taux de conversion par canal est de 1,85 %, différente du taux global de 1,37 %.

Le taux global est calculé à partir du total des commandes divisé par le total des sessions. La moyenne des taux par canal donne le même poids à chaque canal, quel que soit son volume.

### 9.2. Panier moyen

**Définition :**

AOV = Revenu total / Nombre de commandes

- AOV global : 69,16 USD.
- Moyenne arithmétique des AOV par canal : 64,98 USD.

L'AOV global est pondéré par le nombre de commandes, tandis que la moyenne des AOV par canal donne le même poids à chaque canal.

### 9.3. Prix unitaire des produits

Deux mesures sont comparées :

- Moyenne simple des prix unitaires.
- Moyenne pondérée par les quantités vendues.

La moyenne pondérée est calculée ainsi :

Prix moyen pondéré = Revenu total / Quantité totale

Exemple : pour la catégorie Bags, le prix moyen simple est de 28,07 USD et le prix moyen pondéré est de 22,38 USD.

La différence montre l'importance de tenir compte des quantités vendues dans les analyses de prix.

### 9.4. Engagement

Quatre mesures sont calculées :

| Indicateur | Résultat |
|---|---:|
| Engagement moyen par session | 70,35 s |
| Engagement médian par session | 8,23 s |
| Engagement total moyen par utilisateur | 93,77 s |
| Moyenne des engagements moyens par utilisateur | 56,75 s |

La médiane est utile pour limiter l'influence des sessions exceptionnellement longues.

La moyenne par utilisateur permet de comparer les utilisateurs sans laisser les utilisateurs ayant beaucoup de sessions dominer la mesure.

### 9.5. Conversion glissante sur sept jours

Deux méthodes sont comparées :

**Ratio des sommes glissantes :**

`SUM(commandes sur 7 jours) / SUM(sessions sur 7 jours)`

**Moyenne arithmétique des taux de conversion journaliers.**

L'écart maximal observé est de 0,13 point de pourcentage, le 21 décembre 2020.

Le ratio des sommes est généralement plus représentatif du taux global sur la période, car il tient compte du volume de sessions quotidien.

### 9.6. Self-referrals

| Indicateur | Résultat |
|---|---:|
| Commandes totales | 4 918 |
| Commandes dans des sessions avec self-referral | 3 131 |
| Part des commandes concernées | 63,66 % |
| Commandes avec source externe antérieure dans la même session | 1 419 |
| Commandes réattribuées selon la dernière source historique externe | 2 419 |
| Commandes sans source externe historique connue | 712 |
| Part sans source externe historique connue parmi les commandes concernées | 22,74 % |

Les 2 419 commandes réattribuées et les 712 commandes sans source externe historique connue constituent les deux groupes de la population de 3 131 commandes.

Les 1 419 commandes avec une source externe antérieure dans la même session correspondent à une mesure distincte et ne doivent pas être additionnées aux 2 419 commandes réattribuées.

### 9.7. Réconciliation par dimensions

Le rapport inclut également une réconciliation des commandes et des revenus par :

- canal d'acquisition ;
- catégorie d'appareil ;
- pays.

Le total réconcilié est de 4 918 commandes et 340 145 USD de revenu.

## 10. Dashboard Looker Studio

Le dashboard comporte trois pages.

### 10.1. Overview

**Objectif :** donner une vue synthétique de la performance e-commerce.

Contenu :

- sessions ;
- commandes ;
- revenus ;
- taux de conversion ;
- panier moyen ;
- évolution quotidienne des sessions ;
- évolution du taux de conversion ;
- taux de conversion glissant sur sept jours.

Filtres :

- période ;
- canal ;
- appareil.

La période par défaut couvre les 92 jours de l'étude.

![Overview](screenshots/overview.png)

### 10.2. Acquisition

**Objectif :** comparer la performance des canaux d'acquisition.

Tableau par canal :

- sessions ;
- part des sessions ;
- commandes ;
- taux de conversion ;
- panier moyen ;
- revenu par session.

La page comprend également une répartition par catégorie d'appareil et une mise en forme conditionnelle du taux de conversion.

Formules utilisées :

```text
Conversion = SUM(orders) / SUM(sessions)

AOV = SUM(revenue_usd) / SUM(orders)

Revenue per session = SUM(revenue_usd) / SUM(sessions)
```

Ces ratios sont calculés à partir des sommes des numérateurs et dénominateurs afin de rester cohérents lors des regroupements et filtrages.

![Acquisition](screenshots/acquisition.png)

### 10.3. Products

**Objectif :** analyser les produits et catégories générant le plus de revenus.

Contenu :

- Top 10 produits par revenu ;
- Top 10 catégories par revenu ;
- prix moyen pondéré ;
- quantité moyenne par commande.

Formules :

```text
Prix moyen pondéré =
SUM(total_revenue_usd) / SUM(total_quantity)

Quantité moyenne par commande =
SUM(total_quantity) / COUNT_DISTINCT(order_key)
```

La vue `vw_products_by_channel` permet de conserver les filtres de date, de canal et d'appareil.

**Attention :** cette vue est au grain commande-produit. Il ne faut pas additionner `orders_count` sur les lignes produits, car une commande contenant plusieurs produits apparaîtrait plusieurs fois.

![Products](screenshots/products.png)

### Accès au dashboard

[Consulter le dashboard Looker Studio](https://datastudio.google.com/reporting/6652e640-7ca6-4830-86f7-b733a863dd81)

Le dashboard interactif comporte trois pages :

- **Overview** : vue globale des KPI et évolution quotidienne.
- **Acquisition** : performances par canal et par appareil.
- **Products** : analyse des produits et catégories.

## 11. Choix techniques : Python et BigQuery SQL

Le dataset contient plus de 4,2 millions d'événements, avec des champs imbriqués.

Le traitement des données volumineuses est effectué directement dans BigQuery afin de :

- limiter les transferts de données vers l'environnement Python ;
- exploiter le moteur SQL distribué ;
- traiter les structures imbriquées au plus près des données ;
- bénéficier du clustering et, lorsque le schéma de partitionnement le permet, du partition pruning ;
- faciliter la reproductibilité des transformations.

Python est utilisé pour :

- orchestrer les différentes étapes ;
- gérer les paramètres et la configuration ;
- appliquer les règles métier réutilisables ;
- lancer les requêtes BigQuery ;
- effectuer les contrôles ;
- calculer et exporter les KPI ;
- exécuter les tests automatisés.

Cette séparation permet de garder les traitements volumineux dans le moteur analytique et de conserver une logique métier lisible et testable dans Python.

## 12. Reprise sur erreur et stratégie de rechargement

L'ingestion utilise des tables de staging quotidiennes.

La création ou le remplacement d'une table de staging repose sur :

`CREATE OR REPLACE TABLE`

La consolidation reconstruit la table brute finale à partir des tables de staging existantes.

Sans `--refresh-existing`, le script ignore une journée lorsque sa table de staging existe déjà. Avec cette option, les journées existantes sont rechargées.

### Limite connue de l'implémentation

La vérification actuelle repose sur l'existence de la table de staging et ne vérifie pas systématiquement son contenu avant de la considérer comme déjà traitée.

Une table existante après une tentative interrompue peut donc conduire à un statut `SKIPPED`, même si son état doit encore être vérifié.

Cette limite a été observée lors du traitement du 1er novembre 2020 :

- une première tentative a été journalisée `FAILED` ;
- deux tentatives ultérieures ont été journalisées `SKIPPED` ;
- la table de staging contenait finalement 31 272 lignes ;
- la table brute finale contient bien les 31 272 événements de cette journée.

La complétude finale a été vérifiée directement dans BigQuery.

Le comportement actuel est conservé dans cette version du projet.

### Comparaison des stratégies SQL

| Opération | Comportement | Précaution |
|---|---|---|
| `CREATE OR REPLACE TABLE` | Reconstruit une table ou remplace son contenu | Rejouer le périmètre complet prévu |
| `INSERT` | Ajoute des lignes | Risque de doublons sans contrôle |
| `MERGE` | Met à jour ou insère selon une clé | Nécessite une clé stable et une source dédupliquée |

En production, une stratégie `MERGE` avec une clé métier stable peut être préférable pour mettre à jour les périodes corrigées sans reconstruire systématiquement l'ensemble de la table.

Le choix doit également tenir compte des fonctionnalités disponibles dans l'environnement BigQuery utilisé.

## 13. BigQuery Sandbox : contraintes et contournements

Le développement a été réalisé avec BigQuery Sandbox, sans compte de facturation associé.

La Sandbox présente plusieurs contraintes importantes :

- stockage limité à 10 GiB ;
- expiration automatique des tables, vues et partitions après 60 jours ;
- limite de traitement des requêtes de 1 TiB par mois ;
- absence de prise en charge de certaines fonctionnalités, notamment les opérations DML telles que `MERGE`, `UPDATE` et `DELETE` ;
- absence de certaines fonctionnalités avancées de BigQuery.

Documentation officielle : https://cloud.google.com/bigquery/docs/sandbox

### Problème des 60 jours

Le jeu de données couvre 92 jours, alors que les ressources de la Sandbox expirent automatiquement après 60 jours.

Cette contrainte concerne la durée de conservation des ressources BigQuery et non le nombre de jours historiques que l'on peut interroger dans la source publique.

Pour ce projet :

- l'extraction a été organisée en tables de staging quotidiennes ;
- les tables ont été consolidées dans une table brute finale ;
- la table brute utilise `ingestion_date` comme partition, et non `event_date` ;
- les paramètres d'expiration par défaut du dataset ont été désactivés lorsque cela était possible.

**Limite importante :** le partitionnement actuel affecte `CURRENT_DATE()` à toutes les lignes lors de la consolidation. Il ne crée donc pas de partitions quotidiennes correspondant aux dates d'ingestion.

Par ailleurs, ce contournement ne supprime pas la limite de rétention de 60 jours imposée par la Sandbox. Il ne garantit donc pas une conservation permanente des tables et vues. Les données et ressources doivent être recréées ou rechargées après leur expiration.

En environnement de production avec facturation activée, les politiques d'expiration peuvent être configurées selon les besoins de conservation.

### Autres limites

La Sandbox ne permettant pas toutes les fonctionnalités de BigQuery, les choix de ce projet ne représentent pas nécessairement l'architecture de production définitive.

Une migration vers un projet avec facturation activée permettrait notamment :

- d'utiliser `MERGE` pour les mises à jour incrémentales ;
- de définir des politiques de rétention adaptées ;
- de bénéficier des fonctionnalités BigQuery non disponibles dans la Sandbox ;
- de gérer les quotas et budgets de production.

## 14. Gestion des corrections tardives GA4

Les exports GA4 peuvent être corrigés ou complétés après leur première publication, notamment sur les journées récentes.

Une stratégie de production devrait recharger régulièrement une fenêtre glissante de plusieurs jours, par exemple les trois derniers jours, avec une marge adaptée aux délais de correction observés.

Le processus recommandé serait :

1. identifier les journées susceptibles d'avoir été corrigées ;
2. recharger ces journées depuis la source ;
3. remplacer ou mettre à jour les données correspondantes ;
4. reconstruire les modèles analytiques impactés ;
5. relancer les contrôles de qualité ;
6. publier les agrégats actualisés.

La fenêtre exacte doit être ajustée à la fraîcheur réelle des données et aux garanties de disponibilité de la source.

## 15. Stratégie de partitionnement et de performance

Le partitionnement est utile lorsque les requêtes filtrent fréquemment les données par date et que le volume justifie la réduction des données scannées.

La table brute est configurée avec un partitionnement sur `ingestion_date`. Cependant, l'affectation de `CURRENT_DATE()` à toutes les lignes lors de la consolidation signifie que les données sont actuellement regroupées dans une seule partition. Le bénéfice du partitionnement n'est donc pas pleinement exploité.

Pour `fct_sessions`, un partitionnement par `session_date` pourrait devenir pertinent si :

- le volume de données augmente ;
- les analyses utilisent fréquemment des filtres de période ;
- le volume de données scanné devient significatif ;
- les mesures de performance démontrent un bénéfice.

Le partitionnement ne doit pas être appliqué automatiquement à toutes les tables. Pour une petite table, son bénéfice peut être limité.

Les optimisations complémentaires comprennent :

- clustering sur les dimensions fréquemment filtrées ;
- sélection explicite des colonnes ;
- filtrage sur les partitions lorsqu'elles sont pertinentes ;
- pré-agrégation des métriques utilisées dans Looker Studio ;
- limitation des jointures coûteuses ;
- utilisation des ratios calculés à partir des sommes.

## 16. Passage à l'échelle : 50 Go par mois et 300 clients

Pour une plateforme destinée à 50 consultants et 300 clients, l'architecture devrait isoler les données et les droits d'accès.

### Organisation des données

Une approche possible consiste à utiliser :

- un projet Google Cloud par environnement ;
- des datasets séparés par client ou groupe de clients selon les exigences d'isolation ;
- des vues autorisées pour exposer uniquement les données nécessaires ;
- des comptes de service avec privilèges minimaux ;
- des règles IAM adaptées aux consultants et aux applications.

L'objectif est d'éviter qu'un consultant ou un client puisse accéder aux données d'un autre client.

### Pré-agrégation

Les tables journalières et produits peuvent être pré-agrégées pour les usages courants.

Les consultants peuvent accéder :

- aux KPI globaux ;
- aux tendances quotidiennes ;
- aux performances par canal ;
- aux analyses par appareil ;
- aux analyses produits.

Les données détaillées peuvent être interrogées à la demande pour les besoins d'investigation.

Cette approche réduit les scans inutiles et améliore les temps de réponse du dashboard.

### Ordonnancement en production

Pour un pipeline quotidien de cette nature, une architecture possible est :

![Architecture cloud cible](screenshots/architecture_cloud.png)

Cloud Scheduler déclenche le traitement quotidien. Cloud Run Job exécute le code Python dans un environnement conteneurisé. BigQuery effectue les traitements analytiques.

Pour des workflows plus complexes nécessitant des dépendances, des reprises, une supervision avancée et plusieurs pipelines, une solution d'orchestration telle qu'Apache Airflow ou Cloud Composer peut être envisagée.

## 17. Estimation indicative des coûts BigQuery

Hypothèse : 50 Go de nouvelles données par mois, stockage logique actif, traitement à la demande, région US.

Les prix ci-dessous sont des ordres de grandeur en USD et doivent être revérifiés selon la région et la grille tarifaire au moment du déploiement.

### Stockage

Le stockage logique actif BigQuery est facturé selon le volume conservé. Les 10 premiers GiB mensuels bénéficient du niveau gratuit.

À titre indicatif, avec un tarif de l'ordre de 0,02 à 0,023 USD par GiB et par mois :

- 50 GiB conservés : environ 0,80 à 0,92 USD par mois après les 10 GiB gratuits ;
- 600 GiB conservés après douze mois : environ 12 à 14 USD par mois après la franchise, si le volume logique est proche de ces hypothèses.

Le coût réel dépend du volume logique effectivement stocké, des tables intermédiaires, des agrégats, des modifications et de la durée de rétention.

### Requêtes

En tarification à la demande, le premier 1 TiB de données traitées par mois est gratuit. Au-delà, le tarif de référence affiché pour plusieurs régions est de 6,25 USD par TiB scanné.

Exemples indicatifs hors franchise :

- 2 TiB scannés : environ 6,25 USD ;
- 5 TiB scannés : environ 25 USD ;
- 10 TiB scannés : environ 56,25 USD.

L'ingestion par chargement batch dans BigQuery est généralement gratuite côté traitement du chargement, mais le stockage et les requêtes restent soumis à tarification.

### Estimation globale

Pour 50 Go de données entrantes par mois, une utilisation modérée avec des requêtes optimisées et des agrégats pré-calculés peut conserver des coûts BigQuery faibles.

Le coût total dépend toutefois :

- du nombre de requêtes ;
- du volume scanné par requête ;
- de la rétention ;
- du nombre de clients ;
- des dashboards et rafraîchissements ;
- des services d'orchestration ;
- des éventuels transferts réseau.

Cette estimation n'inclut pas Cloud Run, Cloud Scheduler, Cloud Composer, Looker Studio Pro, les transferts réseau ni les autres services Google Cloud.

Il est recommandé de mettre en place des budgets, alertes de facturation, quotas et labels pour suivre les coûts par environnement et par client.

Tarification officielle : https://cloud.google.com/bigquery/pricing

## 18. Tests automatisés

Les tests sont exécutés avec pytest.

Commande :

```bash
pytest -v
```

Résultat observé :

```text
24 passed in 0.85s
```

Couverture fonctionnelle :

**Règles métier**

- extraction des paramètres GA4 ;
- gestion des valeurs numériques et des valeurs nulles ;
- construction des clés de commande ;
- détection des self-referrals ;
- classification des canaux ;
- priorité des règles Social ;
- calcul des moyennes ;
- moyenne pondérée ;
- validation des poids et des longueurs.

**Ingestion**

- génération d'une date ;
- génération d'une période ;
- génération de la période complète ;
- rejet d'une plage de dates invalide.

Les tests automatisés ne nécessitent pas de connexion à BigQuery.

## 19. Journalisation et observabilité

Le journal d'ingestion est conservé dans :

`logs/ingestion_log.csv`

Colonnes :

| Colonne | Description |
|---|---|
| `event_date` | Date source traitée |
| `status` | Statut de l'opération |
| `rows_loaded` | Nombre de lignes chargées |
| `bytes_billed` | Octets facturés pour le traitement |

Statuts utilisés :

- `LOADED` : journée chargée ;
- `REFRESHED` : journée rechargée ;
- `SKIPPED` : table de staging déjà présente ;
- `FAILED` : échec du traitement.

Le journal conserve l'historique des tentatives. Il peut donc contenir plusieurs entrées pour une même date.

Le nombre total de lignes du journal ne doit pas être interprété comme le nombre de lignes présentes dans la table finale. La complétude doit être contrôlée directement dans BigQuery.

## 20. Sécurité et gestion des secrets

Le fichier `.gitignore` exclut notamment :

- `.env` et les fichiers de configuration locaux ;
- les identifiants Google Cloud ;
- les fichiers de service account ;
- l'environnement virtuel Python ;
- les fichiers de cache ;
- les scripts de sauvegarde et exploratoires.

Seul `.env.example` est destiné à être versionné.

Aucun identifiant ou secret ne doit être ajouté au dépôt Git.

En production, il est recommandé d'utiliser Secret Manager et des comptes de service dédiés avec des autorisations minimales.

## 21. Questions de conception

### Calcul des utilisateurs sur une période

Les utilisateurs uniques d'une journée ne peuvent pas être additionnés directement pour obtenir le nombre d'utilisateurs uniques sur plusieurs jours, car un même utilisateur peut visiter le site à plusieurs dates. L'addition des utilisateurs quotidiens entraînerait donc un double comptage.

Pour calculer les utilisateurs uniques d'un mois, il faut effectuer un `COUNT(DISTINCT user_pseudo_id)` sur l'ensemble des événements ou sessions de la période mensuelle, et non additionner les utilisateurs uniques de chaque journée.

Par exemple, si 1 000 utilisateurs uniques sont comptabilisés le lundi et 1 000 le mardi, cela ne signifie pas que 2 000 utilisateurs uniques ont visité le site sur ces deux jours : certains utilisateurs peuvent être présents les deux jours.

Le calcul doit donc être effectué au niveau de la période demandée, en dédupliquant les identifiants utilisateurs sur l'ensemble de cette période.

### Stratégie de partitionnement

Le partitionnement par date n'est pas systématiquement pertinent pour les petites tables. Pour une table de sessions de quelques dizaines de Mo, le partitionnement apporte généralement peu de bénéfices, car le volume de données à lire reste faible.

À titre indicatif, le partitionnement devient davantage intéressant lorsque les tables atteignent plusieurs Go, notamment autour de 1 Go et au-delà, lorsque les requêtes filtrent régulièrement les données par date. Ce seuil n'est pas une règle absolue : il dépend du volume de données, des requêtes exécutées, de leur fréquence et des coûts de lecture.

Dans BigQuery, le partitionnement par date permet de limiter les données scannées lorsque les requêtes filtrent sur la colonne de partition. Il peut ainsi réduire les coûts de requête et améliorer les performances.

Le choix du partitionnement doit donc être basé sur les volumes de données, les patterns de requêtes et les bytes processed observés, plutôt que sur un seuil fixe.

Pour la table de sessions du projet, dont le volume reste limité, le partitionnement par date n'est pas indispensable à ce stade. Il pourra être envisagé lorsque le volume et les usages analytiques le justifieront.


## 22. Améliorations envisageables

Plusieurs évolutions permettraient de renforcer la solution en production :

- fiabiliser la détection des tables de staging en contrôlant leur contenu et leur état ;
- implémenter une stratégie `MERGE` pour les rechargements incrémentaux ;
- gérer les corrections tardives GA4 avec une fenêtre de reprocessing ;
- ajouter des tests d'intégration BigQuery ;
- ajouter un suivi des durées d'exécution et des coûts par étape ;
- mettre en place des alertes en cas d'échec ;
- ajouter une CI/CD avec linting, tests et validation des requêtes ;
- gérer les environnements développement, test et production ;
- renforcer l'isolation des données dans un contexte multi-clients ;
- optimiser les modèles et les vues selon les usages réels de Looker Studio ;
- faire évoluer le partitionnement de la table brute pour obtenir un véritable découpage quotidien.

## 23. Livrables

- Code Python d'ingestion et de transformation.
- Requêtes SQL de modélisation.
- Règles métier de classification et d'attribution.
- Contrôles de qualité.
- Tests automatisés.
- Journal d'ingestion.
- Rapport KPI Markdown et CSV.
- Dashboard Looker Studio.
- Captures d'écran des trois pages du dashboard.

**Temps consacré au projet :** Environ 2 jours.

Projet réalisé dans le cadre d'un exercice technique Data Engineering — GA4 E-commerce Analytics.

---

**Dépôt GitHub :** https://github.com/Diane-Fadwa/eskimoz-data-engineering

**Dashboard Looker Studio :** https://datastudio.google.com/reporting/6652e640-7ca6-4830-86f7-b733a863dd81