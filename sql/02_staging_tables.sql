-- =============================================================================
-- 02_staging_tables.sql
-- Tables de staging (STG_) reflétant les fichiers CSV nettoyés (/data/cleaned/)
-- Exécuté en tant que DW_BANQUE
-- =============================================================================

DECLARE
    PROCEDURE drop_if_exists(p_table VARCHAR2) IS
    BEGIN
        EXECUTE IMMEDIATE 'DROP TABLE ' || p_table || ' CASCADE CONSTRAINTS PURGE';
    EXCEPTION
        WHEN OTHERS THEN
            IF SQLCODE != -942 THEN
                RAISE;
            END IF;
    END;
BEGIN
    drop_if_exists('STG_TRANSACTION');
    drop_if_exists('STG_CREDIT');
    drop_if_exists('STG_ORDRE');
    drop_if_exists('STG_CARTE');
    drop_if_exists('STG_DISP');
    drop_if_exists('STG_COMPTE');
    drop_if_exists('STG_CLIENT');
    drop_if_exists('STG_DISTRICT');
END;
/

CREATE TABLE STG_DISTRICT (
    district_id       NUMBER PRIMARY KEY,
    nom_district      VARCHAR2(100),
    region            VARCHAR2(100),
    nb_habitants      NUMBER,
    salaire_moyen     NUMBER(10, 2),
    taux_chomage_95   NUMBER(6, 2),
    taux_chomage_96   NUMBER(6, 2),
    nb_entrepreneurs  NUMBER,
    nb_crimes_95      NUMBER,
    nb_crimes_96      NUMBER
);

CREATE TABLE STG_CLIENT (
    client_id         NUMBER PRIMARY KEY,
    date_naissance    DATE,
    sexe              VARCHAR2(1),
    district_id       NUMBER
);

CREATE TABLE STG_COMPTE (
    account_id        NUMBER PRIMARY KEY,
    district_id       NUMBER,
    frequence         VARCHAR2(50),
    date_ouverture    DATE
);

CREATE TABLE STG_DISP (
    disp_id           NUMBER PRIMARY KEY,
    client_id         NUMBER,
    account_id        NUMBER,
    type_disp         VARCHAR2(30)
);

CREATE TABLE STG_CARTE (
    card_id           NUMBER PRIMARY KEY,
    disp_id           NUMBER,
    type_carte        VARCHAR2(30),
    date_emission     DATE
);

CREATE TABLE STG_ORDRE (
    order_id          NUMBER PRIMARY KEY,
    account_id        NUMBER,
    banque_dest       VARCHAR2(10),
    compte_dest       VARCHAR2(30),
    montant           NUMBER(14, 2),
    motif             VARCHAR2(60)
);

CREATE TABLE STG_CREDIT (
    loan_id           NUMBER PRIMARY KEY,
    account_id        NUMBER,
    date_credit       DATE,
    montant           NUMBER(14, 2),
    duree_mois        NUMBER(3),
    paiement_mensuel  NUMBER(12, 2),
    statut_code       VARCHAR2(5),
    statut_libelle    VARCHAR2(30),
    est_defaut        NUMBER(1)
);

CREATE TABLE STG_TRANSACTION (
    trans_id          NUMBER PRIMARY KEY,
    account_id        NUMBER,
    date_trans        DATE,
    type_trans        VARCHAR2(30),
    operation         VARCHAR2(60),
    montant           NUMBER(14, 2),
    solde_apres       NUMBER(14, 2),
    k_symbol          VARCHAR2(60),
    banque            VARCHAR2(10),
    compte_partenaire VARCHAR2(30)
);
