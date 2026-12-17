"""
scripts/run_olap.py
Exécute les requêtes OLAP Oracle définies dans sql/05_olap_queries.sql,
exporte les résultats en CSV dans /output/ et génère 4 graphiques PNG (matplotlib).
"""

import os
import re
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import oracledb
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_FILE = ROOT_DIR / "sql" / "05_olap_queries.sql"
OUTPUT_DIR = ROOT_DIR / "output"

load_dotenv(ROOT_DIR / ".env")

HOST = os.getenv("ORACLE_HOST", "localhost")
PORT = os.getenv("ORACLE_PORT", "1521")
SERVICE = os.getenv("ORACLE_SERVICE", "FREEPDB1")
APP_USER = os.getenv("ORACLE_APP_USER", "DW_BANQUE")
APP_PASS = os.getenv("ORACLE_APP_PASSWORD", "DwBanque123")
DSN = f"{HOST}:{PORT}/{SERVICE}"


def parse_named_queries(path: Path) -> list[tuple[str, str]]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*\[QUERY:\s*([^\]]+)\](.*?)(?=--\s*\[QUERY:|\Z)", re.DOTALL)
    queries = []
    for name, body in pattern.findall(text):
        lines = [ln for ln in body.splitlines() if not ln.strip().startswith("--")]
        sql = "\n".join(lines).strip().rstrip(";")
        if sql:
            queries.append((name.strip(), sql))
    return queries


def generate_charts(results: dict[str, pd.DataFrame]) -> None:
    plt.style.use("seaborn-v0_8-whitegrid")

    # Graphique 1 : Évolution annuelle des transactions (Crédit vs Débit)
    df1 = results["01_transactions_rollup_temps_type"]
    sub1 = df1[
        (df1["ANNEE"] != "TOTAL GÉNÉRAL")
        & (df1["TRIMESTRE"] == "Tous trimestres")
        & (df1["TYPE_TRANSACTION"] != "Tous types")
    ].copy()
    if sub1.empty:
        # Fallback si ROLLUP produit les sous-totaux par trimestre
        sub1 = (
            df1[
                (df1["ANNEE"] != "TOTAL GÉNÉRAL")
                & (df1["TRIMESTRE"] != "Tous trimestres")
                & (df1["TYPE_TRANSACTION"] != "Tous types")
            ]
            .groupby(["ANNEE", "TYPE_TRANSACTION"], as_index=False)["MONTANT_TOTAL"]
            .sum()
        )
    pivot1 = sub1.pivot(index="ANNEE", columns="TYPE_TRANSACTION", values="MONTANT_TOTAL").fillna(0) / 1e6
    fig, ax = plt.subplots(figsize=(9, 5))
    pivot1.plot(kind="bar", ax=ax, color=["#2E86AB", "#E07A5F"], width=0.72)
    ax.set_title("Évolution annuelle du montant des transactions (Crédit vs Débit)", fontsize=13, fontweight="bold")
    ax.set_xlabel("Année")
    ax.set_ylabel("Montant total (Millions CZK)")
    ax.legend(title="Type de transaction")
    plt.xticks(rotation=0)
    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "01_transactions_par_annee_type.png", dpi=150)
    plt.close(fig)

    # Graphique 2 : Répartition par type d'opération (depuis CUBE)
    df2 = results["02_transactions_cube_region_operation"]
    sub2 = df2[
        (df2["REGION"] == "TOUTES RÉGIONS")
        & (df2["OPERATION"] != "TOUTES OPÉRATIONS")
    ].sort_values("MONTANT_TOTAL", ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    bars = ax.barh(sub2["OPERATION"], sub2["MONTANT_TOTAL"] / 1e6, color="#3D5A80")
    ax.set_title("Montant total des transactions par type d'opération", fontsize=13, fontweight="bold")
    ax.set_xlabel("Montant total (Millions CZK)")
    ax.set_ylabel("Opération")
    for bar in bars:
        w = bar.get_width()
        ax.text(w + max(sub2["MONTANT_TOTAL"] / 1e6) * 0.01, bar.get_y() + bar.get_height() / 2,
                f"{w:,.1f} M", va="center", fontsize=9)
    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "02_transactions_par_operation.png", dpi=150)
    plt.close(fig)

    # Graphique 3 : Volume de crédits et taux de défaut (%) par région
    df3 = results["03_credits_defaut_region_duree"]
    sub3 = df3[
        (df3["REGION"] != "TOTAL GÉNÉRAL")
        & (df3["DUREE"] == "Toutes durées")
    ].sort_values("MONTANT_TOTAL_ACCORDE", ascending=False)
    fig, ax1 = plt.subplots(figsize=(10, 5.5))
    x = range(len(sub3))
    ax1.bar(x, sub3["MONTANT_TOTAL_ACCORDE"] / 1e6, color="#457B9D", alpha=0.88, label="Montant accordé (M CZK)")
    ax1.set_ylabel("Montant accordé (Millions CZK)", color="#457B9D", fontweight="bold")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(sub3["REGION"], rotation=25, ha="right")
    ax1.set_title("Crédits accordés et taux de défaut (%) par région", fontsize=13, fontweight="bold")

    ax2 = ax1.twinx()
    ax2.plot(x, sub3["TAUX_DEFAUT_PCT"], color="#E63946", marker="o", linewidth=2.2, label="Taux de défaut (%)")
    ax2.set_ylabel("Taux de défaut (%)", color="#E63946", fontweight="bold")
    ax2.grid(False)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper right")
    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "03_credits_defaut_par_region.png", dpi=150)
    plt.close(fig)

    # Graphique 4 : Top 5 Agences (Crédits & Transactions)
    df4 = results["04_top5_agences_credits"].sort_values("MONTANT_TOTAL_CREDITS", ascending=True)
    df5 = results["05_top5_agences_transactions"].sort_values("MONTANT_TOTAL_TRANS", ascending=True)
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(12, 5))

    ax_l.barh(df4["NOM_AGENCE"], df4["MONTANT_TOTAL_CREDITS"] / 1e6, color="#2A9D8F")
    ax_l.set_title("Top 5 Agences — Crédits accordés", fontsize=11, fontweight="bold")
    ax_l.set_xlabel("Montant total (Millions CZK)")

    ax_r.barh(df5["NOM_AGENCE"], df5["MONTANT_TOTAL_TRANS"] / 1e6, color="#F4A261")
    ax_r.set_title("Top 5 Agences — Volume de transactions", fontsize=11, fontweight="bold")
    ax_r.set_xlabel("Montant total (Millions CZK)")

    plt.suptitle("Classement des 5 premières agences bancaires (RANK() OVER)", fontsize=13, fontweight="bold")
    plt.tight_layout()
    fig.savefig(OUTPUT_DIR / "04_top5_agences.png", dpi=150)
    plt.close(fig)
    print("  [OK] 4 graphiques PNG générés dans /output/")


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    queries = parse_named_queries(SQL_FILE)
    print(f"=== Exécution de {len(queries)} requêtes OLAP sur {DSN} ===")

    results: dict[str, pd.DataFrame] = {}
    with oracledb.connect(user=APP_USER, password=APP_PASS, dsn=DSN) as conn:
        for name, sql in queries:
            with conn.cursor() as cur:
                cur.execute(sql)
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
            df = pd.DataFrame(rows, columns=cols)
            out_csv = OUTPUT_DIR / f"{name}.csv"
            df.to_csv(out_csv, index=False, encoding="utf-8-sig")
            results[name] = df
            print(f"  [CSV] {out_csv.name:<45} ({len(df):>4} lignes)")

    print("\n=== Génération des graphiques récapitulatifs ===")
    generate_charts(results)
    print("=== Analyse OLAP terminée avec succès ===")


if __name__ == "__main__":
    main()
