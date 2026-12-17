-- =============================================================================
-- 03_dw_schema.sql
-- Modèle en Constellation (Galaxy Schema) du Data Warehouse Bancaire
-- Dimensions : DIM_TEMPS, DIM_CLIENT, DIM_AGENCE, DIM_COMPTE,
--              DIM_TYPE_TRANSACTION, DIM_TYPE_CREDIT
-- Faits      : FAIT_TRANSACTIONS, FAIT_CREDITS
-- Index      : Index Bitmap sur les clés étrangères des tables de faits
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
    drop_if_exists('FAIT_TRANSACTIONS');
    drop_if_exists('FAIT_CREDITS');
    drop_if_exists('DIM_TYPE_CREDIT');
    drop_if_exists('DIM_TYPE_TRANSACTION');
    drop_if_exists('DIM_COMPTE');
    drop_if_exists('DIM_AGENCE');
    drop_if_exists('DIM_CLIENT');
    drop_if_exists('DIM_TEMPS');
END;
/

-- -----------------------------------------------------------------------------
-- 1. TABLES DE DIMENSIONS
-- -----------------------------------------------------------------------------

CREATE TABLE DIM_TEMPS (
    ID_Temps          NUMBER(8)      CONSTRAINT PK_DIM_TEMPS PRIMARY KEY,
    Date_Complete     DATE           NOT NULL,
    Annee             NUMBER(4)      NOT NULL,
    Trimestre         NUMBER(1)      NOT NULL,
    Mois              NUMBER(2)      NOT NULL,
    Nom_Mois          VARCHAR2(20)   NOT NULL,
    Jour              NUMBER(2)      NOT NULL,
    Jour_Semaine      VARCHAR2(20)   NOT NULL,
    Est_Weekend       NUMBER(1)      NOT NULL
);

CREATE TABLE DIM_AGENCE (
    ID_Agence         NUMBER         CONSTRAINT PK_DIM_AGENCE PRIMARY KEY,
    Nom_Agence        VARCHAR2(100)  NOT NULL,
    Region            VARCHAR2(100)  NOT NULL,
    Nb_Habitants      NUMBER,
    Salaire_Moyen     NUMBER(10, 2),
    Taux_Chomage      NUMBER(6, 2)
);

CREATE TABLE DIM_CLIENT (
    ID_Client         NUMBER         CONSTRAINT PK_DIM_CLIENT PRIMARY KEY,
    Date_Naissance    DATE,
    Sexe              VARCHAR2(1),
    Tranche_Age       VARCHAR2(25),
    ID_Agence         NUMBER
);

CREATE TABLE DIM_COMPTE (
    ID_Compte         NUMBER         CONSTRAINT PK_DIM_COMPTE PRIMARY KEY,
    ID_Agence         NUMBER,
    Frequence_Releve  VARCHAR2(50),
    Date_Ouverture    DATE,
    Possede_Carte     VARCHAR2(3),
    Type_Carte        VARCHAR2(30)
);

CREATE TABLE DIM_TYPE_TRANSACTION (
    ID_Type_Trans     NUMBER         CONSTRAINT PK_DIM_TYPE_TRANS PRIMARY KEY,
    Type_Transaction  VARCHAR2(30)   NOT NULL,
    Operation         VARCHAR2(60)   NOT NULL,
    Categorie_Motif   VARCHAR2(60)   NOT NULL
);

CREATE TABLE DIM_TYPE_CREDIT (
    ID_Type_Credit    NUMBER         CONSTRAINT PK_DIM_TYPE_CREDIT PRIMARY KEY,
    Duree_Mois        NUMBER(3)      NOT NULL,
    Categorie_Duree   VARCHAR2(30)   NOT NULL,
    Tranche_Montant   VARCHAR2(30)   NOT NULL
);

-- -----------------------------------------------------------------------------
-- 2. TABLES DE FAITS
-- -----------------------------------------------------------------------------

