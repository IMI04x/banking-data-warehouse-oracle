# Data Warehouse Bancaire sur Oracle DB (Dataset Berka PKDD'99)

Création et mise en œuvre complète d'un entrepôt de données bancaire sous **Oracle Database** à partir du jeu de données financier tchèque **Berka (PKDD'99)**, entièrement nettoyé, francisé et modernisé (+25 ans : période 2018–2023).

---

## Architecture du Projet

```text
banking-data-warehouse-oracle/
├── data/
│   ├── raw/                  # CSV bruts Berka (ignorés par git)
│   └── cleaned/              # CSV nettoyés et francisés (ignorés par git)
├── sql/
│   ├── 01_setup_user.sql     # Création idempotente du schéma DW_BANQUE
│   ├── 02_staging_tables.sql # Tables de staging (STG_*)
│   ├── 03_dw_schema.sql      # Modèle en Constellation (DIM_* & FAIT_* + Index Bitmap)
│   ├── 04_etl_load.sql       # Chargement SQL STG_ -> DIM_ & FAIT_
│   └── 05_olap_queries.sql   # Requêtes OLAP (ROLLUP, CUBE, RANK() OVER)
├── scripts/
│   ├── clean_data.py         # Nettoyage, francisation et modernisation des dates
│   ├── load_oracle.py        # Exécution SQL + chargement en masse (oracledb thin)
│   └── run_olap.py           # Export CSV des requêtes OLAP + graphiques PNG
├── output/                   # Résultats OLAP (CSV) et graphiques de synthèse (PNG)
├── requirements.txt
├── .gitignore
└── README.md
```

---

## Modèle Dimensionnel — Schéma en Constellation (Galaxy Schema)

L'entrepôt repose sur **2 tables de faits** partageant **4 dimensions conformes** et **2 dimensions spécifiques**, avec clés primaires, clés étrangères et **index Bitmap** (`CREATE BITMAP INDEX`) sur l'ensemble des clés étrangères des faits :

- **Dimensions conformes** :
  - `DIM_TEMPS` (`ID_Temps`, `Date_Complete`, `Annee`, `Trimestre`, `Mois`, `Nom_Mois`, `Jour`, `Jour_Semaine`, `Est_Weekend`)
  - `DIM_CLIENT` (`ID_Client`, `Date_Naissance`, `Sexe`, `Tranche_Age`, `ID_Agence`)
  - `DIM_AGENCE` (`ID_Agence`, `Nom_Agence`, `Region`, `Nb_Habitants`, `Salaire_Moyen`, `Taux_Chomage`)
  - `DIM_COMPTE` (`ID_Compte`, `ID_Agence`, `Frequence_Releve`, `Date_Ouverture`, `Possede_Carte`, `Type_Carte`)
- **Dimensions dédiées** :
  - `DIM_TYPE_TRANSACTION` (`ID_Type_Trans`, `Type_Transaction`, `Operation`, `Categorie_Motif`)
  - `DIM_TYPE_CREDIT` (`ID_Type_Credit`, `Duree_Mois`, `Categorie_Duree`, `Tranche_Montant`)
- **Tables de faits** :
  - `FAIT_TRANSACTIONS` (`ID_Transaction`, `ID_Temps`, `ID_Client`, `ID_Compte`, `ID_Agence`, `ID_Type_Trans`, `Montant`, `Solde_Apres`)
  - `FAIT_CREDITS` (`ID_Credit`, `ID_Temps`, `ID_Client`, `ID_Compte`, `ID_Agence`, `ID_Type_Credit`, `Montant_Accorde`, `Duree_Mois`, `Paiement_Mensuel`, `Statut`, `Est_Defaut`)

---

## Connexion à la Base Oracle Locale (SQL Developer / DBeaver)

| Paramètre | Valeur |
|---|---|
| **Hôte** | `localhost` |
| **Port** | `1521` |
| **Service (PDB)** | `FREEPDB1` |
| **Utilisateur Administrateur** | `SYSTEM` / `OracleAdmin123` |
| **Schéma Applicatif (DW)** | `DW_BANQUE` / `DwBanque123` |
| **Chaîne de connexion** | `localhost:1521/FREEPDB1` |

---

## Exécution du Pipeline de bout en bout

### 1. Installer les dépendances Python
```bash
pip install -r requirements.txt
```

### 2. Configurer les variables d'environnement (`.env`)
Créer un fichier `.env` à la racine du projet :
```env
ORACLE_HOST=localhost
ORACLE_PORT=1521
ORACLE_SERVICE=FREEPDB1
ORACLE_ADMIN_USER=SYSTEM
ORACLE_ADMIN_PASSWORD=OracleAdmin123
ORACLE_APP_USER=DW_BANQUE
ORACLE_APP_PASSWORD=DwBanque123
```

### 3. Lancer les étapes ETL et OLAP
```bash
# 1. Nettoyage, francisation et décalage de +25 ans
python scripts/clean_data.py

# 2. Provisionnement du schéma, chargement en masse STG_ et alimentation DIM_/FAIT_
python scripts/load_oracle.py

# 3. Exécution des requêtes OLAP et génération des CSV + graphiques PNG dans /output/
python scripts/run_olap.py
```

---

## Analyses OLAP Générées (`/output/`)

1. **`01_transactions_rollup_temps_type.csv`** (`GROUP BY ROLLUP`) : Volume et montant des transactions par année, trimestre et type (Crédit / Débit).
2. **`02_transactions_cube_region_operation.csv`** (`GROUP BY CUBE`) : Analyse croisée multidimensionnelle par région et type d'opération.
3. **`03_credits_defaut_region_duree.csv`** (`GROUP BY ROLLUP`) : Montants de crédits accordés et taux de défaut (%) par région et durée.
4. **`04_top5_agences_credits.csv`** (`RANK() OVER`) : Top 5 des agences par volume de crédits accordés.
5. **`05_top5_agences_transactions.csv`** (`RANK() OVER`) : Top 5 des agences par montant total de transactions.
6. **Graphiques PNG** : `01_transactions_par_annee_type.png`, `02_transactions_par_operation.png`, `03_credits_defaut_par_region.png`, `04_top5_agences.png`.
