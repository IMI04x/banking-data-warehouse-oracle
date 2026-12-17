"""
app/dashboard.py
Tableau de bord décisionnel (BI) connecté en direct à Oracle Data Warehouse (DW_BANQUE).
Conçu pour l'exploration interactive et la présentation du modèle en constellation.
"""

import os
import re
from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import oracledb
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
SQL_OLAP_FILE = ROOT_DIR / "sql" / "05_olap_queries.sql"
load_dotenv(ROOT_DIR / ".env")

HOST = os.getenv("ORACLE_HOST", "localhost")
PORT = os.getenv("ORACLE_PORT", "1521")
SERVICE = os.getenv("ORACLE_SERVICE", "FREEPDB1")
APP_USER = os.getenv("ORACLE_APP_USER", "DW_BANQUE")
APP_PASS = os.getenv("ORACLE_APP_PASSWORD", "DwBanque123")
DSN = f"{HOST}:{PORT}/{SERVICE}"

# Palette bancaire sobre
NAVY = "#1B365D"
SLATE = "#4A6FA5"
TEAL = "#2B7A78"
AMBER = "#C97A2B"
CRIMSON = "#B83A3A"
GRAY_BORDER = "#E2E6EC"
GRAY_TEXT = "#5A667A"

st.set_page_config(
    page_title="DW Bancaire Oracle — Tableau de bord",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Style sobre inspiré Power BI / outils financiers internes
st.markdown(
    f"""
    <style>
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
            max-width: 1380px;
        }}
        h1, h2, h3 {{
            color: {NAVY};
            font-weight: 600;
            letter-spacing: -0.01em;
        }}
        .kpi-card {{
            background: #FFFFFF;
            border: 1px solid {GRAY_BORDER};
            border-top: 3px solid {NAVY};
            border-radius: 4px;
            padding: 1rem 1.15rem;
        }}
        .kpi-card.risk {{
            border-top-color: {CRIMSON};
        }}
        .kpi-label {{
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {GRAY_TEXT};
            margin-bottom: 0.35rem;
            font-weight: 600;
        }}
        .kpi-value {{
            font-size: 1.65rem;
            font-weight: 700;
            color: #1A202C;
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.78rem;
            color: {GRAY_TEXT};
            margin-top: 0.25rem;
        }}
        .section-note {{
            font-size: 0.86rem;
            color: {GRAY_TEXT};
            margin-bottom: 1rem;
        }}
        div[data-testid="stTabs"] button {{
            font-weight: 600;
            font-size: 0.92rem;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)


def _get_connection() -> oracledb.Connection:
    return oracledb.connect(user=APP_USER, password=APP_PASS, dsn=DSN)


@st.cache_data(ttl=300)
def query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    with _get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params or {})
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
    return pd.DataFrame(rows, columns=cols)


def fmt_num(val: float) -> str:
    return f"{val:,.0f}".replace(",", " ")


def fmt_millions(val: float) -> str:
    if val >= 1e9:
        return f"{val / 1e9:.2f} Md CZK"
    return f"{val / 1e6:.1f} M CZK"


def kpi_card(label: str, value: str, sub: str, risk: bool = False) -> None:
    cls = "kpi-card risk" if risk else "kpi-card"
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def style_fig(fig: go.Figure, height: int = 380) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=20, r=20, t=42, b=30),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", size=12, color="#1A202C"),
        title_font=dict(size=14, color=NAVY),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRAY_BORDER)
    fig.update_yaxes(gridcolor="#EEF1F5", linecolor=GRAY_BORDER)
    return fig


def parse_olap_queries() -> dict[str, str]:
    text = SQL_OLAP_FILE.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*\[QUERY:\s*([^\]]+)\](.*?)(?=--\s*\[QUERY:|\Z)", re.DOTALL)
    out = {}
    for name, body in pattern.findall(text):
        lines = [ln for ln in body.splitlines() if not ln.strip().startswith("--")]
        sql = "\n".join(lines).strip().rstrip(";")
        if sql:
            out[name.strip()] = sql
    return out


# -----------------------------------------------------------------------------
# Chargement des filtres depuis les dimensions Oracle
# -----------------------------------------------------------------------------
try:
    df_years = query_df("SELECT DISTINCT Annee FROM DIM_TEMPS ORDER BY Annee")
    df_regions = query_df("SELECT DISTINCT Region FROM DIM_AGENCE ORDER BY Region")
except Exception as exc:
    st.error(f"Impossible de se connecter à Oracle DB ({DSN}) : {exc}")
    st.stop()

all_years = [int(y) for y in df_years["ANNEE"].tolist()]
all_regions = df_regions["REGION"].tolist()

# -----------------------------------------------------------------------------
# Barre latérale : Filtres décisionnels + État de la connexion
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown(f"### Data Warehouse Bancaire")
    st.caption(f"Oracle DB : `{DSN}`\nSchéma : `{APP_USER}`")
    st.divider()

    selected_years = st.multiselect(
        "Période (Années)",
        options=all_years,
        default=all_years,
    )
    selected_regions = st.multiselect(
        "Régions",
        options=all_regions,
        default=all_regions,
    )

    if not selected_years:
        selected_years = all_years
    if not selected_regions:
        selected_regions = all_regions

    st.divider()
    st.caption("Modèle en constellation (Berka PKDD'99 francisé, période 2018–2023).")

# Clauses IN sécurisées (valeurs issues directement des dimensions)
yr_in = ", ".join(str(int(y)) for y in selected_years)
reg_in = ", ".join("'" + r.replace("'", "''") + "'" for r in selected_regions)

# -----------------------------------------------------------------------------
# En-tête principal
# -----------------------------------------------------------------------------
st.title("Tableau de bord décisionnel — Entrepôt Bancaire Oracle")
st.markdown(
    '<div class="section-note">'
    "Suivi analytique des flux transactionnels et du portefeuille de crédits "
    "(requêtes exécutées en direct sur les tables FAIT_TRANSACTIONS et FAIT_CREDITS)."
    "</div>",
    unsafe_allow_html=True,
)

# KPI Globaux
kpi_trans = query_df(
    f"""
    SELECT COUNT(*) AS nb_trans, NVL(SUM(f.Montant), 0) AS vol_trans, NVL(AVG(f.Montant), 0) AS avg_trans
    FROM FAIT_TRANSACTIONS f
    JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
    JOIN DIM_AGENCE a ON f.ID_Agence = a.ID_Agence
    WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
    """
).iloc[0]

kpi_cred = query_df(
    f"""
    SELECT COUNT(*) AS nb_cred,
           NVL(SUM(fc.Montant_Accorde), 0) AS vol_cred,
           NVL(SUM(fc.Est_Defaut), 0) AS nb_def,
           NVL(ROUND(100 * SUM(fc.Est_Defaut) / NULLIF(COUNT(*), 0), 2), 0) AS taux_def
    FROM FAIT_CREDITS fc
    JOIN DIM_TEMPS t ON fc.ID_Temps = t.ID_Temps
    JOIN DIM_AGENCE a ON fc.ID_Agence = a.ID_Agence
    WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
    """
).iloc[0]

c1, c2, c3, c4 = st.columns(4)
with c1:
    kpi_card("Transactions", fmt_num(kpi_trans["NB_TRANS"]), f"Panier moyen : {fmt_num(kpi_trans['AVG_TRANS'])} CZK")
with c2:
    kpi_card("Volume transactionnel", fmt_millions(kpi_trans["VOL_TRANS"]), f"{len(selected_years)} année(s) sélectionnée(s)")
with c3:
    kpi_card("Crédits accordés", fmt_millions(kpi_cred["VOL_CRED"]), f"{fmt_num(kpi_cred['NB_CRED'])} contrats")
with c4:
    kpi_card("Taux de défaut crédit", f"{kpi_cred['TAUX_DEF']:.2f} %", f"{int(kpi_cred['NB_DEF'])} dossiers en défaut / impayé", risk=True)

st.markdown("<br>", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Onglets de présentation
# -----------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs([
    "Flux Transactionnels",
    "Crédits & Risque de Défaut",
    "Classement des Agences",
    "Requêtes OLAP & Schéma Oracle",
])

# --- ONGLET 1 : TRANSACTIONS ---
with tab1:
    col_l, col_r = st.columns([1.25, 1])

    df_tr_yr = query_df(
        f"""
        SELECT t.Annee, tt.Type_Transaction,
               COUNT(*) AS Nb_Transactions,
               ROUND(SUM(f.Montant) / 1000000, 2) AS Montant_M
        FROM FAIT_TRANSACTIONS f
        JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON f.ID_Agence = a.ID_Agence
        JOIN DIM_TYPE_TRANSACTION tt ON f.ID_Type_Trans = tt.ID_Type_Trans
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY t.Annee, tt.Type_Transaction
        ORDER BY t.Annee, tt.Type_Transaction
        """
    )
    with col_l:
        fig1 = px.bar(
            df_tr_yr,
            x="ANNEE",
            y="MONTANT_M",
            color="TYPE_TRANSACTION",
            barmode="group",
            color_discrete_map={"Crédit": TEAL, "Débit": NAVY},
            labels={"ANNEE": "Année", "MONTANT_M": "Montant (Millions CZK)", "TYPE_TRANSACTION": "Type"},
            title="Évolution annuelle des montants (Crédit vs Débit)",
        )
        fig1.update_xaxes(type="category")
        st.plotly_chart(style_fig(fig1), use_container_width=True)

    df_op = query_df(
        f"""
        SELECT tt.Operation,
               COUNT(*) AS Nb_Transactions,
               ROUND(SUM(f.Montant) / 1000000, 2) AS Montant_M
        FROM FAIT_TRANSACTIONS f
        JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON f.ID_Agence = a.ID_Agence
        JOIN DIM_TYPE_TRANSACTION tt ON f.ID_Type_Trans = tt.ID_Type_Trans
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY tt.Operation
        ORDER BY Montant_M ASC
        """
    )
    with col_r:
        fig2 = px.bar(
            df_op,
            x="MONTANT_M",
            y="OPERATION",
            orientation="h",
            text="MONTANT_M",
            color_discrete_sequence=[SLATE],
            labels={"MONTANT_M": "Montant (Millions CZK)", "OPERATION": ""},
            title="Répartition par type d'opération bancaire",
        )
        fig2.update_traces(texttemplate="%{text:,.1f} M", textposition="outside")
        st.plotly_chart(style_fig(fig2), use_container_width=True)

    df_trim = query_df(
        f"""
        SELECT t.Annee || '-T' || t.Trimestre AS Periode,
               COUNT(*) AS Nb_Transactions,
               ROUND(SUM(f.Montant) / 1000000, 2) AS Montant_M
        FROM FAIT_TRANSACTIONS f
        JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON f.ID_Agence = a.ID_Agence
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY t.Annee, t.Trimestre
        ORDER BY t.Annee, t.Trimestre
        """
    )
    fig_t = px.line(
        df_trim,
        x="PERIODE",
        y="MONTANT_M",
        markers=True,
        color_discrete_sequence=[NAVY],
        labels={"PERIODE": "Trimestre", "MONTANT_M": "Montant (Millions CZK)"},
        title="Tendance trimestrielle du volume transactionnel",
    )
    st.plotly_chart(style_fig(fig_t, height=320), use_container_width=True)

# --- ONGLET 2 : CRÉDITS & RISQUE ---
with tab2:
    df_cr_reg = query_df(
        f"""
        SELECT a.Region,
               COUNT(*) AS Nb_Credits,
               ROUND(SUM(fc.Montant_Accorde) / 1000000, 2) AS Montant_M,
               ROUND(100 * SUM(fc.Est_Defaut) / NULLIF(COUNT(*), 0), 2) AS Taux_Defaut_Pct
        FROM FAIT_CREDITS fc
        JOIN DIM_TEMPS t ON fc.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON fc.ID_Agence = a.ID_Agence
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY a.Region
        ORDER BY Montant_M DESC
        """
    )

    fig3 = go.Figure()
    fig3.add_trace(
        go.Bar(
            x=df_cr_reg["REGION"],
            y=df_cr_reg["MONTANT_M"],
            name="Montant accordé (M CZK)",
            marker_color=SLATE,
            yaxis="y",
        )
    )
    fig3.add_trace(
        go.Scatter(
            x=df_cr_reg["REGION"],
            y=df_cr_reg["TAUX_DEFAUT_PCT"],
            name="Taux de défaut (%)",
            mode="lines+markers",
            marker=dict(color=CRIMSON, size=8),
            line=dict(color=CRIMSON, width=2.5),
            yaxis="y2",
        )
    )
    fig3.update_layout(
        title="Montant des crédits accordés et taux de défaut (%) par région",
        yaxis=dict(title="Montant accordé (Millions CZK)"),
        yaxis2=dict(title="Taux de défaut (%)", overlaying="y", side="right", showgrid=False),
    )
    st.plotly_chart(style_fig(fig3, height=390), use_container_width=True)

    c_left, c_right = st.columns(2)
    df_dur = query_df(
        f"""
        SELECT fc.Duree_Mois || ' mois' AS Duree,
               fc.Duree_Mois,
               COUNT(*) AS Nb_Credits,
               ROUND(100 * SUM(fc.Est_Defaut) / NULLIF(COUNT(*), 0), 2) AS Taux_Defaut_Pct
        FROM FAIT_CREDITS fc
        JOIN DIM_TEMPS t ON fc.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON fc.ID_Agence = a.ID_Agence
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY fc.Duree_Mois
        ORDER BY fc.Duree_Mois
        """
    )
    with c_left:
        fig_dur = px.bar(
            df_dur,
            x="DUREE",
            y="TAUX_DEFAUT_PCT",
            text="TAUX_DEFAUT_PCT",
            color_discrete_sequence=[AMBER],
            labels={"DUREE": "Durée du crédit", "TAUX_DEFAUT_PCT": "Taux de défaut (%)"},
            title="Taux de défaut (%) selon la durée du crédit",
        )
        fig_dur.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        st.plotly_chart(style_fig(fig_dur, height=340), use_container_width=True)

    df_stat = query_df(
        f"""
        SELECT fc.Statut, COUNT(*) AS Nb_Credits, ROUND(SUM(fc.Montant_Accorde)/1000000, 2) AS Montant_M
        FROM FAIT_CREDITS fc
        JOIN DIM_TEMPS t ON fc.ID_Temps = t.ID_Temps
        JOIN DIM_AGENCE a ON fc.ID_Agence = a.ID_Agence
        WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
        GROUP BY fc.Statut
        ORDER BY Nb_Credits DESC
        """
    )
    with c_right:
        fig_st = px.bar(
            df_stat,
            x="STATUT",
            y="NB_CREDITS",
            text="NB_CREDITS",
            color="STATUT",
            color_discrete_map={
                "En cours (OK)": SLATE,
                "Remboursé": TEAL,
                "En cours (Impayé)": AMBER,
                "Défaut": CRIMSON,
            },
            labels={"STATUT": "Statut du prêt", "NB_CREDITS": "Nombre de contrats"},
            title="Répartition du portefeuille par statut de remboursement",
        )
        fig_st.update_traces(textposition="outside")
        fig_st.update_layout(showlegend=False)
        st.plotly_chart(style_fig(fig_st, height=340), use_container_width=True)

# --- ONGLET 3 : AGENCES ---
with tab3:
    top_n = st.slider("Nombre d'agences à afficher dans le classement", min_value=5, max_value=20, value=10, step=1)
    ag_l, ag_r = st.columns(2)

    df_ag_cred = query_df(
        f"""
        SELECT * FROM (
            SELECT RANK() OVER (ORDER BY SUM(fc.Montant_Accorde) DESC) AS Rang,
                   a.Nom_Agence, a.Region,
                   COUNT(*) AS Nb_Credits,
                   ROUND(SUM(fc.Montant_Accorde)/1000000, 2) AS Montant_M,
                   ROUND(100 * SUM(fc.Est_Defaut)/NULLIF(COUNT(*), 0), 2) AS Taux_Defaut_Pct
            FROM FAIT_CREDITS fc
            JOIN DIM_TEMPS t ON fc.ID_Temps = t.ID_Temps
            JOIN DIM_AGENCE a ON fc.ID_Agence = a.ID_Agence
            WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
            GROUP BY a.Nom_Agence, a.Region
        ) WHERE Rang <= {top_n} ORDER BY Montant_M ASC
        """
    )
    with ag_l:
        fig_ac = px.bar(
            df_ag_cred,
            x="MONTANT_M",
            y="NOM_AGENCE",
            orientation="h",
            text="MONTANT_M",
            color_discrete_sequence=[TEAL],
            labels={"MONTANT_M": "Crédits accordés (M CZK)", "NOM_AGENCE": ""},
            title=f"Top {top_n} agences — Crédits accordés",
        )
        fig_ac.update_traces(texttemplate="%{text:.2f} M", textposition="outside")
        st.plotly_chart(style_fig(fig_ac, height=400), use_container_width=True)

    df_ag_tr = query_df(
        f"""
        SELECT * FROM (
            SELECT RANK() OVER (ORDER BY SUM(f.Montant) DESC) AS Rang,
                   a.Nom_Agence, a.Region,
                   COUNT(*) AS Nb_Transactions,
                   ROUND(SUM(f.Montant)/1000000, 2) AS Montant_M
            FROM FAIT_TRANSACTIONS f
            JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
            JOIN DIM_AGENCE a ON f.ID_Agence = a.ID_Agence
            WHERE t.Annee IN ({yr_in}) AND a.Region IN ({reg_in})
            GROUP BY a.Nom_Agence, a.Region
        ) WHERE Rang <= {top_n} ORDER BY Montant_M ASC
        """
    )
    with ag_r:
        fig_at = px.bar(
            df_ag_tr,
            x="MONTANT_M",
            y="NOM_AGENCE",
            orientation="h",
            text="MONTANT_M",
            color_discrete_sequence=[NAVY],
            labels={"MONTANT_M": "Volume transactions (M CZK)", "NOM_AGENCE": ""},
            title=f"Top {top_n} agences — Volume transactionnel",
        )
        fig_at.update_traces(texttemplate="%{text:.1f} M", textposition="outside")
        st.plotly_chart(style_fig(fig_at, height=400), use_container_width=True)

    st.markdown("#### Détail des agences classées (Crédits)")
    st.dataframe(
        df_ag_cred.sort_values("RANG").rename(
            columns={
                "RANG": "Rang",
                "NOM_AGENCE": "Agence",
                "REGION": "Région",
                "NB_CREDITS": "Nb Crédits",
                "MONTANT_M": "Montant (M CZK)",
                "TAUX_DEFAUT_PCT": "Taux Défaut (%)",
            }
        ),
        use_container_width=True,
        hide_index=True,
    )

# --- ONGLET 4 : EXPLORATEUR OLAP & SCHÉMA ORACLE ---
with tab4:
    st.markdown("#### Exécution en direct des requêtes OLAP (`sql/05_olap_queries.sql`)")
    olap_map = parse_olap_queries()
    selected_q = st.selectbox("Sélectionner une requête OLAP Oracle :", options=list(olap_map.keys()))

    with st.expander("Voir le code SQL Oracle exécuté", expanded=True):
        st.code(olap_map[selected_q], language="sql")

    df_olap = query_df(olap_map[selected_q])
    st.dataframe(df_olap, use_container_width=True, hide_index=True, height=340)

    st.divider()
    st.markdown("#### Métadonnées du Data Warehouse Oracle (`DW_BANQUE`)")
    m1, m2 = st.columns(2)
    with m1:
        df_counts = query_df(
            """
            SELECT 'FAIT_TRANSACTIONS' AS Table_DW, 'Fait' AS Type_Table, COUNT(*) AS Nb_Lignes FROM FAIT_TRANSACTIONS
            UNION ALL SELECT 'FAIT_CREDITS', 'Fait', COUNT(*) FROM FAIT_CREDITS
            UNION ALL SELECT 'DIM_TEMPS', 'Dimension', COUNT(*) FROM DIM_TEMPS
            UNION ALL SELECT 'DIM_CLIENT', 'Dimension', COUNT(*) FROM DIM_CLIENT
            UNION ALL SELECT 'DIM_COMPTE', 'Dimension', COUNT(*) FROM DIM_COMPTE
            UNION ALL SELECT 'DIM_AGENCE', 'Dimension', COUNT(*) FROM DIM_AGENCE
            UNION ALL SELECT 'DIM_TYPE_TRANSACTION', 'Dimension', COUNT(*) FROM DIM_TYPE_TRANSACTION
            UNION ALL SELECT 'DIM_TYPE_CREDIT', 'Dimension', COUNT(*) FROM DIM_TYPE_CREDIT
            """
        )
        st.dataframe(df_counts, use_container_width=True, hide_index=True)
    with m2:
        df_idx = query_df(
            """
            SELECT index_name AS Index_Bitmap, table_name AS Table_Cible, status AS Statut
            FROM user_indexes
            WHERE index_type = 'BITMAP'
            ORDER BY table_name, index_name
            """
        )
        st.dataframe(df_idx, use_container_width=True, hide_index=True)
