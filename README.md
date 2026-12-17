# Data Warehouse Bancaire (Oracle DB)

Projet de mise en place d'un entrepôt de données bancaire sous Oracle Database à partir du dataset **Berka (PKDD'99)**. Les données tchèques d'origine (1993-1998) sont nettoyées, traduites en français et décalées de +25 ans (2018-2023).

## Organisation du projet

- `sql/` : scripts Oracle (création utilisateur `DW_BANQUE`, tables `STG_*`, schéma en constellation `DIM_*`/`FAIT_*`, chargement ETL et requêtes OLAP).
- `scripts/` : nettoyage Pandas (`clean_data.py`), chargement Oracle via `oracledb` (`load_oracle.py`), requêtes OLAP + graphiques (`run_olap.py`), stockage S3/MinIO (`cloud_storage.py`) et lanceur global (`run_pipeline.py`).
- `app/dashboard.py` : interface Streamlit connectée en direct à Oracle pour explorer les indicateurs et exécuter les requêtes OLAP.
- `output/` : fichiers CSV et graphiques PNG générés par les requêtes OLAP.
- `Dockerfile` & `docker-compose.yml` : conteneurisation complète (Oracle Free + MinIO S3 + pipeline ETL + dashboard).

## Modèle de données (Schéma en Constellation)

- **Dimensions** : `DIM_TEMPS` (2 190 jours), `DIM_CLIENT` (5 369), `DIM_COMPTE` (4 500), `DIM_AGENCE` (77), `DIM_TYPE_TRANSACTION` (14), `DIM_TYPE_CREDIT` (17).
- **Faits** : `FAIT_TRANSACTIONS` (1 056 320 lignes) et `FAIT_CREDITS` (682 lignes).
- **Indexation** : clés primaires, clés étrangères et 11 index Bitmap (`CREATE BITMAP INDEX`) sur les clés étrangères des tables de faits.

## Lancer le projet avec Docker

```bash
git clone https://github.com/IMI04x/banking-data-warehouse-oracle.git
cd banking-data-warehouse-oracle
docker compose up --build
```

Services exposés :
- Oracle DB : `localhost:1521/FREEPDB1` (`DW_BANQUE` / `DwBanque123`, admin `SYSTEM` / `OracleAdmin123`)
- Console MinIO (S3) : `http://localhost:9001` (`minioadmin` / `MinioAdmin123`)
- Dashboard BI : `http://localhost:8501`

## Lancer en local (Oracle déjà installé)

```bash
pip install -r requirements.txt
cp .env.example .env
python scripts/run_pipeline.py
streamlit run app/dashboard.py
```

Pour brancher un stockage cloud externe (AWS S3, GCS, etc.), passer `STORAGE_MODE=s3` dans `.env` et renseigner les variables `S3_*`.

## Requêtes OLAP incluses (`sql/05_olap_queries.sql`)

1. Volume et montant des transactions par année, trimestre et type (`GROUP BY ROLLUP`).
2. Transactions par région et type d'opération (`GROUP BY CUBE`).
3. Montants de crédits et taux de défaut par région et durée (`GROUP BY ROLLUP`).
4. Top 5 agences par montant de crédits accordés (`RANK() OVER`).
5. Top 5 agences par volume de transactions (`RANK() OVER`).
