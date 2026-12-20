# WhatsApp Cloud API : Prérequis, Coûts et Délais — Zakati

## 1. Prérequis Meta (activation du mode `cloud`)

Pour passer de `WHATSAPP_MODE=simulated` à `WHATSAPP_MODE=cloud` en production, Meta exige :
1. Un compte **Meta Business Manager** actif.
2. Une application déclarée sur **Meta for Developers** avec le produit **WhatsApp Cloud API** activé.
3. Un **numéro de téléphone dédié** (non rattaché à un compte WhatsApp personnel ou Business classique).
4. La **vérification d'entreprise** (*Business Verification*) validée par Meta avec justificatifs légaux.
5. La création et l'**approbation préalable des modèles de messages** (*Message Templates*) en français, anglais et arabe.

## 2. Délais d'approbation et facturation

- **Délais de vérification d'entreprise et d'approbation des templates :** `to_verify` (à vérifier sur la documentation officielle Meta au moment de la soumission, typiquement plusieurs jours ouvrés selon la complétude du dossier).
- **Modèle de facturation :** Meta facture **par conversation** (fenêtre de 24 heures) et **selon la catégorie de template et le pays du destinataire** (`to_verify` sur la grille tarifaire officielle Meta WhatsApp Business Platform lors de l'activation).
- **Quota gratuit / sandbox :** les seuils exacts de conversations gratuites ou de test sont marqués `to_verify` jusqu'à vérification en console Meta.

## 3. État actuel du projet et décision d'architecture

- **État actuel :** environnement **sandbox Meta** avec numéro de test uniquement ; l'entreprise n'est **pas encore vérifiée**.
- **Décision :** **`WHATSAPP_MODE=simulated` par défaut** en développement local, en intégration continue (CI) et pour la démonstration PFA.
- **Évolutivité :** la bascule vers `WHATSAPP_MODE=cloud` s'effectue uniquement par configuration (`.env`), sans modifier le code métier ni l'interface `NotificationChannel`.

## 4. Limites connues

- En mode `simulated`, aucun message WhatsApp réel n'est acheminé vers un téléphone : les envois sont tracés dans les journaux et l'Outbox pour validation fonctionnelle.
- L'envoi de messages proactifs (rappels hors fenêtre de 24 h ouverte par l'utilisateur) en mode `cloud` est strictement impossible sans templates pré-approuvés par Meta.
- Tout changement de tarification ou de politique Meta impose une revue avant passage en production.
