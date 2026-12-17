"""
scripts/clean_data.py
Nettoyage, francisation et modernisation (+25 ans) du jeu de données bancaire Berka (PKDD'99).
Lit les CSV bruts depuis /data/raw/ et exporte les CSV nettoyés dans /data/cleaned/.
"""

import os
from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "data" / "raw"
CLEAN_DIR = ROOT_DIR / "data" / "cleaned"
YEAR_SHIFT = 25

# Mappings tchèque -> français
MAP_FREQ = {
    "POPLATEK MESICNE": "Mensuelle",
    "POPLATEK TYDNE": "Hebdomadaire",
    "POPLATEK PO OBRATU": "Après transaction",
}

MAP_TRANS_TYPE = {
    "PRIJEM": "Crédit",
    "VYDAJ": "Débit",
    "VYBER": "Débit",
}

MAP_OPERATION = {
    "VYBER KARTOU": "Retrait Carte",
    "PREVOD Z UCTU": "Virement Bancaire",
    "PREVOD NA UCET": "Virement Bancaire",
    "VKLAD": "Dépôt Espèces",
    "VYBER": "Retrait Espèces",
}

MAP_KSYMBOL = {
    "UROK": "Intérêts crédités",
    "SLUZBY": "Frais bancaires",
    "SIPO": "Factures ménage",
    "DUCHOD": "Pension retraite",
    "POJISTNE": "Assurance",
    "UVER": "Remboursement crédit",
    "SANKC. UROK": "Pénalité découvert",
    "LEASING": "Leasing",
}

MAP_LOAN_STATUS = {
    "A": ("Remboursé", 0),
    "B": ("Défaut", 1),
    "C": ("En cours (OK)", 0),
    "D": ("En cours (Impayé)", 1),
}

MAP_CARD_TYPE = {
    "classic": "Classique",
    "junior": "Junior",
    "gold": "Gold",
}


def shift_yymmdd(series: pd.Series, years: int = YEAR_SHIFT) -> pd.Series:
    """Convertit un entier/chaîne YYMMDD (1993-1998) en date YYYY-MM-DD décalée de +25 ans."""
    s = series.astype(str).str.strip().str.slice(0, 6)
    dt = pd.to_datetime("19" + s, format="%Y%m%d", errors="coerce")
    # Décalage +25 ans en gérant le 29 février
    shifted = dt.apply(
        lambda d: d.replace(year=d.year + years)
        if pd.notna(d) and not (d.month == 2 and d.day == 29)
        else (d.replace(year=d.year + years, day=28) if pd.notna(d) else pd.NaT)
    )
    return shifted.dt.strftime("%Y-%m-%d")


def decode_birth_number(bn_series: pd.Series, years: int = YEAR_SHIFT) -> tuple[pd.Series, pd.Series]:
    """Décode birth_number (YYMMDD, MM+50 pour les femmes) en (Date_Naissance +25 ans, Sexe)."""
    dates = []
    sexes = []
    for raw in bn_series.astype(str).str.strip():
        raw = raw.zfill(6)
        yy = int(raw[0:2])
        mm = int(raw[2:4])
        dd = int(raw[4:6])
        if mm > 50:
            sexe = "F"
            mm -= 50
        else:
            sexe = "M"
        year = 1900 + yy + years
        # Gestion sécurité 29 février sur année non bissextile
        if mm == 2 and dd == 29 and not (year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)):
            dd = 28
        dates.append(f"{year:04d}-{mm:02d}-{dd:02d}")
        sexes.append(sexe)
    return pd.Series(dates), pd.Series(sexes)


