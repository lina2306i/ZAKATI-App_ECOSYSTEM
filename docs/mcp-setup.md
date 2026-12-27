# Guide de configuration locale MCP — Zakati (Sprint 11)

## 1. Tunnel HTTPS public (obligatoire pour Claude)

Claude ne peut pas joindre `http://localhost:8000` directement. Exposez votre API locale via un tunnel HTTPS :

- **Option A — Cloudflare Tunnel (recommandé pour démo PFA) :**
  ```powershell
  cloudflared tunnel --url http://localhost:8000
  ```
- **Option B — ngrok :**
  ```powershell
  ngrok http 8000
  ```

Copiez l'URL HTTPS générée dans votre `.env` local :
```env
MCP_ENABLED=true
MCP_PUBLIC_BASE_URL=https://<votre-tunnel>.trycloudflare.com
MCP_OAUTH_ISSUER=https://<votre-tunnel>.trycloudflare.com
MCP_TOKEN_TTL_MINUTES=60
MCP_RATE_LIMIT_PER_MINUTE=30
```

## 2. Tester localement avec MCP Inspector

Avant de connecter Claude, validez le serveur MCP et les schémas d'outils avec l'inspecteur officiel :

```powershell
npx @modelcontextprotocol/inspector
```

Renseignez l'URL Streamable HTTP locale (`http://localhost:8000/mcp`) et vérifiez que seuls les trois outils en lecture seule (`get_upcoming_reminders`, `get_zakat_summary`, `calculate_zakat`) sont exposés (avec `readOnlyHint=true`).

> **Important (trycloudflare) :** l'URL générée par `cloudflared tunnel --url http://localhost:8000` change à chaque lancement. Mettez à jour `MCP_PUBLIC_BASE_URL` et `MCP_OAUTH_ISSUER` dans votre `.env` local puis redémarrez l'API (`docker compose up -d api`) avant de recréer le connecteur dans `claude.ai`.

## 3. Activer le canal depuis l'interface (`/notifications`)

1. Ouvrez **Notifications** (`/notifications`) et cochez le consentement explicite dans la carte **Claude (MCP)** (canal consultatif : lecture seule, aucune notification poussée).
2. Sélectionnez les types de rappels que Claude peut consulter puis cliquez sur **Activer le canal** (statut **En attente de connexion**).
3. Dépliez le guide **Connecter Zakati à Claude** et cliquez sur **Copier** pour récupérer l'URL du connecteur (`https://<votre-tunnel>/mcp`).
4. Dans `claude.ai` (section **Settings → Connectors → Add custom connector**), collez l'URL, puis validez l'écran OAuth `/oauth/consent` dans votre navigateur.
5. Modifiez à tout moment les types de rappels visibles par grant (effet immédiat sans nouveau jeton) ou cliquez sur **Révoquer le canal Claude** pour révoquer tous les grants et jetons.

### Emplacements de captures d'écran (documentation UI)
- Capture 1 : carte **Claude (MCP)** dans `/notifications` (consentement + URL du connecteur).
- Capture 2 : écran **Paramètres → Connecteurs** dans `claude.ai` et écran de consentement `/oauth/consent`.

## 4. Ajouter le connecteur personnalisé dans Claude

1. Vérifiez dans votre compte Claude (section **Connectors / Connecteurs personnalisés**, `to_verify` selon le plan) l'option **Add custom connector**.
2. Saisissez l'URL HTTPS publique du serveur MCP (`https://<votre-tunnel>/mcp`).
3. Suivez l'écran d'autorisation OAuth dans le navigateur pour accorder la portée `zakati:read`.

### Exemples de questions à poser à Claude pour tester (US-053)
- « Quels sont mes prochains rappels zakat ? » → appelle `get_upcoming_reminders`
- « Résume mon dernier calcul » → appelle `get_zakat_summary`
- « J'ai 100 g d'or conservé en Tunisie, combien de zakat ? » → appelle `calculate_zakat`

## 4. Révocation et checklist de sécurité

- **Révocation :** l'utilisateur peut révoquer l'accès Claude à tout moment depuis la section **Accès Claude (MCP)** de `/profile` (`revoked_at` posé immédiatement sur `McpClientGrant` et `McpAccessToken`, sans rechargement de page).
- **Checklist :**
  - [ ] `MCP_ENABLED=false` par défaut hors session de test/démo.
  - [ ] Aucun jeton ni secret OAuth commité dans Git ou journalisé dans les logs.
  - [ ] Portée strictement limitée à `zakati:read` (aucun outil d'écriture ou de suppression).
  - [ ] Rate limiting actif (`MCP_RATE_LIMIT_PER_MINUTE`) et traçabilité dans `journal_audit`.
