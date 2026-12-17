"""
scripts/load_oracle.py
Exécute les scripts SQL de provisionnement, charge en masse les CSV nettoyés
dans les tables STG_ via oracledb (mode thin), alimente le schéma en constellation
(DIM_ et FAIT_) et vérifie les comptages et l'intégrité référentielle.
"""

import os
import re
import time
from pathlib import Path
import pandas as pd
import oracledb
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT_DIR / "sql"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
BATCH_SIZE = 50_000

load_dotenv(ROOT_DIR / ".env")

HOST = os.getenv("ORACLE_HOST", "localhost")
PORT = os.getenv("ORACLE_PORT", "1521")
SERVICE = os.getenv("ORACLE_SERVICE", "FREEPDB1")
ADMIN_USER = os.getenv("ORACLE_ADMIN_USER", "SYSTEM")
ADMIN_PASS = os.getenv("ORACLE_ADMIN_PASSWORD", "OracleAdmin123")
APP_USER = os.getenv("ORACLE_APP_USER", "DW_BANQUE")
APP_PASS = os.getenv("ORACLE_APP_PASSWORD", "DwBanque123")

DSN = f"{HOST}:{PORT}/{SERVICE}"


def split_sql_statements(sql_text: str) -> list[str]:
    """Découpe un script SQL/PLSQL Oracle en blocs exécutables (gère DECLARE/BEGIN ... / et ;)."""
    statements: list[str] = []
    buffer: list[str] = []
    in_plsql = False

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("--"):
            continue

        upper = stripped.upper()
        if not buffer and (upper.startswith("DECLARE") or upper.startswith("BEGIN")):
            in_plsql = True

        if in_plsql:
            if stripped == "/":
                statements.append("\n".join(buffer))
                buffer = []
                in_plsql = False
            else:
                buffer.append(raw_line)
        else:
            buffer.append(raw_line)
            if stripped.endswith(";"):
                stmt = "\n".join(buffer).rstrip()
                if stmt.endswith(";"):
                    stmt = stmt[:-1]
                statements.append(stmt)
                buffer = []

    if buffer:
        stmt = "\n".join(buffer).strip().rstrip(";")
        if stmt:
            statements.append(stmt)

    return statements


def execute_sql_file(conn: oracledb.Connection, path: Path) -> None:
    print(f"  [SQL] Exécution de {path.name}...")
    sql_text = path.read_text(encoding="utf-8")
    stmts = split_sql_statements(sql_text)
    with conn.cursor() as cur:
        for i, stmt in enumerate(stmts, 1):
            try:
                cur.execute(stmt)
            except oracledb.Error as exc:
                preview = stmt.replace("\n", " ")[:120]
                raise RuntimeError(f"Erreur dans {path.name} (bloc #{i}: {preview}...): {exc}") from exc
    conn.commit()
    print(f"  [OK]  {path.name} ({len(stmts)} blocs exécutés)")


def _clean_val(val):
    if pd.isna(val):
        return None
    if isinstance(val, str):
        v = val.strip()
        return v if v != "" else None
    return val.item() if hasattr(val, "item") else val


def bulk_load_csv(
    conn: oracledb.Connection,
    csv_name: str,
    table_name: str,
    columns: list[str],
    date_cols: set[str] | None = None,
) -> int:
    date_cols = date_cols or set()
    csv_path = CLEAN_DIR / csv_name
    t0 = time.perf_counter()

    placeholders = [
        f"TO_DATE(:{i+1}, 'YYYY-MM-DD')" if col in date_cols else f":{i+1}"
        for i, col in enumerate(columns)
    ]
    insert_sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"

    total_rows = 0
    with conn.cursor() as cur:
        for chunk in pd.read_csv(csv_path, chunksize=BATCH_SIZE, dtype=str, keep_default_na=True):
            # Convertir les types numériques proprement si nécessaire
            rows = []
            for row in chunk[columns].itertuples(index=False, name=None):
                rows.append(tuple(_clean_val(v) for v in row))
            if rows:
                cur.executemany(insert_sql, rows)
                total_rows += len(rows)
    conn.commit()
    elapsed = time.perf_counter() - t0
    print(f"  [LOAD] {table_name:<16} <- {csv_name:<20} : {total_rows:>10,} lignes ({elapsed:.1f}s)")
    return total_rows


