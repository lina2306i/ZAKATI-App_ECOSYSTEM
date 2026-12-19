# Sécurité & Conformité OWASP Top 10 — Zakati

## 1. Contrôles implémentés
- **A01 Broken Access Control** : toutes les routes financières, calculs et répartitions Asnaf filtrent strictement sur `utilisateur_id == current_user.id` ; les endpoints d'administration utilisent `require_roles(UserRole.ADMIN, UserRole.EXPERT)`.
- **A02 Cryptographic Failures** : mots de passe hachés en `bcrypt`, jetons JWT signés, secrets gérés via `.env` (hors Git), volume PostgreSQL chiffré recommandé en production.
- **A03 Injection** : requêtes SQL paramétrées via SQLAlchemy 2.0 ORM et validation stricte Pydantic v2.
- **A05 Security Misconfiguration** : en-têtes HTTP (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, `Strict-Transport-Security` en production), CORS restrictif configurable via `CORS_ORIGINS`.
- **A07 Identification and Authentication Failures** : rate limiting (`app/core/rate_limit.py`) sur `/auth/register`, `/auth/login` et `/assistant/ask` (HTTP 429).
- **A09 Security Logging and Monitoring Failures** : journal d'audit (`journal_audit`) sur `register`, `login`, `profile_update`, `calculation_create`, `account_delete` sans jamais journaliser de mots de passe ni de jetons.
- **Dépendances** : `.github/dependabot.yml` analyse hebdomadairement `pip`, `npm` et `github-actions`.
