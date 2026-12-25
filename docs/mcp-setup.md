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

Renseignez l'URL Streamable HTTP locale (ex. `http://localhost:8000/mcp`) et vérifiez que seuls les outils en lecture seule (`get_upcoming_reminders`, `get_zakat_summary`, `calculate_zakat`) sont exposés.

## 3. Ajouter le connecteur personnalisé dans Claude

1. Vérifiez dans votre compte Claude (section **Connectors / Connecteurs personnalisés**, `to_verify` selon le plan) l'option **Add custom connector**.
2. Saisissez l'URL HTTPS publique du serveur MCP (`https://<votre-tunnel>/mcp`).
3. Suivez l'écran d'autorisation OAuth dans le navigateur pour accorder la portée `zakati:read`.

## 4. Révocation et checklist de sécurité

- **Révocation :** l'utilisateur peut révoquer l'accès Claude à tout moment depuis les paramètres Zakati (`revoked_at` posé immédiatement sur `McpClientGrant` et `McpAccessToken`).
- **Checklist :**
  - [ ] `MCP_ENABLED=false` par défaut hors session de test/démo.
  - [ ] Aucun jeton ni secret OAuth commité dans Git ou journalisé dans les logs.
  - [ ] Portée strictement limitée à `zakati:read` (aucun outil d'écriture ou de suppression).
  - [ ] Rate limiting actif (`MCP_RATE_LIMIT_PER_MINUTE`) et traçabilité dans `journal_audit`.
