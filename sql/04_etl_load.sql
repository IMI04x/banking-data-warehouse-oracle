-- =============================================================================
-- 04_etl_load.sql
-- Alimentation du Data Warehouse (Dimensions puis Faits) depuis les tables STG_
-- Exécuté en tant que DW_BANQUE après le chargement des CSV nettoyés
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 0. Nettoyage idempotent des tables cibles (Faits avant Dimensions)
-- -----------------------------------------------------------------------------
DELETE FROM FAIT_TRANSACTIONS;
DELETE FROM FAIT_CREDITS;
DELETE FROM DIM_TYPE_CREDIT;
DELETE FROM DIM_TYPE_TRANSACTION;
DELETE FROM DIM_COMPTE;
DELETE FROM DIM_CLIENT;
DELETE FROM DIM_AGENCE;
DELETE FROM DIM_TEMPS;
COMMIT;

-- -----------------------------------------------------------------------------
-- 1. DIM_AGENCE (issue de STG_DISTRICT)
-- -----------------------------------------------------------------------------
INSERT INTO DIM_AGENCE (
    ID_Agence, Nom_Agence, Region, Nb_Habitants, Salaire_Moyen, Taux_Chomage
)
SELECT
    d.district_id,
    d.nom_district,
    d.region,
    d.nb_habitants,
    d.salaire_moyen,
    NVL(d.taux_chomage_96, d.taux_chomage_95)
FROM STG_DISTRICT d;

-- -----------------------------------------------------------------------------
-- 2. DIM_CLIENT
-- -----------------------------------------------------------------------------
INSERT INTO DIM_CLIENT (
    ID_Client, Date_Naissance, Sexe, Tranche_Age, ID_Agence
)
SELECT
    c.client_id,
    c.date_naissance,
    c.sexe,
    CASE
        WHEN MONTHS_BETWEEN(DATE '2024-01-01', c.date_naissance) / 12 < 25 THEN 'Moins de 25 ans'
        WHEN MONTHS_BETWEEN(DATE '2024-01-01', c.date_naissance) / 12 < 35 THEN '25 - 34 ans'
        WHEN MONTHS_BETWEEN(DATE '2024-01-01', c.date_naissance) / 12 < 50 THEN '35 - 49 ans'
        WHEN MONTHS_BETWEEN(DATE '2024-01-01', c.date_naissance) / 12 < 65 THEN '50 - 64 ans'
        ELSE '65 ans et plus'
    END,
    c.district_id
FROM STG_CLIENT c;

-- -----------------------------------------------------------------------------
-- 3. DIM_COMPTE (enrichi avec la présence de carte via STG_DISP + STG_CARTE)
-- -----------------------------------------------------------------------------
INSERT INTO DIM_COMPTE (
    ID_Compte, ID_Agence, Frequence_Releve, Date_Ouverture, Possede_Carte, Type_Carte
)
SELECT
    a.account_id,
    a.district_id,
    a.frequence,
    a.date_ouverture,
    CASE WHEN MAX(ca.card_id) IS NOT NULL THEN 'Oui' ELSE 'Non' END,
    NVL(MAX(ca.type_carte), 'Aucune')
FROM STG_COMPTE a
LEFT JOIN STG_DISP dp ON dp.account_id = a.account_id
LEFT JOIN STG_CARTE ca ON ca.disp_id = dp.disp_id
GROUP BY a.account_id, a.district_id, a.frequence, a.date_ouverture;

-- -----------------------------------------------------------------------------
-- 4. DIM_TYPE_TRANSACTION
-- -----------------------------------------------------------------------------
INSERT INTO DIM_TYPE_TRANSACTION (
    ID_Type_Trans, Type_Transaction, Operation, Categorie_Motif
)
SELECT
    ROW_NUMBER() OVER (ORDER BY type_trans, operation, k_symbol) AS ID_Type_Trans,
    type_trans,
    operation,
    k_symbol
FROM (
    SELECT DISTINCT
        NVL(type_trans, 'Inconnu') AS type_trans,
        NVL(operation, 'Paiement') AS operation,
        NVL(k_symbol, 'Non spécifié') AS k_symbol
    FROM STG_TRANSACTION
);

-- -----------------------------------------------------------------------------
-- 5. DIM_TYPE_CREDIT
-- -----------------------------------------------------------------------------
INSERT INTO DIM_TYPE_CREDIT (
    ID_Type_Credit, Duree_Mois, Categorie_Duree, Tranche_Montant
)
SELECT
    ROW_NUMBER() OVER (ORDER BY duree_mois, tranche_montant) AS ID_Type_Credit,
    duree_mois,
    CASE
        WHEN duree_mois <= 12 THEN 'Court terme (<= 12 mois)'
        WHEN duree_mois <= 36 THEN 'Moyen terme (24-36 mois)'
        ELSE 'Long terme (48-60 mois)'
    END AS categorie_duree,
    tranche_montant
FROM (
    SELECT DISTINCT
        duree_mois,
        CASE
            WHEN montant < 50000  THEN 'Petit (< 50k)'
            WHEN montant < 150000 THEN 'Moyen (50k - 150k)'
            WHEN montant < 300000 THEN 'Élevé (150k - 300k)'
            ELSE 'Très élevé (>= 300k)'
        END AS tranche_montant
    FROM STG_CREDIT
);

