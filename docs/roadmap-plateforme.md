# Roadmap Plateforme Zakati — Évolutions Post-Sprint 12

> Document de spécifications architecturales (hors code) consolidant les évolutions plateforme après le Sprint 12, dans le respect des garde-fous ZakatiApp (`brand-style.md`, `zakat_engine` pur, RGPD, isolation par `utilisateur_id`).

---

## 1. Moteur & Auditabilité (inspiré d'ILORA)

- **Snapshots figés par calcul (`CalculZakat`) :**
  - Chaque calcul enregistré fige un instantané complet et immuable : version du profil de règles (`last_updated`, `hijri_year`), source officielle (`source_url`), seuils appliqués (`nisab_gold_grams`, `nisab_cash`, `gold_price_per_gram`), champs `to_validate_fields` et scénarios alternatifs.
  - Aucune mise à jour ultérieure d'un JSON pays ne modifie rétroactivement un calcul déjà historisé.
- **Statut de complétude bloquant la finalisation :**
  - Avant de marquer un calcul comme « prêt pour orientation », vérifier qu'aucun poste requis n'est incomplet (ex. prix de l'or manquant sans saisie manuelle, ou champs `to_validate` non arbitrés par l'utilisateur).
- **Vue « Méthodologie imprimable » :**
  - Compléter l'export PDF existant (`/zakat/history/{id}/pdf`) par une vue dédiée imprimable détaillant formules, taux (`2.5%`), conversion en or pur (`24K`), règle `hawl_days` et mentions légales.

---

## 2. OCR, Banque & Budgets (inspiré de `zakati.ai` + garde-fous ZakatiApp)

- **Pipeline unique `Import → Revue humaine → Affectation` :**
  - Tout document OCR (`UploadedDocument`) ou relevé CSV/Open Banking passe obligatoirement par une étape de revue humaine explicite avant d'alimenter `Actif` ou `RevenuDepense`.
  - Aucune écriture silencieuse dans les calculs Zakat validés.
- **Hooks Open Banking prêts pour adaptateur réel (`BankingProvider`) :**
  - Flux d'autorisation OAuth / widget Link avec stockage chiffré (Fernet) des refresh tokens au repos.
  - Points d'entrée webhooks avec vérification de signature **HMAC / JWT** et déduplication idempotente par `external_id`.
  - Gestion explicite des états de connexion : `sandbox` / `mock` / `live`, `reauth_required`, `MFA_REQUIRED`, `LOGIN_ERROR`.
  - Réconciliation des transactions lors du passage `pending -> posted` pour éviter les doublons si la date ou l'identifiant évolue.

---

## 3. Asnaf, Institutions & Rappels (inspiré de `zakati.fr`, `alzakati.com`, `malaysia.gov.my`, `zatca.gov.sa`)

- **Séparation stricte `Estimation / Justificatifs / Transmission consentie` :**
  - L'estimation Zakat (`CalculZakat`), le stockage des reçus/justificatifs et la transmission vers une institution partenaire (`ZakatShare`) restent découplés.
  - La transmission ne partage jamais de détail ligne à ligne ni d'identifiant bancaire : uniquement le montant global et la répartition Asnaf explicitement consentie (révocable à tout moment).
- **Fiches institutions cloisonnées :**
  - Isolation stricte des comptes `institution` (`InstitutionProfile`, `InstitutionReceipt`, clés API en lecture seule) et visibilité territoriale des canaux officiels par pays.
- **Rappels dédupliqués `(user, type, échéance)` :**
  - Maintien de l'unicité `ReminderLog(utilisateur_id, reminder_type, due_period)` sur tous les canaux poussés (`email`, `telegram`, `whatsapp`), sans jamais exposer de montant dans les messages externes.
  - Le canal **Claude (MCP)** reste strictement consultatif (OAuth `zakati:read`, `readOnlyHint=true`).
