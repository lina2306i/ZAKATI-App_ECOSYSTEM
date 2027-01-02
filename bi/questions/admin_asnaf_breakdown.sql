-- Dashboard Admin (bi) : Répartition Zakat par Asnaf anonymisée (k >= 5)
SELECT
    asnaf_code,
    asnaf_nom,
    nb_individus,
    total_alloue
FROM bi.v_zakat_par_asnaf
ORDER BY total_alloue DESC;
