# Guide BI & Metabase — Zakati (Sprint 13)

> **100 % gratuit & local** · Aucune donnée personnelle ni iframe de données réelles exposée.

## 1. Prérequis & démarrage

1. Appliquer la migration Alembic `0008` (schéma `bi` avec vues anonymisées `k >= 5`) :
   ```powershell
   docker compose exec -T api alembic upgrade head
   ```
2. Charger les données synthétiques dans le schéma `bi_synth` (idempotent) :
   ```powershell
   python ml/scripts/load_synth_to_pg.py
   ```
3. Créer le rôle lecture seule `metabase_ro` (mot de passe fourni en paramètre, jamais dans le dépôt) :
   ```powershell
   psql -U zakati -d zakati -v metabase_ro_password="'<VOTRE_MOT_DE_PASSE>'" -f scripts/bi_setup.sql
   ```
4. Lancer Metabase (profil `bi`, port `3000`) :
   ```powershell
   docker compose --profile bi up -d metabase
   ```

## 2. Connexion Metabase

- Ouvrir `http://localhost:3000`.
- Ajouter une source **PostgreSQL** :
  - Host : `db` (depuis Docker) ou `localhost`
  - Port : `5432`, Base : `zakati`
  - Utilisateur : `metabase_ro` (lecture seule sur `bi` et `bi_synth` uniquement).

## 3. Les deux dashboards

1. **Dashboard Utilisateur (sur `bi_synth`)** :
   - Requêtes versionnées : [user_cashflow.sql](../bi/questions/user_cashflow.sql), [user_zakat_evolution.sql](../bi/questions/user_zakat_evolution.sql).
2. **Dashboard Admin (sur `bi`)** :
   - Requêtes versionnées : [admin_monthly_flux.sql](../bi/questions/admin_monthly_flux.sql), [admin_asnaf_breakdown.sql](../bi/questions/admin_asnaf_breakdown.sql).
   - Note : l'export/import natif de dashboards complets en JSON n'est pas garanti dans Metabase OSS gratuit (`to_verify`) ; les requêtes SQL sont donc versionnées dans `bi/questions/*.sql`.
   - Accès depuis `/admin` via un **lien externe simple** (aucun `<iframe>` embarquant des données réelles).