CREATE TABLE FAIT_TRANSACTIONS (
    ID_Transaction    NUMBER         CONSTRAINT PK_FAIT_TRANS PRIMARY KEY,
    ID_Temps          NUMBER(8)      NOT NULL,
    ID_Client         NUMBER         NOT NULL,
    ID_Compte         NUMBER         NOT NULL,
    ID_Agence         NUMBER         NOT NULL,
    ID_Type_Trans     NUMBER         NOT NULL,
    Montant           NUMBER(14, 2)  NOT NULL,
    Solde_Apres       NUMBER(14, 2),
    CONSTRAINT FK_FTRANS_TEMPS   FOREIGN KEY (ID_Temps)      REFERENCES DIM_TEMPS(ID_Temps),
    CONSTRAINT FK_FTRANS_CLIENT  FOREIGN KEY (ID_Client)     REFERENCES DIM_CLIENT(ID_Client),
    CONSTRAINT FK_FTRANS_COMPTE  FOREIGN KEY (ID_Compte)     REFERENCES DIM_COMPTE(ID_Compte),
    CONSTRAINT FK_FTRANS_AGENCE  FOREIGN KEY (ID_Agence)     REFERENCES DIM_AGENCE(ID_Agence),
    CONSTRAINT FK_FTRANS_TYPE    FOREIGN KEY (ID_Type_Trans) REFERENCES DIM_TYPE_TRANSACTION(ID_Type_Trans)
);

CREATE TABLE FAIT_CREDITS (
    ID_Credit         NUMBER         CONSTRAINT PK_FAIT_CREDITS PRIMARY KEY,
    ID_Temps          NUMBER(8)      NOT NULL,
    ID_Client         NUMBER         NOT NULL,
    ID_Compte         NUMBER         NOT NULL,
    ID_Agence         NUMBER         NOT NULL,
    ID_Type_Credit    NUMBER         NOT NULL,
    Montant_Accorde   NUMBER(14, 2)  NOT NULL,
    Duree_Mois        NUMBER(3)      NOT NULL,
    Paiement_Mensuel  NUMBER(12, 2)  NOT NULL,
    Statut            VARCHAR2(30)   NOT NULL,
    Est_Defaut        NUMBER(1)      NOT NULL,
    CONSTRAINT FK_FCRED_TEMPS    FOREIGN KEY (ID_Temps)       REFERENCES DIM_TEMPS(ID_Temps),
    CONSTRAINT FK_FCRED_CLIENT   FOREIGN KEY (ID_Client)      REFERENCES DIM_CLIENT(ID_Client),
    CONSTRAINT FK_FCRED_COMPTE   FOREIGN KEY (ID_Compte)      REFERENCES DIM_COMPTE(ID_Compte),
    CONSTRAINT FK_FCRED_AGENCE   FOREIGN KEY (ID_Agence)      REFERENCES DIM_AGENCE(ID_Agence),
    CONSTRAINT FK_FCRED_TYPE     FOREIGN KEY (ID_Type_Credit) REFERENCES DIM_TYPE_CREDIT(ID_Type_Credit)
);

-- -----------------------------------------------------------------------------
-- 3. INDEX BITMAP SUR LES CLÉS ÉTRANGÈRES DES TABLES DE FAITS
-- -----------------------------------------------------------------------------

CREATE BITMAP INDEX BMX_FTRANS_TEMPS  ON FAIT_TRANSACTIONS(ID_Temps);
CREATE BITMAP INDEX BMX_FTRANS_CLIENT ON FAIT_TRANSACTIONS(ID_Client);
CREATE BITMAP INDEX BMX_FTRANS_COMPTE ON FAIT_TRANSACTIONS(ID_Compte);
CREATE BITMAP INDEX BMX_FTRANS_AGENCE ON FAIT_TRANSACTIONS(ID_Agence);
CREATE BITMAP INDEX BMX_FTRANS_TYPE   ON FAIT_TRANSACTIONS(ID_Type_Trans);

CREATE BITMAP INDEX BMX_FCRED_TEMPS   ON FAIT_CREDITS(ID_Temps);
CREATE BITMAP INDEX BMX_FCRED_CLIENT  ON FAIT_CREDITS(ID_Client);
CREATE BITMAP INDEX BMX_FCRED_COMPTE  ON FAIT_CREDITS(ID_Compte);
CREATE BITMAP INDEX BMX_FCRED_AGENCE  ON FAIT_CREDITS(ID_Agence);
CREATE BITMAP INDEX BMX_FCRED_TYPE    ON FAIT_CREDITS(ID_Type_Credit);
CREATE BITMAP INDEX BMX_FCRED_DEFAUT  ON FAIT_CREDITS(Est_Defaut);
