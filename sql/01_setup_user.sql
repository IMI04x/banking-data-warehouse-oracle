-- =============================================================================
-- 01_setup_user.sql
-- Création idempotente du schéma applicatif DW_BANQUE et attribution des droits
-- Exécuté en tant que SYSTEM sur le PDB FREEPDB1
-- =============================================================================

DECLARE
    v_count NUMBER;
BEGIN
    SELECT COUNT(*) INTO v_count
    FROM dba_users
    WHERE username = 'DW_BANQUE';

    IF v_count = 0 THEN
        EXECUTE IMMEDIATE '
            CREATE USER DW_BANQUE IDENTIFIED BY DwBanque123
            DEFAULT TABLESPACE USERS
            TEMPORARY TABLESPACE TEMP
            QUOTA UNLIMITED ON USERS
        ';
        DBMS_OUTPUT.PUT_LINE('Utilisateur DW_BANQUE créé avec succès.');
    ELSE
        DBMS_OUTPUT.PUT_LINE('Utilisateur DW_BANQUE existe déjà.');
    END IF;

    EXECUTE IMMEDIATE 'GRANT CONNECT, RESOURCE, UNLIMITED TABLESPACE TO DW_BANQUE';
    EXECUTE IMMEDIATE 'GRANT CREATE VIEW, CREATE MATERIALIZED VIEW TO DW_BANQUE';
END;
/
