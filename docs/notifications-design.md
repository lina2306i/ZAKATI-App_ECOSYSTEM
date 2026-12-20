# Conception des notifications et rappels — Zakati (Sprint 9)

> Document d'architecture (étape de préparation). Aucun modèle ni worker n'est encore implémenté.

## 1. Architecture du planificateur (Worker)

- **Exécution :** Conteneur dédié `worker` (`python -m app.worker`) embarquant **APScheduler** (vérification périodique configurée via `REMINDER_CHECK_INTERVAL_MINUTES`, activée uniquement si `NOTIFICATIONS_ENABLED=true`).
- **Séparation des responsabilités :** Le worker ne contient **aucune règle religieuse**. Il réutilise exclusivement la logique de `zakat/dashboard/summary` et le moteur pur `zakat_engine`.

## 2. Interface commune et adaptateurs de canaux

Toute notification transite par une interface unique :

- `NotificationChannel.send(message) -> SendResult`

Trois adaptateurs prévus :
1. **`EmailChannel`** : envoi transactionnel via SMTP (`Mailpit` en développement local, SMTP externe TLS en production).
2. **`TelegramChannel`** : envoi via l'API Bot Telegram (`TELEGRAM_MODE=polling|webhook`).
3. **`WhatsAppChannel`** : mode `simulated` par défaut (journalisation locale sans appel réseau) ou `cloud` (Meta WhatsApp Cloud API).

## 3. Modèles de données prévus (description conceptuelle)

> **Migration Alembic prévue :** le dépôt est actuellement à la révision `0003 (head)` (`alembic heads`). La future migration des notifications portera donc l'identifiant **`0004`** (et non `0003`, déjà utilisée par le Sprint 8).

| Modèle | Rôle et champs principaux |
| :--- | :--- |
| **`NotificationPreference`** | Préférences par utilisateur (`user`), type de rappel (`type`), canal (`canal`), état (`actif`). |
| **`NotificationChannelLink`** | Liaison vérifiée (`user`, `canal`, `identifiant chiffré`, `consentement daté`, `révoqué_le`). |
| **`TelegramLinkCode`** | Code de liaison à usage unique (`code`, `expiration courte`, `utilisé`). |
| **`ReminderLog`** | Journal anti-doublon avec clé d'unicité `(user, type, échéance)`. |
| **`NotificationOutbox`** | File d'attente transactionnelle (`statut`: `pending`/`sent`/`failed`, `tentatives`). |

## 4. Types de rappels supportés

1. `nisab_approaching` : approche du seuil du Nisab (≥ 80 %).
2. `hawl_due` : échéance du Hawl (année lunaire) sur les actifs éligibles.
3. `monthly_savings` : rappel mensuel indicatif d'épargne Zakat.
4. `allocation_not_validated` : calcul enregistré sans répartition Asnaf validée par l'utilisateur.

> **Règle de confidentialité stricte :** aucun montant ni donnée financière personnelle ne figure dans l'objet d'un e-mail ni dans les messages Telegram/WhatsApp.

## 5. Parcours de liaison et de désinscription

- **Liaison Telegram :** l'utilisateur génère un code à usage unique dans Zakati, envoie `/start CODE` au bot Telegram, et le bot associe le `chat_id` chiffré au compte. La commande `/stop` révoque immédiatement le consentement sur ce canal.
- **Désinscription e-mail :** chaque e-mail inclut un lien de désinscription en un clic protégé par un jeton signé.

## 6. Schéma de flux

```mermaid
flowchart LR
    S["Planificateur<br/>(APScheduler)"] --> R["Évaluation règles<br/>(zakat_engine / summary)"]
    R --> RL["ReminderLog<br/>(clé unique user+type+échéance)"]
    RL --> OB["NotificationOutbox<br/>(pending)"]
    OB --> CH["NotificationChannel.send()<br/>(Email / Telegram / WhatsApp)"]
    CH --> ST["Mise à jour statut<br/>(sent / failed + tentatives)"]
```
