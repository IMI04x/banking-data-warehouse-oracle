"""
scripts/run_pipeline.py
Orchestrateur complet de bout en bout du Data Warehouse Bancaire :
  1. Téléchargement automatique du dataset Berka (si absent en local et dans le Data Lake)
  2. Synchronisation vers le Data Lake S3/MinIO (zone raw/) si STORAGE_MODE=s3
  3. Nettoyage, francisation et décalage +25 ans (clean_data.py) + sync zone cleaned/
  4. Attente de disponibilité d'Oracle DB + exécution ETL complet (load_oracle.py)
  5. Exécution des requêtes OLAP + génération des graphiques (run_olap.py) + sync zone output/
"""

import os
import sys
import time
from pathlib import Path
import requests
import oracledb
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "scripts"))

import cloud_storage
import clean_data
import load_oracle
import run_olap

load_dotenv(ROOT_DIR / ".env")

RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
OUTPUT_DIR = ROOT_DIR / "output"

BERKA_BASE_URL = "https://raw.githubusercontent.com/Kusainov/czech-banking-fin-analysis/master"
BERKA_FILES = [
    "account.csv", "card.csv", "client.csv", "disp.csv",
    "district.csv", "loan.csv", "order.csv", "trans.csv",
]


def ensure_raw_data() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    missing = [f for f in BERKA_FILES if not (RAW_DIR / f).exists()]
    if missing and cloud_storage.is_cloud_enabled():
        print("=== Vérification de la zone raw/ dans le Data Lake S3/MinIO ===")
        cloud_storage.download_prefix("raw", RAW_DIR)
        missing = [f for f in BERKA_FILES if not (RAW_DIR / f).exists()]

    if missing:
        print(f"=== Téléchargement de {len(missing)} fichier(s) Berka depuis GitHub ===")
        for fname in missing:
            url = f"{BERKA_BASE_URL}/{fname}"
            dest = RAW_DIR / fname
            print(f"  [DL] {fname}...")
            with requests.get(url, stream=True, timeout=120) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as fh:
                    for chunk in resp.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            fh.write(chunk)

    if cloud_storage.is_cloud_enabled():
        cloud_storage.upload_directory(RAW_DIR, "raw", extensions=(".csv",))


def wait_for_oracle(max_attempts: int = 30, delay_sec: int = 5) -> None:
    dsn = load_oracle.DSN
    print(f"=== Vérification de la disponibilité d'Oracle DB ({dsn}) ===")
    for attempt in range(1, max_attempts + 1):
        try:
            with oracledb.connect(
                user=load_oracle.ADMIN_USER,
                password=load_oracle.ADMIN_PASS,
                dsn=dsn,
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT 1 FROM DUAL")
            print(f"  [OK] Oracle DB prêt (tentative {attempt}/{max_attempts})")
            return
        except oracledb.Error as exc:
            print(f"  [WAIT] Oracle non prêt ({attempt}/{max_attempts}) : {exc}")
            time.sleep(delay_sec)
    raise RuntimeError(f"Impossible de joindre Oracle DB ({dsn}) après {max_attempts} tentatives.")


def main() -> None:
    t0 = time.perf_counter()
    mode = "Cloud Data Lake (S3/MinIO)" if cloud_storage.is_cloud_enabled() else "Local"
    print(f"============================================================")
    print(f"  PIPELINE DATA WAREHOUSE BANCAIRE — Mode : {mode}")
    print(f"============================================================\n")

    ensure_raw_data()

    clean_data.main()
    if cloud_storage.is_cloud_enabled():
        cloud_storage.upload_directory(CLEAN_DIR, "cleaned", extensions=(".csv",))

    wait_for_oracle()
    load_oracle.main()

    run_olap.main()
    if cloud_storage.is_cloud_enabled():
        cloud_storage.upload_directory(OUTPUT_DIR, "output", extensions=(".csv", ".png"))

    elapsed = time.perf_counter() - t0
    print(f"\n============================================================")
    print(f"  PIPELINE COMPLET TERMINÉ EN {elapsed:.1f}s")
    print(f"============================================================")


if __name__ == "__main__":
    main()
