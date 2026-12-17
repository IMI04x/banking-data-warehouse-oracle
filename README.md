# Data Warehouse Bancaire (Oracle DB)

Implémentation d'un entrepôt de données bancaire sous **Oracle Database** à partir du jeu de données tchèque **Berka (PKDD'99)**. Les données d'origine (1993-1998) sont nettoyées, traduites en français et décalées de +25 ans (2018-2023), puis chargées dans un schéma en constellation avec requêtes OLAP et tableau de bord Streamlit.

## Architecture du pipeline

```mermaid
flowchart LR
    SRC["Dataset Berka (PKDD'99)\n8 fichiers CSV"] --> RAW["Data Lake S3 / MinIO\nzone raw/"]
    RAW --> CLEAN["Nettoyage & traduction\nclean_data.py -> cleaned/"]
    CLEAN --> STG["Oracle DB\nTables STG_*"]
    STG --> DW["Oracle DB (DW_BANQUE)\nConstellation : 6 DIM + 2 FAIT\n11 Index Bitmap"]
    DW --> OLAP["Requêtes OLAP\nROLLUP / CUBE / RANK"]
    DW --> BI["Dashboard Streamlit\nlocalhost:8501"]
    OLAP --> OUT["Exports CSV & PNG\noutput/ + zone output/"]
```

## Schéma en constellation (Galaxy Schema)

Le modèle sépare deux tables de faits partageant 4 dimensions communes (`DIM_TEMPS`, `DIM_CLIENT`, `DIM_COMPTE`, `DIM_AGENCE`) et 2 dimensions propres à chaque activité :

```mermaid
erDiagram
    DIM_TEMPS ||--o{ FAIT_TRANSACTIONS : "ID_Temps"
    DIM_CLIENT ||--o{ FAIT_TRANSACTIONS : "ID_Client"
    DIM_COMPTE ||--o{ FAIT_TRANSACTIONS : "ID_Compte"
    DIM_AGENCE ||--o{ FAIT_TRANSACTIONS : "ID_Agence"
    DIM_TYPE_TRANSACTION ||--o{ FAIT_TRANSACTIONS : "ID_Type_Trans"

    DIM_TEMPS ||--o{ FAIT_CREDITS : "ID_Temps"
    DIM_CLIENT ||--o{ FAIT_CREDITS : "ID_Client"
    DIM_COMPTE ||--o{ FAIT_CREDITS : "ID_Compte"
    DIM_AGENCE ||--o{ FAIT_CREDITS : "ID_Agence"
    DIM_TYPE_CREDIT ||--o{ FAIT_CREDITS : "ID_Type_Credit"
```

| Table | Rôle | Volume chargé |
|---|---|---:|
| `FAIT_TRANSACTIONS` | Table de faits (transactions) | 1 056 320 |
| `FAIT_CREDITS` | Table de faits (crédits) | 682 |
| `DIM_TEMPS` | Calendrier (2018-2023) | 2 190 |
| `DIM_CLIENT` | Clients (âge, sexe décodé) | 5 369 |
| `DIM_COMPTE` | Comptes et cartes associées | 4 500 |
| `DIM_AGENCE` | Agences / régions (districts) | 77 |
| `DIM_TYPE_TRANSACTION` | Type, opération, motif | 14 |
| `DIM_TYPE_CREDIT` | Durée et tranche de montant | 17 |

Les clés étrangères des deux tables de faits sont indexées avec **11 index Bitmap** (`CREATE BITMAP INDEX`).

## Aperçu des résultats OLAP

Les 5 requêtes de `sql/05_olap_queries.sql` (`GROUP BY ROLLUP`, `GROUP BY CUBE`, `RANK() OVER`) exportent leurs résultats CSV et graphiques dans `output/` :

![Évolution annuelle des transactions](output/01_transactions_par_annee_type.png)
![Crédits accordés et taux de défaut par région](output/03_credits_defaut_par_region.png)
![Top 5 agences](output/04_top5_agences.png)

## Lancer le projet avec Docker (recommandé)

Prérequis : Docker Desktop.

```bash
git clone https://github.com/IMI04x/banking-data-warehouse-oracle.git
cd banking-data-warehouse-oracle
docker compose up --build
```

Services démarrés automatiquement :
- **Oracle DB Free** : `localhost:1521/FREEPDB1` (`DW_BANQUE` / `DwBanque123`, admin `SYSTEM` / `OracleAdmin123`)
- **MinIO (Data Lake S3)** : console web sur `http://localhost:9001` (`minioadmin` / `MinioAdmin123`)
- **Dashboard BI (Streamlit)** : `http://localhost:8501`

## Lancer en local (sans Docker)

Si une instance Oracle locale tourne déjà sur `localhost:1521/FREEPDB1` :

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/run_pipeline.py
streamlit run app/dashboard.py
```

Pour utiliser un stockage S3 externe (AWS S3, GCS, etc.), passer `STORAGE_MODE=s3` dans `.env` et renseigner les variables `S3_*`.

## Structure du dépôt

```text
├── app/dashboard.py            # Dashboard Streamlit connecté à Oracle
├── sql/
│   ├── 01_setup_user.sql       # Création du schéma DW_BANQUE
│   ├── 02_staging_tables.sql   # Tables de staging (STG_*)
│   ├── 03_dw_schema.sql        # Schéma en constellation + index Bitmap
│   ├── 04_etl_load.sql         # Chargement STG_ -> DIM_ et FAIT_
│   └── 05_olap_queries.sql     # Requêtes OLAP (ROLLUP, CUBE, RANK)
├── scripts/
│   ├── clean_data.py           # Nettoyage et traduction FR (+25 ans)
│   ├── load_oracle.py          # Bulk load oracledb (mode thin) + ETL
│   ├── run_olap.py             # Export CSV + graphiques matplotlib
│   ├── cloud_storage.py        # Client S3 / MinIO (boto3)
│   └── run_pipeline.py         # Exécution complète du pipeline
├── output/                     # Résultats OLAP (CSV et PNG)
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```
