# Guide de démonstration & Soutenance — Zakati (MVP)

## Parcours complet (3 à 4 minutes)

1. **Accueil (`/`)** : présentation de Zakati, verset *Al-Baqarah 2:43*, bascule **FR / AR (`dir="rtl"`) / EN** dans la barre de navigation.
2. **Inscription (`/register`)** : création d'un compte avec sélection du pays (`Tunisie TN`), devise (`TND`), consentement RGPD explicite et split-layout avec aperçu du Nisab 1448 H (`34 369,356 TND`).
3. **Passeport de règles (`/profile`)** : sélection du gouvernorat et de l'autorité (`Diwan de l'Ifta — Tunisie (Malékite)`), consultation de l'encadré RGPD.
4. **Saisie financière (`/finances`)** :
   - Ajout d'un revenu mensuel (ex. `3200.000 TND`).
   - Onglet **Actifs & Or** : ajout de **`100 g` d'or conservé (`24K`)**.
5. **Calcul & Explication (`/zakat`)** :
   - Clic sur **Calculer ma Zakat** → affichage du montant (`1 010,863 TND`), étapes détaillées, Nisab doré (`85 g` / `34 369,356 TND`), source officielle et avertissement légal.
   - Clic sur **Exporter en PDF** → téléchargement du récapitulatif `zakati-<id>.pdf`.
6. **Tableau de bord (`/dashboard`)** : jauge de progression vers le Nisab, alerte d'éligibilité et estimation mensuelle indicative.
7. **Orientation éthique Asnaf (`/asnaf`)** : proposition de répartition entre les 8 catégories, ajustement manuel et validation explicite par l'utilisateur.
8. **Assistant FAQ sourcé (`/assistant`)** : question *« J'ai 100 g d'or conservé, combien dois-je payer ? »* → appel automatique à `zakat_engine.calculate` + citation des sources validées.
