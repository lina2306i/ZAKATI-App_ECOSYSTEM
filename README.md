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
frontend/         React + Tailwind (squelette Sprint 0)
docs/             Règles Tunisie, cas de référence, modèle de données
backend/rules/    Miroirs locaux des profils pays (CDN = source)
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
- `GET/PUT /me/profile`, `DELETE /me`, `GET /countries`
- RBAC (`user` / `admin` / `expert`) + journal d'audit
- Frontend : inscription, connexion, profil, routes protégées

## Suite — Sprint 2

Saisie financière et actifs (issues `sprint-2`).