def clean_numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.replace("?", pd.NA), errors="coerce")


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    print("=== Nettoyage et francisation du dataset Berka (PKDD'99) ===")

    # 1. DISTRICT (Agences / Régions)
    df_dist = pd.read_csv(RAW_DIR / "district.csv", sep=";")
    df_dist = df_dist.rename(columns={
        "A1": "district_id",
        "A2": "nom_district",
        "A3": "region",
        "A4": "nb_habitants",
        "A11": "salaire_moyen",
        "A12": "taux_chomage_95",
        "A13": "taux_chomage_96",
        "A14": "nb_entrepreneurs",
        "A15": "nb_crimes_95",
        "A16": "nb_crimes_96",
    })[
        [
            "district_id", "nom_district", "region", "nb_habitants",
            "salaire_moyen", "taux_chomage_95", "taux_chomage_96",
            "nb_entrepreneurs", "nb_crimes_95", "nb_crimes_96",
        ]
    ].drop_duplicates(subset=["district_id"])
    for col in ["nb_habitants", "salaire_moyen", "taux_chomage_95", "taux_chomage_96",
                "nb_entrepreneurs", "nb_crimes_95", "nb_crimes_96"]:
        df_dist[col] = clean_numeric(df_dist[col])
    df_dist["taux_chomage_95"] = df_dist["taux_chomage_95"].fillna(df_dist["taux_chomage_96"])
    df_dist["nb_crimes_95"] = df_dist["nb_crimes_95"].fillna(df_dist["nb_crimes_96"])
    df_dist["nom_district"] = df_dist["nom_district"].astype(str).str.strip()
    df_dist["region"] = df_dist["region"].astype(str).str.strip()
    valid_districts = set(df_dist["district_id"])
    df_dist.to_csv(CLEAN_DIR / "district_clean.csv", index=False)
    print(f"  [OK] district_clean.csv : {len(df_dist):,} lignes")

    # 2. CLIENT
    df_client = pd.read_csv(RAW_DIR / "client.csv", sep=";", dtype={"birth_number": str})
    df_client = df_client.drop_duplicates(subset=["client_id"])
    df_client = df_client[df_client["district_id"].isin(valid_districts)].copy()
    dates_naiss, sexes = decode_birth_number(df_client["birth_number"])
    df_client["date_naissance"] = dates_naiss.values
    df_client["sexe"] = sexes.values
    df_client = df_client[["client_id", "date_naissance", "sexe", "district_id"]]
    valid_clients = set(df_client["client_id"])
    df_client.to_csv(CLEAN_DIR / "client_clean.csv", index=False)
    print(f"  [OK] client_clean.csv   : {len(df_client):,} lignes")

    # 3. ACCOUNT (Comptes)
    df_acc = pd.read_csv(RAW_DIR / "account.csv", sep=";")
    df_acc = df_acc.drop_duplicates(subset=["account_id"])
    df_acc = df_acc[df_acc["district_id"].isin(valid_districts)].copy()
    df_acc["frequence"] = df_acc["frequency"].map(MAP_FREQ).fillna("Mensuelle")
    df_acc["date_ouverture"] = shift_yymmdd(df_acc["date"])
    df_acc = df_acc[["account_id", "district_id", "frequence", "date_ouverture"]]
    valid_accounts = set(df_acc["account_id"])
    df_acc.to_csv(CLEAN_DIR / "account_clean.csv", index=False)
    print(f"  [OK] account_clean.csv  : {len(df_acc):,} lignes")

    # 4. DISP (Liens Client <-> Compte)
    df_disp = pd.read_csv(RAW_DIR / "disp.csv", sep=";")
    df_disp = df_disp.drop_duplicates(subset=["disp_id"])
    df_disp = df_disp[
        df_disp["client_id"].isin(valid_clients) & df_disp["account_id"].isin(valid_accounts)
    ].copy()
    df_disp = df_disp.rename(columns={"type": "type_disp"})
    df_disp = df_disp[["disp_id", "client_id", "account_id", "type_disp"]]
    valid_disps = set(df_disp["disp_id"])
    owner_accounts = set(df_disp.loc[df_disp["type_disp"] == "OWNER", "account_id"])
    df_disp.to_csv(CLEAN_DIR / "disp_clean.csv", index=False)
    print(f"  [OK] disp_clean.csv     : {len(df_disp):,} lignes")

    # 5. CARD (Cartes bancaires)
    df_card = pd.read_csv(RAW_DIR / "card.csv", sep=";")
    df_card = df_card.drop_duplicates(subset=["card_id"])
    df_card = df_card[df_card["disp_id"].isin(valid_disps)].copy()
    df_card["type_carte"] = df_card["type"].map(MAP_CARD_TYPE).fillna(df_card["type"])
    df_card["date_emission"] = shift_yymmdd(df_card["issued"])
    df_card = df_card[["card_id", "disp_id", "type_carte", "date_emission"]]
    df_card.to_csv(CLEAN_DIR / "card_clean.csv", index=False)
    print(f"  [OK] card_clean.csv     : {len(df_card):,} lignes")

    # 6. ORDER (Ordres permanents)
    df_ord = pd.read_csv(RAW_DIR / "order.csv", sep=";")
    df_ord = df_ord.drop_duplicates(subset=["order_id"])
    df_ord = df_ord[df_ord["account_id"].isin(valid_accounts)].copy()
    df_ord["k_symbol"] = df_ord["k_symbol"].astype(str).str.strip().map(MAP_KSYMBOL).fillna("Non spécifié")
    df_ord = df_ord.rename(columns={
        "bank_to": "banque_dest",
        "account_to": "compte_dest",
        "amount": "montant",
        "k_symbol": "motif",
    })
    df_ord = df_ord[["order_id", "account_id", "banque_dest", "compte_dest", "montant", "motif"]]
    df_ord.to_csv(CLEAN_DIR / "order_clean.csv", index=False)
    print(f"  [OK] order_clean.csv    : {len(df_ord):,} lignes")

    # 7. LOAN (Crédits - 100% conservés)
    df_loan = pd.read_csv(RAW_DIR / "loan.csv", sep=";")
    df_loan = df_loan.drop_duplicates(subset=["loan_id"])
    df_loan = df_loan[df_loan["account_id"].isin(owner_accounts)].copy()
    df_loan["date_credit"] = shift_yymmdd(df_loan["date"])
    df_loan["statut_code"] = df_loan["status"].astype(str).str.strip()
    df_loan["statut_libelle"] = df_loan["statut_code"].map(lambda s: MAP_LOAN_STATUS.get(s, ("Inconnu", 0))[0])
    df_loan["est_defaut"] = df_loan["statut_code"].map(lambda s: MAP_LOAN_STATUS.get(s, ("Inconnu", 0))[1])
    df_loan = df_loan.rename(columns={
        "amount": "montant",
        "duration": "duree_mois",
        "payments": "paiement_mensuel",
    })[
        [
            "loan_id", "account_id", "date_credit", "montant",
            "duree_mois", "paiement_mensuel", "statut_code", "statut_libelle", "est_defaut",
        ]
    ]
    df_loan.to_csv(CLEAN_DIR / "loan_clean.csv", index=False)
    print(f"  [OK] loan_clean.csv     : {len(df_loan):,} lignes (100% des crédits conservés)")

    # 8. TRANS (Transactions - nettoyage vectorisé)
    print("  [...] Traitement de trans.csv (1M+ lignes)...")
    df_trans = pd.read_csv(RAW_DIR / "trans.csv", sep=";", low_memory=False)
    df_trans = df_trans.drop_duplicates(subset=["trans_id"])
    df_trans = df_trans[df_trans["account_id"].isin(owner_accounts)].copy()

    # Décalage vectorisé des dates (+25 ans)
    s_date = df_trans["date"].astype(str).str.strip().str.slice(0, 6)
    yr = 1900 + s_date.str.slice(0, 2).astype(int) + YEAR_SHIFT
    mo = s_date.str.slice(2, 4).astype(int)
    dy = s_date.str.slice(4, 6).astype(int)
    # Gestion du 29 février sur années non bissextiles
    is_leap = (yr % 4 == 0) & ((yr % 100 != 0) | (yr % 400 == 0))
    dy = dy.where(~((mo == 2) & (dy == 29) & (~is_leap)), 28)
    df_trans["date_trans"] = (
        yr.astype(str).str.zfill(4)
        + "-" + mo.astype(str).str.zfill(2)
        + "-" + dy.astype(str).str.zfill(2)
    )

    df_trans["type_trans"] = df_trans["type"].astype(str).str.strip().map(MAP_TRANS_TYPE).fillna("Débit")
    df_trans["operation"] = df_trans["operation"].astype(str).str.strip().map(MAP_OPERATION).fillna("Paiement")
    df_trans["k_symbol"] = (
        df_trans["k_symbol"].fillna("").astype(str).str.strip().map(MAP_KSYMBOL).fillna("Non spécifié")
    )
    df_trans["banque"] = df_trans["bank"].fillna("").astype(str).str.strip()
    df_trans["compte_partenaire"] = df_trans["account"].astype("object").fillna("").astype(str).str.replace(r"\.0$", "", regex=True).str.strip()
    df_trans["montant"] = pd.to_numeric(df_trans["amount"], errors="coerce").fillna(0.0).round(2)
    df_trans["solde_apres"] = pd.to_numeric(df_trans["balance"], errors="coerce").fillna(0.0).round(2)

    df_trans = df_trans[
        [
            "trans_id", "account_id", "date_trans", "type_trans", "operation",
            "montant", "solde_apres", "k_symbol", "banque", "compte_partenaire",
        ]
    ]
    df_trans.to_csv(CLEAN_DIR / "trans_clean.csv", index=False)
    print(f"  [OK] trans_clean.csv    : {len(df_trans):,} lignes")
    print("=== Nettoyage terminé avec succès ===")


if __name__ == "__main__":
    main()
