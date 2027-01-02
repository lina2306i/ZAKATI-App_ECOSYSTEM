-- Dashboard Utilisateur (bi_synth) : Revenus vs Dépenses mensuels synthétiques
SELECT
    i.ym AS mois,
    ROUND(AVG(i.amount_tnd), 3) AS revenu_moyen_tnd,
    ROUND(COALESCE(AVG(e.month_exp), 0), 3) AS depense_moyenne_tnd
FROM bi_synth.incomes i
LEFT JOIN (
    SELECT user_id, ym, SUM(amount_tnd) AS month_exp
    FROM bi_synth.expenses
    GROUP BY user_id, ym
) e ON e.user_id = i.user_id AND e.ym = i.ym
GROUP BY i.ym
ORDER BY i.ym;