def verify_dw(conn: oracledb.Connection) -> None:
    print("\n=== Vérification des comptages et contraintes ===")
    tables = [
        "STG_DISTRICT", "STG_CLIENT", "STG_COMPTE", "STG_DISP",
        "STG_CARTE", "STG_ORDRE", "STG_CREDIT", "STG_TRANSACTION",
        "DIM_AGENCE", "DIM_CLIENT", "DIM_COMPTE", "DIM_TYPE_TRANSACTION",
        "DIM_TYPE_CREDIT", "DIM_TEMPS", "FAIT_CREDITS", "FAIT_TRANSACTIONS",
    ]
    with conn.cursor() as cur:
        for tbl in tables:
            cur.execute(f"SELECT COUNT(*) FROM {tbl}")
            cnt = cur.fetchone()[0]
            print(f"  {tbl:<22} : {cnt:>10,} lignes")

        cur.execute(
            """
            SELECT COUNT(*) FROM user_constraints
            WHERE status != 'ENABLED' OR validated != 'VALIDATED'
            """
        )
        invalid_cons = cur.fetchone()[0]
        cur.execute(
            """
            SELECT COUNT(*) FROM user_indexes
            WHERE index_type = 'BITMAP' AND status = 'VALID'
            """
        )
        bmx_count = cur.fetchone()[0]
        print(f"\n  Contraintes invalides  : {invalid_cons}")
        print(f"  Index Bitmap valides   : {bmx_count}")
        if invalid_cons > 0:
            raise RuntimeError(f"{invalid_cons} contrainte(s) non valide(s) détectée(s) !")


def main() -> None:
    print(f"=== Connexion à Oracle DB ({DSN}) en mode thin ===")

    # 1. Création / vérification du schéma DW_BANQUE en tant que SYSTEM
    with oracledb.connect(user=ADMIN_USER, password=ADMIN_PASS, dsn=DSN) as admin_conn:
        execute_sql_file(admin_conn, SQL_DIR / "01_setup_user.sql")

    # 2. Connexion en tant que DW_BANQUE pour Staging + Modèle en Constellation + ETL
    with oracledb.connect(user=APP_USER, password=APP_PASS, dsn=DSN) as app_conn:
        execute_sql_file(app_conn, SQL_DIR / "02_staging_tables.sql")
        execute_sql_file(app_conn, SQL_DIR / "03_dw_schema.sql")

        print("\n=== Chargement en masse des CSV nettoyés vers STG_ ===")
        bulk_load_csv(
            app_conn, "district_clean.csv", "STG_DISTRICT",
            ["district_id", "nom_district", "region", "nb_habitants", "salaire_moyen",
             "taux_chomage_95", "taux_chomage_96", "nb_entrepreneurs", "nb_crimes_95", "nb_crimes_96"],
        )
        bulk_load_csv(
            app_conn, "client_clean.csv", "STG_CLIENT",
            ["client_id", "date_naissance", "sexe", "district_id"],
            date_cols={"date_naissance"},
        )
        bulk_load_csv(
            app_conn, "account_clean.csv", "STG_COMPTE",
            ["account_id", "district_id", "frequence", "date_ouverture"],
            date_cols={"date_ouverture"},
        )
        bulk_load_csv(
            app_conn, "disp_clean.csv", "STG_DISP",
            ["disp_id", "client_id", "account_id", "type_disp"],
        )
        bulk_load_csv(
            app_conn, "card_clean.csv", "STG_CARTE",
            ["card_id", "disp_id", "type_carte", "date_emission"],
            date_cols={"date_emission"},
        )
        bulk_load_csv(
            app_conn, "order_clean.csv", "STG_ORDRE",
            ["order_id", "account_id", "banque_dest", "compte_dest", "montant", "motif"],
        )
        bulk_load_csv(
            app_conn, "loan_clean.csv", "STG_CREDIT",
            ["loan_id", "account_id", "date_credit", "montant", "duree_mois",
             "paiement_mensuel", "statut_code", "statut_libelle", "est_defaut"],
            date_cols={"date_credit"},
        )
        bulk_load_csv(
            app_conn, "trans_clean.csv", "STG_TRANSACTION",
            ["trans_id", "account_id", "date_trans", "type_trans", "operation",
             "montant", "solde_apres", "k_symbol", "banque", "compte_partenaire"],
            date_cols={"date_trans"},
        )

        print("\n=== Exécution de l'ETL SQL (STG_ -> DIM_ & FAIT_) ===")
        t_etl = time.perf_counter()
        execute_sql_file(app_conn, SQL_DIR / "04_etl_load.sql")
        print(f"  [OK] ETL terminé en {time.perf_counter() - t_etl:.1f}s")

        verify_dw(app_conn)

    print("\n=== Pipeline Oracle ETL terminé avec succès ===")


if __name__ == "__main__":
    main()
