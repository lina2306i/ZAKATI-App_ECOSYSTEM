# Conception du Connecteur Claude (MCP) — Zakati (Sprint 11)

> Document d'architecture (étape 0 de préparation). Aucun modèle, migration ni endpoint MCP n'est encore implémenté.

## 1. Positionnement et transport

- **Canal consultatif uniquement :** l'utilisateur interroge Claude, qui lit ses rappels et son résumé Zakat dans Zakati. Aucune notification poussée vers Claude.
- **Transport :** serveur MCP distant monté dans le backend **FastAPI** sur **Streamable HTTP** (**`to_verify`**:'Transport : Serveur MCP distant en HTTPS, port 443, chemin type /mcp' )
(selon la version exacte des spécifications des connecteurs personnalisés Claude au moment de l'implémentation).
- **Plans & exigences Claude :** les plans Claude autorisant les connecteurs personnalisés distants et les paramètres OAuth exacts exigés par Anthropic sont marqués 
**`to_verify`**:' Plans compatibles	: Free, Pro, Max, Team, Enterprise ; Free limité à 1 connecteur '
(à vérifier dans la documentation officielle Claude avant l'étape US-052).

## 2. Authentification OAuth (lecture seule)

- **Flux :** OAuth 2.0 avec autorisation explicite dans le navigateur (l'utilisateur ne partage jamais son mot de passe Zakati avec Claude).
- **Portée unique :** `zakati:read` (aucune écriture, modification ou suppression possible via MCP).
- **Stockage & révocation :** les jetons émis sont stockés **hachés (SHA-256)** en base avec durée de vie bornée (`MCP_TOKEN_TTL_MINUTES`) et restent révocables à tout moment depuis Zakati.
- **Exigences OAuth Claude (**`to_verify`** : 'Identification : OAuth	CIMD, DCR ou client OAuth manuel') :** découverte `.well-known/oauth-authorization-server` / Dynamic Client Registration ou `client_id` dédié, PKCE (`S256`).

## 3. Outils MCP prévus (lecture seule & données minimales)

> **Données minimales strictes :** aucune transaction bancaire brute, aucun identifiant bancaire, ni document téléversé n'est exposé.

| Outil MCP | Rôle | Entrées | Sorties minimales |
| :--- | :--- | :--- | :--- |
| **`get_upcoming_reminders`** | Consulte les rappels à venir (si le canal `claude_mcp` est activé par l'utilisateur) | Optionnel : `lang` (`fr`/`en`/`ar`) | Liste des rappels (`nisab_approaching`, `hawl_due`, `monthly_savings`, `allocation_not_validated`) sans montants sensibles |
| **`get_zakat_summary`** | Retourne le dernier calcul enregistré | Optionnel : `lang` | Date, pays/autorité, assiette nette, montant Zakat, statut `to_validate`, source, **avertissement mufti** |
| **`calculate_zakat`** | Calcule la Zakat à la demande via `zakat_engine` (le LLM ne calcule jamais lui-même). Les valeurs viennent de l'utilisateur dans la conversation, jamais de la base (aucune lecture des actifs enregistrés). |Voir §3.1 | Résultat `zakat_engine`, étapes, champs `to_validate`, scénarios alternatifs, source officielle, **avertissement mufti** |

### 3.1 Entrées de `calculate_zakat`

Le schéma d'entrée est validé par Pydantic. Tout champ absent vaut 0 ou `null`.
Le modèle de langage ne doit jamais deviner une valeur manquante : il doit
la demander à l'utilisateur.

| Champ | Type | Obligatoire | Description |
| :--- | :--- | :--- | :--- |
| `country_code` | string (ex. `TN`) | oui | Sélectionne le profil de règles |
| `currency` | string (ex. `TND`) | oui | Devise des montants saisis |
| `gold_stored_grams` | number ≥ 0 | non | Or conservé, en grammes d'or pur |
| `gold_worn_grams` | number ≥ 0 | non | Bijoux portés, en grammes d'or pur |
| `silver_grams` | number ≥ 0 | non | Argent métal, en grammes |
| `cash_amount` | number ≥ 0 | non | Liquidités et épargne |
| `debts_amount` | number ≥ 0 | non | Dettes exigibles dans l'année |
| `hawl_completed` | boolean | non (défaut `true`) | Liquidités détenues depuis au moins une année lunaire |
| `manual_gold_price` | number > 0 | non | Prix du gramme d'or ; sinon prix dérivé de la source officielle |

Règles :
- Les dettes sont déduites **uniquement si** la règle du pays l'autorise.
  Si `debts_deductible_rule = to_validate`, le résultat renvoie les deux
  scénarios (avec et sans déduction), sans en choisir un.
- Idem pour `gold_worn_grams` quand `jewelry_worn_rule = to_validate`.
- Si `hawl_completed = false`, la zakat sur liquidités vaut 0 avec explication.
- Les bornes sont contrôlées (nombres négatifs, valeurs aberrantes) : erreur
  structurée, jamais de calcul silencieux.
- Les valeurs saisies ne sont **pas stockées** ; seul l'appel est audité
  (nom de l'outil, statut, date), sans les montants.

## 4. Modèles de données prévus (description conceptuelle)

> **Migration Alembic prévue :** `alembic heads` est actuellement à **`0005`** (Sprint 10). La future migration MCP portera donc l'identifiant **`0006`**.

- **`McpClientGrant`** : consentement OAuth accordé par l'utilisateur (`utilisateur_id`, `client_name`, `scope`=`zakati:read`, `allowed_reminder_types`, `consented_at`, `revoked_at`).
- **`McpAccessToken`** : jeton d'accès haché (`grant_id`, `token_hash`, `expires_at`, `revoked_at`, `last_used_at`).
- **`McpAuditEntry`** :  
**Audit unifié :** chaque appel d'outil MCP écrit une ligne dans `journal_audit` existant, avec une nouvelle valeur d'énumération `AuditAction.MCP_TOOL_CALL`. Le champ de détails contient uniquement : `tool_name`, `status` (`ok` / `rate_limited` / `denied` / `error`), `grant_id`. Il ne contient **jamais** de montant, de jeton ni de contenu renvoyé. Avantage : une seule source d'audit, moins de code, mêmes requêtes d'administration.
**Modèles de la migration `0006` :** `McpClientGrant` et `McpAccessToken`
uniquement, plus l'ajout de `MCP_TOOL_CALL` à l'énumération `AuditAction`
(attention : l'ajout d'une valeur à un `ENUM` PostgreSQL exige une
instruction `ALTER TYPE ... ADD VALUE` dans la migration Alembic).


## 5. Schéma de flux

```mermaid
flowchart LR
    U["Utilisateur dans Claude"] -->|"Question Zakat / Rappels"| CL["Claude (Client MCP)"]
    CL -->|"OAuth zakati:read (Browser Grant)"| OA["FastAPI OAuth Endpoints"]
    CL -->|"Streamable HTTP + Bearer Token"| RL["Rate Limiter + Audit"]
    RL -->|"Vérifie McpClientGrant & McpAccessToken"| TL["Outils MCP (lecture seule)"]
    RL -->|"MCP_TOOL_CALL"| AU["journal_audit"]
    TL -->|"calculate_zakat / summary"| ZE["zakat_engine (pur)"]
    TL -->|"get_upcoming_reminders"| RM["Moteur de rappels"]
```
## 6. Décisions techniques

- **SDK :** SDK Python officiel `mcp` (FastMCP), pas de protocole écrit à la
  main. Ajout à `requirements.txt`, compatibilité avec la version de FastAPI
  à vérifier avant le développement (`to_verify`).
- **Issuer et tunnel :** `MCP_OAUTH_ISSUER` doit être identique à l'URL
  publique du tunnel. Les URLs `trycloudflare.com` changent à chaque
  lancement : mettre à jour `.env` et redémarrer l'API à chaque session.
- **Repli :** si les connecteurs personnalisés ne sont pas disponibles sur le
  plan Claude utilisé, la démonstration se fait avec MCP Inspector.

# to_verify : 
Ancien to_verify |	Valeur confirmée (vérifiée le 25/12/2026)
Plans compatibles |	Free, Pro, Max, Team, Enterprise ; Free limité à 1 connecteur
Transport |	Serveur MCP distant en HTTPS, port 443, chemin type /mcp
Redirect URI |	 https://claude.ai/api/mcp/auth_callback
Identification OAuth |	CIMD, DCR ou client OAuth manuel
Refresh token |	Obligatoire pour garder la session (offline_access)
Accessibilité	| URL publique joignable depuis les IP d'Anthropic

# Comment l'utiliser gratuitement : chemin concret
## Option 1 : test réel avec Claude Free (recommandé pour la démo)
1. Tunnel gratuit. Cloudflare Tunnel rapide (sans compte) :
powershell
cloudflared tunnel --url http://localhost:8000

Tu obtiens https://xxxx.trycloudflare.com. Cette URL change à chaque lancement.

2. .env local : MCP_ENABLED=true, MCP_PUBLIC_BASE_URL et MCP_OAUTH_ISSUER = l'URL du tunnel. Redémarre l'API.
3. Ajouter le connecteur (claude.ai, plan Free) : Settings → Connectors → Add custom connector → URL https://xxxx.trycloudflare.com/mcp.
4. Autoriser dans le navigateur (écran de consentement Zakati), puis active le connecteur via « + » → Connectors dans une conversation.
5. Demande à Claude : « Quel est mon résumé zakat ? »

## Option 2 : zéro compte, zéro tunnel

* MCP Inspector en local suffit pour valider le serveur et les outils :

powershell
npx @modelcontextprotocol/inspector

C'est la solution de repli pour la soutenance si le tunnel ou le réseau fait défaut.

* À propos des « tokens gratuits »

Il n'y a rien à acheter. Les « tokens » dont tu parles sont de deux types :
    - Jetons OAuth : générés par ton propre backend Zakati, gratuits.
    - Messages Claude : ton quota Free s'applique (limite de messages par période), donc garde les tests courts.

* Limites à connaître en Free
- 1 seul connecteur personnalisé : supprime-en un autre si tu en as déjà un.
- Pas de modification : pour modifier un connecteur, il faut le supprimer puis le rajouter avec les nouveaux détails. À chaque nouvelle URL de tunnel, tu dois donc le recréer. support.claude.com
- Tunnel éphémère : pour une URL stable, un compte Cloudflare gratuit avec tunnel nommé évite de tout reconfigurer.
- Sécurité : les connecteurs personnalisés se connectent à des services non vérifiés par Anthropic, avec un risque d'injection de prompt. Raison de plus pour la lecture seule et les données minimales.