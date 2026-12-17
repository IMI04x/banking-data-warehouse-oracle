"""
scripts/cloud_storage.py
Couche d'abstraction Data Lake compatible S3 (MinIO en local Docker, AWS S3, GCS/R2).
Active uniquement lorsque STORAGE_MODE=s3 dans les variables d'environnement.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

STORAGE_MODE = os.getenv("STORAGE_MODE", "local").lower()
S3_ENDPOINT = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "minioadmin")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "MinioAdmin123")
S3_BUCKET = os.getenv("S3_BUCKET", "banking-dw-lake")
S3_REGION = os.getenv("S3_REGION", "eu-west-1")


def is_cloud_enabled() -> bool:
    return STORAGE_MODE == "s3"


def _get_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT if S3_ENDPOINT else None,
        aws_access_key_id=S3_ACCESS_KEY,
        aws_secret_access_key=S3_SECRET_KEY,
        region_name=S3_REGION,
        config=Config(signature_version="s3v4"),
    )


def ensure_bucket() -> None:
    if not is_cloud_enabled():
        return
    client = _get_client()
    existing = [b["Name"] for b in client.list_buckets().get("Buckets", [])]
    if S3_BUCKET not in existing:
        client.create_bucket(Bucket=S3_BUCKET)
        print(f"  [CLOUD] Bucket S3/MinIO créé : {S3_BUCKET}")


def upload_directory(local_dir: Path, prefix: str, extensions: tuple[str, ...] = (".csv", ".png")) -> int:
    """Synchronise les fichiers d'un répertoire local vers le bucket S3/MinIO."""
    if not is_cloud_enabled():
        return 0
    ensure_bucket()
    client = _get_client()
    count = 0
    for f in sorted(local_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in extensions:
            key = f"{prefix.strip('/')}/{f.name}"
            client.upload_file(str(f), S3_BUCKET, key)
            count += 1
    print(f"  [CLOUD] {count} fichier(s) synchronisé(s) -> s3://{S3_BUCKET}/{prefix.strip('/')}/")
    return count


def download_prefix(prefix: str, local_dir: Path) -> int:
    """Télécharge les fichiers depuis un préfixe S3/MinIO vers un répertoire local."""
    if not is_cloud_enabled():
        return 0
    ensure_bucket()
    local_dir.mkdir(parents=True, exist_ok=True)
    client = _get_client()
    resp = client.list_objects_v2(Bucket=S3_BUCKET, Prefix=f"{prefix.strip('/')}/")
    count = 0
    for obj in resp.get("Contents", []):
        key = obj["Key"]
        filename = Path(key).name
        if not filename:
            continue
        dest = local_dir / filename
        client.download_file(S3_BUCKET, key, str(dest))
        count += 1
    if count:
        print(f"  [CLOUD] {count} fichier(s) téléchargé(s) depuis s3://{S3_BUCKET}/{prefix.strip('/')}/")
    return count
