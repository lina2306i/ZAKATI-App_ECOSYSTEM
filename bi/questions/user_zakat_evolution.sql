-- Dashboard Utilisateur (bi_synth) : Évolution annuelle de la Zakat synthétique par profil
SELECT
    z.year AS annee,
    u.profile AS profil,
    COUNT(*) AS nb_dossiers,
    ROUND(SUM(z.zakat_due_tnd), 3) AS zakat_totale_tnd
FROM bi_synth.zakat_history z
JOIN bi_synth.users u ON u.user_id = z.user_id
GROUP BY z.year, u.profile
ORDER BY z.year, u.profile;
