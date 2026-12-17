# Data Warehouse Bancaire sur Oracle DB — Docker & Data Lake S3/MinIO

Création et mise en œuvre complète d'un **Data Warehouse Bancaire** sous **Oracle Database** à partir du jeu de données financier tchèque **Berka (PKDD'99)** — entièrement nettoyé, francisé, modernisé (+25 ans : période 2018–2023), **conteneurisé avec Docker** et connecté à un **Data Lake compatible S3 (MinIO / AWS S3)**.

---

## Architecture Globale (Data Lake + Data Warehouse)

```mermaid
flowchart LR
    GH["GitHub (Berka PKDD'99)"] -->|1. Ingestion| RAW["Data Lake S3 / MinIO\nZone raw/"]
    RAW -->|2. Nettoyage & Francisation\nclean_data.py| CLEAN["Data Lake S3 / MinIO\nZone cleaned/"]
    CLEAN -->|3. Chargement en masse\nload_oracle.py| STG["Oracle DB\nTables STG_*"]
    STG -->|4. ETL SQL\n04_etl_load.sql| DW["Oracle DB — Schéma en Constellation\n6 DIM_* + 2 FAIT_* + 11 Index Bitmap"]
    DW -->|5. Requêtes OLAP\nROLLUP / CUBE / RANK| OUT["Data Lake Zone output/\n+ CSV & Graphiques PNG"]
```

---

## Structure du Projet

```text
banking-data-warehouse-oracle/
├── Dockerfile                  # Image Python du pipeline ETL & OLAP
├── docker-compose.yml          # Stack complète : Oracle Free + MinIO (S3) + ETL
├── .dockerignore
├── .env.example                # Modèle de configuration Oracle & S3/MinIO
├── .gitignore
├── requirements.txt
├── sql/
│   ├── 01_setup_user.sql       # Création idempotente du schéma DW_BANQUE
│   ├── 02_staging_tables.sql   # Tables de staging (STG_*)
│   ├── 03_dw_schema.sql        # Modèle en Constellation (DIM_* & FAIT_* + Index Bitmap)
│   ├── 04_etl_load.sql         # Chargement SQL STG_ -> DIM_ & FAIT_
│   └── 05_olap_queries.sql     # 5 requêtes OLAP (ROLLUP, CUBE, RANK() OVER)
├── scripts/
│   ├── cloud_storage.py        # Client Data Lake compatible S3 (MinIO / AWS S3 / GCS)
│   ├── clean_data.py           # Nettoyage, francisation et modernisation (+25 ans)
│   ├── load_oracle.py          # Provisionnement SQL + bulk load oracledb (thin mode)
│   ├── run_olap.py             # Exécution OLAP + export CSV & 4 graphiques PNG
│   └── run_pipeline.py         # Orchestrateur complet de bout en bout
└── output/                     # Résultats OLAP (CSV) et graphiques de synthèse (PNG)
```

---

## Démarrage en 1 commande (Docker + Data Lake MinIO)

Prérequis : **Docker Desktop** (ou Docker Engine + Compose).

```bash
git clone https://github.com/IMI04x/banking-data-warehouse-oracle.git
cd banking-data-warehouse-oracle
docker compose up --build
```

Ce qui démarre automatiquement :
1. **`oracle-dw`** (`gvenzl/oracle-free:slim-faststart`) sur `localhost:1521/FREEPDB1`.
2. **`minio`** (Data Lake S3 local) avec API S3 sur `http://localhost:9000` et **Console Web** sur `http://localhost:9001` (`minioadmin` / `MinioAdmin123`) — bucket `banking-dw-lake` structuré en zones `raw/`, `cleaned/`, `output/`.
3. **`etl-pipeline`** : attend qu'Oracle et MinIO soient prêts (`healthy`), télécharge automatiquement le dataset Berka, synchronise les 3 zones du Data Lake, alimente Oracle et exporte les CSV + graphiques dans `./output/`.

> **Cloud externe (AWS S3 / Google Cloud Storage / Cloudflare R2)** : il suffit de renseigner `STORAGE_MODE=s3`, `S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` et `S3_BUCKET` dans `.env`.

---

## Exécution Locale (sans Docker, Oracle DB natif)

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/run_pipeline.py
```

### Lancer le Tableau de bord BI interactif (`http://localhost:8501`)
```bash
streamlit run app/dashboard.py
```
Le tableau de bord se connecte en direct à Oracle (`DW_BANQUE`) et propose 4 vues : **Flux Transactionnels**, **Crédits & Risque de Défaut**, **Classement des Agences**, et un **Explorateur OLAP** exécutant en direct les requêtes `ROLLUP`, `CUBE` et `RANK() OVER`.

---

## Modèle Dimensionnel — Schéma en Constellation (Galaxy Schema)

- **Dimensions conformes** : `DIM_TEMPS` (`2 190` dates), `DIM_CLIENT` (`5 369` clients), `DIM_AGENCE` (`77` agences), `DIM_COMPTE` (`4 500` comptes)
- **Dimensions dédiées** : `DIM_TYPE_TRANSACTION` (`14` combinaisons), `DIM_TYPE_CREDIT` (`17` profils)
- **Tables de faits** :
  - `FAIT_TRANSACTIONS` (`1 056 320` lignes)
  - `FAIT_CREDITS` (`682` lignes — 100 % des crédits)
- **Optimisation** : Clés primaires, clés étrangères vérifiées (`0` erreur) et **11 Index Bitmap** (`CREATE BITMAP INDEX`) sur les clés étrangères des tables de faits.

---

## Connexion à Oracle DB (SQL Developer / DBeaver)

| Paramètre | Valeur |
|---|---|
| **Hôte** | `localhost` |
| **Port** | `1521` |
| **Service (PDB)** | `FREEPDB1` |
| **Administrateur** | `SYSTEM` / `OracleAdmin123` |
| **Schéma DW** | `DW_BANQUE` / `DwBanque123` |
| **Chaîne de connexion** | `localhost:1521/FREEPDB1` |

---

## Analyses OLAP & Graphiques (`/output/`)

1. **`01_transactions_rollup_temps_type.csv`** (`GROUP BY ROLLUP`) : Volume et montant des transactions par année, trimestre et type (Crédit / Débit).
2. **`02_transactions_cube_region_operation.csv`** (`GROUP BY CUBE`) : Analyse croisée par région et type d'opération.
3. **`03_credits_defaut_region_duree.csv`** (`GROUP BY ROLLUP`) : Crédits accordés et taux de défaut (%) par région et durée.
4. **`04_top5_agences_credits.csv`** (`RANK() OVER`) : Top 5 des agences par montant total de crédits accordés.
5. **`05_top5_agences_transactions.csv`** (`RANK() OVER`) : Top 5 des agences par volume et montant de transactions.
6. **Graphiques PNG** : `01_transactions_par_annee_type.png`, `02_transactions_par_operation.png`, `03_credits_defaut_par_region.png`, `04_top5_agences.png`.
