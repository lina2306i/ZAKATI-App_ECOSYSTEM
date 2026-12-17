# Cas de référence — calculs Tunisie 1448 H

Nisab cash de référence : **34 369,356 TND** · Taux : **2,5 %**  
Source : [Zakati API tn.json](https://lina2306i.github.io/zakati-api/data/1448/tn.json)

| # | Situation | Assiette nette | ≥ Nisab ? | Zakat due | Notes |
|---|---|---|---|---|---|
| 1 | 10 000 TND cash seul | 10 000 | Non | 0 | Sous le nisab |
| 2 | 40 000 TND cash | 40 000 | Oui | 1 000 | 40000 × 0,025 |
| 3 | 50 000 TND − 5 000 dettes exigibles | 45 000 | Oui | 1 125 | Déduction dette (hypothèse `to_validate`) |
| 4 | 100 g or conservé @ 404,345 TND/g | 40 434,5 | Oui | 1 010,863 | Cours implicite du nisab (34369.356/85) |
| 5 | 20 000 cash + 50 g or @ 404,345 | 40 217,25 | Oui | 1 005,431 | Multi-actifs |
| 6 | Exactement 34 369,356 TND | 34 369,356 | Oui (seuil) | 859,234 | Cas limite nisab |

Formule : `montant_zakat = assiette_nette × 0.025` si `assiette_nette >= nisab_cash`, sinon `0`.

Ces cas serviront de tests unitaires du `zakat_engine` (Sprint 3).
