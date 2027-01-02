# Data Card — Zakati Synthétique (Sprint 13)

> **DONNÉES SYNTHÉTIQUES UNIQUEMENT** — Aucune donnée personnelle ni bancaire réelle.

- **Seed :** `42`
- **Utilisateurs :** `300` (profils : `particulier`, `famille`, `freelance`, `agriculteur`, `petite_entreprise`)
- **Horizon :** `36` mois (à partir de `2024-01`, saisonnalité Ramadan/rentrée, inflation 6 %/an)
- **Hash SHA-256 du jeu :** `2322f76d644667eeb69058b41aa72ccca5b7cbc7d912911162cd88dface259b8`
- **Volumes :**
  - `users.csv` : 300
  - `incomes.csv` : 10800
  - `expenses.csv` : 48448
  - `net_worth_monthly.csv` : 10800
  - `zakat_history.csv` : 900
  - `anomalies.csv` : 743

## Limites
- Les montants et libellés sont générés statistiquement (log-normal + bruit/fautes FR/AR/EN) pour entraîner et tester les pipelines BI/ML sans exposer de données réelles.
- Les profils `agriculteur` et `petite_entreprise` conservent le statut `to_validate` (aucune règle religieuse nouvelle inventée).