-- -----------------------------------------------------------------------------
-- 6. DIM_TEMPS (toutes les dates distinctes des transactions, crédits et comptes)
-- -----------------------------------------------------------------------------
INSERT INTO DIM_TEMPS (
    ID_Temps, Date_Complete, Annee, Trimestre, Mois, Nom_Mois, Jour, Jour_Semaine, Est_Weekend
)
SELECT
    TO_NUMBER(TO_CHAR(dt, 'YYYYMMDD')) AS ID_Temps,
    dt AS Date_Complete,
    EXTRACT(YEAR FROM dt) AS Annee,
    TO_NUMBER(TO_CHAR(dt, 'Q')) AS Trimestre,
    EXTRACT(MONTH FROM dt) AS Mois,
    CASE EXTRACT(MONTH FROM dt)
        WHEN 1  THEN 'Janvier'
        WHEN 2  THEN 'Février'
        WHEN 3  THEN 'Mars'
        WHEN 4  THEN 'Avril'
        WHEN 5  THEN 'Mai'
        WHEN 6  THEN 'Juin'
        WHEN 7  THEN 'Juillet'
        WHEN 8  THEN 'Août'
        WHEN 9  THEN 'Septembre'
        WHEN 10 THEN 'Octobre'
        WHEN 11 THEN 'Novembre'
        WHEN 12 THEN 'Décembre'
    END AS Nom_Mois,
    EXTRACT(DAY FROM dt) AS Jour,
    CASE TO_CHAR(dt, 'D')
        WHEN '1' THEN 'Dimanche'
        WHEN '2' THEN 'Lundi'
        WHEN '3' THEN 'Mardi'
        WHEN '4' THEN 'Mercredi'
        WHEN '5' THEN 'Jeudi'
        WHEN '6' THEN 'Vendredi'
        WHEN '7' THEN 'Samedi'
    END AS Jour_Semaine,
    CASE WHEN TO_CHAR(dt, 'DY', 'NLS_DATE_LANGUAGE=ENGLISH') IN ('SAT', 'SUN') THEN 1 ELSE 0 END AS Est_Weekend
FROM (
    SELECT DISTINCT TRUNC(date_trans) AS dt FROM STG_TRANSACTION WHERE date_trans IS NOT NULL
    UNION
    SELECT DISTINCT TRUNC(date_credit) AS dt FROM STG_CREDIT WHERE date_credit IS NOT NULL
    UNION
    SELECT DISTINCT TRUNC(date_ouverture) AS dt FROM STG_COMPTE WHERE date_ouverture IS NOT NULL
);

COMMIT;

-- -----------------------------------------------------------------------------
-- 7. FAIT_CREDITS
-- -----------------------------------------------------------------------------
INSERT INTO FAIT_CREDITS (
    ID_Credit, ID_Temps, ID_Client, ID_Compte, ID_Agence, ID_Type_Credit,
    Montant_Accorde, Duree_Mois, Paiement_Mensuel, Statut, Est_Defaut
)
SELECT
    l.loan_id,
    TO_NUMBER(TO_CHAR(TRUNC(l.date_credit), 'YYYYMMDD')),
    dp.client_id,
    l.account_id,
    a.district_id,
    dtc.ID_Type_Credit,
    l.montant,
    l.duree_mois,
    l.paiement_mensuel,
    l.statut_libelle,
    l.est_defaut
FROM STG_CREDIT l
JOIN STG_COMPTE a
    ON a.account_id = l.account_id
JOIN STG_DISP dp
    ON dp.account_id = l.account_id AND dp.type_disp = 'OWNER'
JOIN DIM_TYPE_CREDIT dtc
    ON dtc.Duree_Mois = l.duree_mois
   AND dtc.Tranche_Montant = CASE
            WHEN l.montant < 50000  THEN 'Petit (< 50k)'
            WHEN l.montant < 150000 THEN 'Moyen (50k - 150k)'
            WHEN l.montant < 300000 THEN 'Élevé (150k - 300k)'
            ELSE 'Très élevé (>= 300k)'
        END;

COMMIT;

-- -----------------------------------------------------------------------------
-- 8. FAIT_TRANSACTIONS
-- -----------------------------------------------------------------------------
INSERT /*+ APPEND */ INTO FAIT_TRANSACTIONS (
    ID_Transaction, ID_Temps, ID_Client, ID_Compte, ID_Agence, ID_Type_Trans,
    Montant, Solde_Apres
)
SELECT
    t.trans_id,
    TO_NUMBER(TO_CHAR(TRUNC(t.date_trans), 'YYYYMMDD')),
    dp.client_id,
    t.account_id,
    a.district_id,
    dtt.ID_Type_Trans,
    t.montant,
    t.solde_apres
FROM STG_TRANSACTION t
JOIN STG_COMPTE a
    ON a.account_id = t.account_id
JOIN STG_DISP dp
    ON dp.account_id = t.account_id AND dp.type_disp = 'OWNER'
JOIN DIM_TYPE_TRANSACTION dtt
    ON dtt.Type_Transaction = NVL(t.type_trans, 'Inconnu')
   AND dtt.Operation        = NVL(t.operation, 'Paiement')
   AND dtt.Categorie_Motif  = NVL(t.k_symbol, 'Non spécifié');

COMMIT;
