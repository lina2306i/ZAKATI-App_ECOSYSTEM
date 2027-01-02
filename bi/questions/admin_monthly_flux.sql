-- Dashboard Admin (bi) : Flux mensuels anonymisés (k >= 5)
SELECT
    mois,
    type_flux,
    categorie,
    nb_individus,
    total_montant
FROM bi.v_revenus_depenses_mensuels
ORDER BY mois DESC, type_flux;
