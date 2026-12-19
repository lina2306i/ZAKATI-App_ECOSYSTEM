# Guide de déploiement et supervision — Zakati

## 1. Lancement en production (Docker Compose)
```bash
cp .env.example .env
# Renseigner SECRET_KEY, POSTGRES_PASSWORD, CORS_ORIGINS dans .env
docker compose -f docker-compose.prod.yml up --build -d
```

Le conteneur `api` exécute automatiquement `alembic upgrade head` avant le démarrage d'`uvicorn` (`--workers 2`).

## 2. Supervision (`/health`)
- Endpoint : `GET /health` vérifie l'état de PostgreSQL et de Redis.
- Healthchecks configurés dans `docker-compose.prod.yml` pour `db`, `redis` et `api`.

## 3. Sauvegarde PostgreSQL
```powershell
cd D:\Projects 26-27\Zakati\ZakatiApp
.\scripts\backup_db.ps1
```
Les dumps horodatés sont enregistrés dans `ZakatiApp/backups/`.
