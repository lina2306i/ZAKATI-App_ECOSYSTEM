# ZAKATI_ECOSYSTEM

[![CI](https://github.com/lina2306i/ZAKATI-App_ECOSYSTEM/actions/workflows/ci.yml/badge.svg)](https://github.com/lina2306i/ZAKATI-App_ECOSYSTEM/actions/workflows/ci.yml)

Écosystème financier éthique multi-pays propulsé par un moteur de règles, un assistant RAG et une API FastAPI.

**Données officielles :** [zakati-api](https://github.com/lina2306i/zakati-api) (CDN GitHub Pages)  
**Backlog MVP :** voir les [Issues](https://github.com/lina2306i/ZAKATI-App_ECOSYSTEM/issues) (Sprint 0 / Sprint 1 en premier).

## Stack

| Couche | Techno |
|---|---|
| API | FastAPI (Python 3.11) |
| DB | PostgreSQL 16 + Alembic |
| Cache | Redis 7 |
| Frontend | React + Vite + Tailwind |
| Règles | Zakati API CDN |

## Démarrage rapide

```bash
cp .env.example .env
docker compose up --build db redis api
# API : http://localhost:8000/health
# Docs : http://localhost:8000/docs

# Frontend (optionnel) :
docker compose --profile full up --build frontend
# http://localhost:5173
```

Migrations (avec Postgres démarré) :

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
```

Tests :

```bash
cd backend
pytest -q
```

## Structure

```text
backend/          FastAPI, modèles SQLAlchemy, Alembic, zakat_engine
| frontend/         React + Vite + Tailwind + Design System Zakati (FR/AR/EN) |
| docs/             Règles Tunisie, cas de référence, modèle de données, brand-style.md |
| backend/rules/    Profils pays JSON (`tunisia.json`, miroirs CDN Zakati API) |
| backend/knowledge/ Base documentaire RAG validée (Tunisie, Asnaf, Or, Hawl) |
.cursor/rules/    Conventions pour Cursor
```

## Sprint 0 livré

- Monorepo + conventions + règles Cursor
- Docker Compose (Postgres, Redis, API, frontend optionnel)
- Modèles ERD + migration Alembic `0001`
- `GET /health` (DB + Redis)
- Docs règles Tunisie + cas de référence
- CI GitHub Actions (ruff, pytest, frontend build)

## Sprint 1 livré

- `POST /auth/register|login|refresh`, `GET /auth/me`
- `GET/PUT /me/profile`, `DELETE /me`, `GET /countries` (8 pays Zakati API : TN, MY, MA, DZ, EG, SA, AE, ID)
- RBAC (`user` / `admin` / `expert`) + journal d'audit
- Frontend : design system Zakati, polices IBM Plex locales, i18n FR/AR (RTL)/EN, multi-devises

## Sprint 2 livré

- CRUD `/incomes`, `/expenses` (filtres période/catégorie), `/debts`, `/assets` (`cash`, `bank`, `savings`, `gold_stored`, `gold_worn`, `silver`)
- Conversion automatique des carats en grammes d'or pur
- Interface `/finances` avec onglets et jauge de complétion

## Sprint 3 livré

- `ZakatiApiClient` (`app/services/zakati_api_client.py`) avec cache Redis + repli miroir local
- Profil JSON `backend/rules/tunisia.json` avec champs `to_validate` et sources officielles
- Moteur pur `zakat_engine` (`calculate`, `resolve_gold_price_per_gram`, hawl, bijoux portés, dettes, scénarios)

## Sprint 4 livré

- `POST /zakat/calculate`, `GET /zakat/history`, `GET /zakat/history/{id}`
- `GET /zakat/history/{id}/pdf` (export PDF du récapitulatif)
- `GET /zakat/dashboard/summary` (KPIs, alerte Nisab ≥ 80 %, estimation mensuelle)
- Frontend : `/zakat` (résultat détaillé, scénarios `to_validate`, historique, PDF) et `/dashboard`

## Sprint 5 livré

- Référentiel des 8 catégories d'Asnaf (`GET /asnaf`, `POST /asnaf/recommend`, `POST /asnaf/allocations`) avec validation explicite par l'utilisateur
- Base documentaire RAG indexée (`backend/knowledge/*.md`) et assistant sourcé `POST /assistant/ask` avec appel de fonction vers `zakat_engine`
- Frontend : pages `/asnaf` et `/assistant` (FR/EN/AR)

## Sprint 6 livré (MVP complet)

- **Sécurité (`US-032`)** : en-têtes HTTP de sécurité, rate limiting sur `/auth/*` et `/assistant/ask`, `.github/dependabot.yml`, [docs/securite-owasp.md](./docs/securite-owasp.md)
- **Déploiement & Supervision (`US-033`)** : [docker-compose.prod.yml](./docker-compose.prod.yml), sauvegarde PostgreSQL (`scripts/backup_db.ps1`), job Docker CI, [docs/deploiement.md](./docs/deploiement.md)
- **Tests E2E (`US-034`)** : `backend/tests/test_e2e_demo_journey.py` couvrant tout le parcours de soutenance
- **Documentation & Démo (`US-035`)** : [docs/demo-guide.md](./docs/demo-guide.md)

## Hors MVP (Icebox / Sprints 7+)

- **Sprint 7 livré (Admin & Institutions)** :
  - Gestion des utilisateurs sans exposition financière + consultation des profils de règles (`GET /admin/users`, `PATCH /admin/users/{id}/status`, `GET /admin/rules`)
  - Dashboard administrateur agrégé & anonymisé + export CSV (`GET /admin/dashboard`, `GET /admin/dashboard/export.csv`)
  - Anomalies et priorités Asnaf avec validation manuelle (`GET /admin/anomalies`, `PATCH /admin/anomalies/{id}`)
  - Espace institution partenaire (`POST /admin/institutions`, `GET /institution/summary`, `POST /institution/receipts`) et pages `/admin`, `/institution`
- **Sprint 8 livré (Partenariat & OCR)** :
  - Transmission volontaire à une institution partenaire avec consentement explicite et révocable (`POST /partner/shares`, `POST /partner/shares/{id}/revoke`)
  - Clés API partenaires révocables & endpoint lecture seule `GET /partner/v1/aggregated` (rate-limité)
  - Téléversement chiffré au repos (`POST /documents/upload`), extraction OCR FR/AR avec score de confiance (`POST /documents/{id}/extract`), relecture et validation explicite avant import (`POST /documents/{id}/validate`) + page `/documents`
- **Sprint 9 livré (Notifications & Rappels intelligents)** :
  - Migration `0004` (`notification_preferences`, `notification_channel_links`, `telegram_link_codes`, `reminder_logs`, `notification_outbox`)
  - Interface `NotificationChannel.send()` avec adaptateurs `EmailChannel` (Mailpit/SMTP + lien de désinscription signé), `TelegramChannel` (`/start CODE` & `/stop`), `WhatsAppChannel` (`simulated` par défaut / `cloud`)
  - Worker APScheduler (`app/worker.py`) réutilisant `zakat_engine`, anti-doublon `ReminderLog`, modèles FR/EN/AR sans montants financiers
  - API `/notifications/*` et page React `/notifications` (FR/EN/AR + RTL)
- **Sprint 10 livré (Intégration bancaire — Mock/Sandbox & CSV)** :
  - Migration `0005` (`bank_connections`, `bank_accounts`, `bank_transactions`) avec chiffrement Fernet des jetons et isolation stricte `utilisateur_id`
  - Interface `BankingProvider` + `MockBankingProvider` (comptes courants, épargne, dettes), synchronisation idempotente (`pending` → `posted`), pont explicite vers `Actif`/`RevenuDepense`, import CSV avec déduplication
  - Routes `/banking/*` et page React `/banking` (FR/EN/AR + RTL)
- **Sprint 11 (US-052 à US-054)** : Connecteur Claude (MCP) en lecture seule + OAuth 2.0 + canal de préférences `/notifications`.
- **Sprint 12 (Post-MVP, US-056 à US-059)** : Site vitrine complet (`Home.jsx` avec *Al-Baqarah 2:43*, grille `01`–`06`, *About Zakat*, *Donation Ways*, *About Zakati*, FAQ, Community, Download, Contact Us), navigation vitrine & footer 4 colonnes (`Layout.jsx`), pages légales (`/privacy`, `/terms`, `/sitemap`), bandeau cookies paramétrable, modale de sortie lien externe et [docs/roadmap-plateforme.md](./docs/roadmap-plateforme.md).

### Sprint 9 : préparation

Infrastructure et documentation de cadrage prêtes avant `US-045` :
- **Architecture & flux :** [docs/notifications-design.md](./docs/notifications-design.md)
- **Coûts & délais WhatsApp Cloud API :** [docs/whatsapp-cout-delai.md](./docs/whatsapp-cout-delai.md)
- **Configuration locale (Mailpit, BotFather, WhatsApp simulé) :** [docs/notifications-setup.md](./docs/notifications-setup.md)
- **Démarrage local avec Mailpit (`http://localhost:8025`) :**
  ```bash
  docker compose up -d db redis api mailpit
  ```

### Sprint 11 : Connecteur Claude MCP (`US-052`, `US-053` et `US-054` livrées)

Socle du serveur MCP distant en lecture seule + OAuth 2.0 (`US-052`), outils métier (`US-053`) et canal de préférences (`US-054`) :
- **Serveur MCP (`/mcp`) :** SDK officiel `mcp` (`FastMCP`, transport Streamable HTTP), monté conditionnellement quand `MCP_ENABLED=true` (`404` sinon), exposant exactement 3 outils `readOnlyHint=true` : `get_upcoming_reminders`, `get_zakat_summary`, `calculate_zakat` (via `zakat_engine`, sans écriture en base ni texte libre utilisateur).
- **Préférences & guide (`/notifications`, migration `0007`) :** carte **Claude (MCP)** (canal consultatif, consentement préalable, sélection des types de rappels par grant en direct, révocation en cascade des grants et jetons, et guide intégré **Connecter Zakati à Claude** en FR/EN/AR + RTL).
- **OAuth 2.0 + DCR + PKCE S256 :** métadonnées `.well-known/oauth-authorization-server` et `.well-known/oauth-protected-resource`, liste blanche stricte `https://claude.ai/api/mcp/auth_callback`, rotation des refresh tokens (`offline_access`), jetons hachés SHA-256 en base (migration `0006`), rate limiting par grant et audit `AuditAction.MCP_TOOL_CALL`.
- **UI React (FR/EN/AR + RTL) :** écran de consentement `/oauth/consent` et section **Accès Claude (MCP)** dans `/profile` pour révoquer les accès.
- **Architecture MCP & OAuth :** [docs/mcp-design.md](./docs/mcp-design.md)
- **Tunnel HTTPS & MCP Inspector :** [docs/mcp-setup.md](./docs/mcp-setup.md)
- **Règles non négociables :** `.cursor/rules/mcp.mdc`
