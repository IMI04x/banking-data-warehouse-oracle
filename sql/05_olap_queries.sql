-- =============================================================================
-- 05_olap_queries.sql
-- Requêtes analytiques OLAP Oracle (ROLLUP, CUBE, RANK() OVER)
-- Exécuté sur le schéma DW_BANQUE
-- =============================================================================

-- [QUERY: 01_transactions_rollup_temps_type]
-- 1. Volume et montant des transactions par année, trimestre et type (GROUP BY ROLLUP)
SELECT
    CASE WHEN GROUPING(t.Annee) = 1 THEN 'TOTAL GÉNÉRAL' ELSE TO_CHAR(t.Annee) END AS Annee,
    CASE WHEN GROUPING(t.Trimestre) = 1 THEN 'Tous trimestres' ELSE 'T' || TO_CHAR(t.Trimestre) END AS Trimestre,
    CASE WHEN GROUPING(tt.Type_Transaction) = 1 THEN 'Tous types' ELSE tt.Type_Transaction END AS Type_Transaction,
    COUNT(*) AS Nb_Transactions,
    ROUND(SUM(f.Montant), 2) AS Montant_Total,
    ROUND(AVG(f.Montant), 2) AS Montant_Moyen
FROM FAIT_TRANSACTIONS f
JOIN DIM_TEMPS t ON f.ID_Temps = t.ID_Temps
JOIN DIM_TYPE_TRANSACTION tt ON f.ID_Type_Trans = tt.ID_Type_Trans
GROUP BY ROLLUP(t.Annee, t.Trimestre, tt.Type_Transaction)
ORDER BY GROUPING(t.Annee), t.Annee, GROUPING(t.Trimestre), t.Trimestre, GROUPING(tt.Type_Transaction), tt.Type_Transaction;

-- [QUERY: 02_transactions_cube_region_operation]
-- 2. Analyse multidimensionnelle des transactions par région et opération (GROUP BY CUBE)
SELECT
    CASE WHEN GROUPING(ag.Region) = 1 THEN 'TOUTES RÉGIONS' ELSE ag.Region END AS Region,
    CASE WHEN GROUPING(tt.Operation) = 1 THEN 'TOUTES OPÉRATIONS' ELSE tt.Operation END AS Operation,
    COUNT(*) AS Nb_Transactions,
    ROUND(SUM(f.Montant), 2) AS Montant_Total,
    ROUND(AVG(f.Montant), 2) AS Montant_Moyen
FROM FAIT_TRANSACTIONS f
JOIN DIM_AGENCE ag ON f.ID_Agence = ag.ID_Agence
JOIN DIM_TYPE_TRANSACTION tt ON f.ID_Type_Trans = tt.ID_Type_Trans
GROUP BY CUBE(ag.Region, tt.Operation)
ORDER BY GROUPING(ag.Region), ag.Region, GROUPING(tt.Operation), Montant_Total DESC;

-- [QUERY: 03_credits_defaut_region_duree]
-- 3. Volume de crédits et taux de défaut (%) par région et durée du crédit (GROUP BY ROLLUP)
SELECT
    CASE WHEN GROUPING(ag.Region) = 1 THEN 'TOTAL GÉNÉRAL' ELSE ag.Region END AS Region,
    CASE WHEN GROUPING(fc.Duree_Mois) = 1 THEN 'Toutes durées' ELSE TO_CHAR(fc.Duree_Mois) || ' mois' END AS Duree,
    COUNT(*) AS Nb_Credits,
    ROUND(SUM(fc.Montant_Accorde), 2) AS Montant_Total_Accorde,
    SUM(fc.Est_Defaut) AS Nb_Defauts,
    ROUND(100 * SUM(fc.Est_Defaut) / NULLIF(COUNT(*), 0), 2) AS Taux_Defaut_Pct
FROM FAIT_CREDITS fc
JOIN DIM_AGENCE ag ON fc.ID_Agence = ag.ID_Agence
GROUP BY ROLLUP(ag.Region, fc.Duree_Mois)
ORDER BY GROUPING(ag.Region), ag.Region, GROUPING(fc.Duree_Mois), fc.Duree_Mois;

-- [QUERY: 04_top5_agences_credits]
-- 4. Top 5 des agences par montant total de crédits accordés (RANK() OVER)
SELECT *
FROM (
    SELECT
        RANK() OVER (ORDER BY SUM(fc.Montant_Accorde) DESC) AS Rang,
        ag.Nom_Agence,
        ag.Region,
        COUNT(*) AS Nb_Credits,
        ROUND(SUM(fc.Montant_Accorde), 2) AS Montant_Total_Credits,
        ROUND(AVG(fc.Montant_Accorde), 2) AS Montant_Moyen_Credit,
        ROUND(100 * SUM(fc.Est_Defaut) / NULLIF(COUNT(*), 0), 2) AS Taux_Defaut_Pct
    FROM FAIT_CREDITS fc
    JOIN DIM_AGENCE ag ON fc.ID_Agence = ag.ID_Agence
    GROUP BY ag.Nom_Agence, ag.Region
)
WHERE Rang <= 5
ORDER BY Rang;

-- [QUERY: 05_top5_agences_transactions]
-- 5. Top 5 des agences par volume et montant total de transactions (RANK() OVER)
SELECT *
FROM (
    SELECT
        RANK() OVER (ORDER BY SUM(f.Montant) DESC) AS Rang,
        ag.Nom_Agence,
        ag.Region,
        COUNT(*) AS Nb_Transactions,
        ROUND(SUM(f.Montant), 2) AS Montant_Total_Trans,
        ROUND(AVG(f.Montant), 2) AS Montant_Moyen_Trans
    FROM FAIT_TRANSACTIONS f
    JOIN DIM_AGENCE ag ON f.ID_Agence = ag.ID_Agence
    GROUP BY ag.Nom_Agence, ag.Region
)
WHERE Rang <= 5
ORDER BY Rang;
