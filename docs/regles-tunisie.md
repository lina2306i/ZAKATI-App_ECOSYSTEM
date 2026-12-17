# Matrice des règles de zakat — Tunisie (1448 H)

> Source de vérité runtime : [Zakati API `tn.json`](https://lina2306i.github.io/zakati-api/data/1448/tn.json)  
> Tout champ non validé reste `to_validate` — l'application ne doit jamais inventer une règle.

| Actif / sujet | Règle | Méthode | Source | Statut |
|---|---|---|---|---|
| Nisab or | 85 g d'or pur (24K) | Équivalent monétaire au cours local | Diwan de l'Ifta / CDN Zakati API | `validé` |
| Nisab argent | 595 g | Référence classique | CDN Zakati API `tn.json` | `validé` |
| Nisab cash 1448 H | **34 369,356 TND** | Valeur de 85 g d'or en TND | Annonce Diwan / [tn.json](https://lina2306i.github.io/zakati-api/data/1448/tn.json) | `validé` |
| Taux zakat al-mal | 2,5 % | Assiette nette × 0,025 | Consensus malékite / CDN | `validé` |
| Hawl | 1 année lunaire révolue | Possession continue du nisab | Fiqh classique | `validé` |
| Or conservé (lingots / pièces) | Zakatable dès nisab | Poids × cours | CDN | `validé` |
| Bijoux portés | Distinction porté / conservé | Usage local ; détail *'Uruf* Maghreb | À confirmer expert | `to_validate` |
| Dettes exigibles | Déductibles de l'assiette | Dettes à court terme dues | Pratique malékite courante | `to_validate` |
| Salaire / revenus | Non zakatable tant que non épargnés | Seule l'épargne/actifs au hawl | À confirmer expert | `to_validate` |
| Prix de l'or (TND) | Cours local pour conversion | Marché / annonce officielle annuelle | Diwan + marché | `validé` (via nisab cash) |
| Zakat al-Fitr 1448 | 2 TND / personne | Sa'a en numéraire (malékite) | Diwan de l'Ifta | `validé` |

## Avertissement éthique

Chaque résultat affiché dans Zakati doit rappeler : **« Cet outil n'est pas un mufti et ne remplace pas un avis religieux personnalisé. »**

## Validation religieuse

- [ ] Contact documenté auprès d'un expert / Diwan (date, canal, réponse).
- [ ] Relecture des cas de référence (`docs/cas-de-reference.md`).
