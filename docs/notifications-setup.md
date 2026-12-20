# Guide de configuration locale des notifications — Zakati

## 1. Lancer Mailpit (boîte mail de test locale)

Mailpit intercepte tous les e-mails SMTP en local sans rien envoyer sur Internet.

```powershell
cd "D:\Projects 26-27\Zakati\ZakatiApp"
docker compose up -d db redis api mailpit
```

- **Interface web Mailpit :** http://localhost:8025
- **Serveur SMTP :** `mailpit:1025` (depuis Docker) ou `localhost:1025` (depuis l'hôte), avec `SMTP_TLS=false`.

Dans votre `.env` local :
```env
SMTP_HOST=mailpit
SMTP_PORT=1025
SMTP_TLS=false
MAIL_FROM=no-reply@zakati.local
```

## 2. Créer un bot Telegram via BotFather

1. Ouvrez Telegram et recherchez **@BotFather**.
2. Envoyez `/newbot`, choisissez un nom (ex. `Zakati Dev`) puis un nom d'utilisateur finissant par `bot` (ex. `zakati_dev_bot`).
3. Copiez le jeton fourni par BotFather uniquement dans votre fichier `.env` local (jamais dans le dépôt Git, ni dans `.env.example`, ni dans les captures).
4. Renseignez :
   ```env
   TELEGRAM_BOT_TOKEN=<votre_token_local>
   TELEGRAM_BOT_USERNAME=zakati_dev_bot
   TELEGRAM_MODE=polling
   ```

### Régénérer un token compromis
Si un token a été exposé par erreur :
1. Ouvrez **@BotFather** sur Telegram.
2. Envoyez `/revoke`, sélectionnez votre bot, et remplacez immédiatement `TELEGRAM_BOT_TOKEN` dans `.env`.

## 3. Configurer `WHATSAPP_MODE`

- **Par défaut (dev, CI, démo PFA) :** laissez `WHATSAPP_MODE=simulated` (aucun secret requis, aucun appel réseau).
- **Production (après vérification Meta) :** passez à `WHATSAPP_MODE=cloud` et renseignez `WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID` et `WHATSAPP_TEMPLATE_NAME` dans `.env`.

## 4. Checklist de sécurité

- [ ] `.env` est bien ignoré par Git (`.gitignore`) et n'apparaît jamais dans `git status`.
- [ ] `.env.example` ne contient que des clés vides (aucun secret ni ID réel).
- [ ] `NOTIFICATIONS_ENABLED=false` tant que l'environnement n'est pas explicitement prêt.
- [ ] Aucun montant financier n'est inclus dans les sujets d'e-mails ou messages externes.
