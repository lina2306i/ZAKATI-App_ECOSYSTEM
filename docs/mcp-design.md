# Conception du Connecteur Claude (MCP) — Zakati (Sprint 11)

> Document d'architecture mis à jour pour **US-053** : les trois outils MCP en lecture seule (`get_upcoming_reminders`, `get_zakat_summary`, `calculate_zakat`) sont exposés sur `/mcp` (l'outil de test `ping` d'US-052 a été retiré).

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

> **Données minimales strictes & anti-injection de prompt :** aucune transaction bancaire brute, aucun identifiant bancaire, aucun document téléversé, ni **aucun texte libre saisi par l'utilisateur** (nom de créancier, libellé d'actif) n'est exposé en sortie. Toutes les sorties sont des champs structurés et des libellés issus de modèles fixes. Chaque outil déclare l'annotation `readOnlyHint=true`.

| Outil MCP | Rôle | Entrées | Sorties réelles |
| :--- | :--- | :--- | :--- |
| **`get_upcoming_reminders`** | Consulte les rappels à venir (réutilise `engine.py`, filtré par `allowed_reminder_types` du grant) | Optionnel : `lang` (`fr`/`en`/`ar`) | `{lang, reminders: [{type, due_date, status, label, level?}], message}` — niveau qualitatif (`proche`/`atteint`), **jamais** de montant |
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

> **Migration Alembic :** `0006` (`0006_sprint11_mcp_oauth.py`, révise `0005`).

- **`McpOAuthClient`** : client OAuth enregistré via DCR (`client_id`, `client_name`, `redirect_uris`, `cree_le`). Seule `https://claude.ai/api/mcp/auth_callback` est acceptée.
- **`McpClientGrant`** : consentement OAuth accordé par l'utilisateur (`utilisateur_id`, `client_id`, `scope`=`zakati:read` + `offline_access`, `consented_at`, `revoked_at`).
- **`McpAccessToken`** : jetons `access` et `refresh` hachés en SHA-256 (`grant_id`, `token_hash` unique, `token_type`, `expires_at`, `revoked_at`, `last_used_at`). Rotation obligatoire du `refresh_token` à chaque usage et révocation en cascade avec le grant.
- **Audit unifié :** chaque appel d'outil MCP écrit une ligne dans `journal_audit` existant, avec `AuditAction.MCP_TOOL_CALL` (ajouté à l'énumération PostgreSQL `audit_action`). Le champ `details` contient uniquement : `tool_name`, `status` (`ok` / `rate_limited` / `denied` / `error`), `grant_id`. Il ne contient **jamais** de montant, de jeton ni de contenu renvoyé.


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

- **SDK :** SDK Python officiel `mcp==1.30.0` (`FastMCP`, transport Streamable HTTP) avec `fastapi==0.168.4` (résolu et vérifié le 25/12/2026 via `pip check`).
- **Flag d'activation :** si `MCP_ENABLED=false`, les routes `/mcp`, `/oauth/*`, `/notifications/mcp*` et `/.well-known/*` ne sont pas montées et renvoient `404`.
- **Un seul contrôle de vérité (US-054) :** `channel_enabled` dérive exclusivement de l'existence d'au moins un `McpClientGrant` actif (`revoked_at IS NULL`) pour l'utilisateur (aucune duplication d'état dans une autre table).
- **Préférences par défaut & filtre dynamique (US-054) :** `POST /notifications/mcp/consent` enregistre `users.mcp_preconsent_at` et `users.mcp_default_reminder_types`, hérités automatiquement lors de la création d'un nouveau `McpClientGrant` (avec ajustement possible sur `/oauth/consent`). Chaque grant stocke `allowed_reminder_types` (migration `0007`), relu en direct par `get_upcoming_reminders` à chaque appel sans réémettre de jeton.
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