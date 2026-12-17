# Creates Sprint 0 + Sprint 1 GitHub Issues for ZAKATI-App_ECOSYSTEM
$ErrorActionPreference = "Stop"
$Repo = "lina2306i/ZAKATI-App_ECOSYSTEM"

function Ensure-Label($name, $color, $desc) {
  gh label create $name --repo $Repo --color $color --description $desc 2>$null
  if ($LASTEXITCODE -ne 0) {
    Write-Host "Label exists or skipped: $name"
  } else {
    Write-Host "Created label: $name"
  }
}

Write-Host "== Creating labels =="
Ensure-Label "chore" "cfd3d7" "Chore / tooling"
Ensure-Label "feat" "a2eeef" "Feature"
Ensure-Label "docs" "0075ca" "Documentation"
Ensure-Label "sec" "d73a4a" "Security"
Ensure-Label "ops" "5319e7" "Ops / DevOps"
Ensure-Label "epic:foundation" "0e8a16" "Epic E0 Foundation"
Ensure-Label "epic:auth" "1d76db" "Epic E1 Auth"
Ensure-Label "prio:haute" "b60205" "Priority high"
Ensure-Label "prio:moyenne" "fbca04" "Priority medium"
Ensure-Label "prio:basse" "0e8a16" "Priority low"
Ensure-Label "pts:2" "edeeed" "2 story points"
Ensure-Label "pts:3" "e6e6e6" "3 story points"
Ensure-Label "pts:5" "d4d4d4" "5 story points"
Ensure-Label "sprint-0" "7057ff" "Sprint 0"
Ensure-Label "sprint-1" "5319e7" "Sprint 1"

function New-Issue($title, $body, $labels) {
  $labelArgs = @()
  foreach ($l in $labels) { $labelArgs += @("--label", $l) }
  gh issue create --repo $Repo --title $title --body $body @labelArgs
}

Write-Host "== Creating Sprint 0 issues =="

New-Issue "[CHORE] US-001 Structure du monorepo, conventions et tableau de projet" @"
## Description
En tant que développeur solo, je veux un dépôt structuré avec des conventions claires afin que Cursor et moi travaillions de façon cohérente.

## Epic
E0 Fondations et DevOps

## Critères d'acceptation
- [ ] Arborescence créée : ``backend/``, ``frontend/``, ``docs/``, ``rules/``, ``.cursor/rules/``.
- [ ] Fichier de règles Cursor : ne jamais coder un pays en dur ; tout calcul retourne son explication ; tests d'abord pour le moteur.
- [ ] Convention de branches (``feat/US-xxx-…``) et Conventional Commits.
- [ ] Tableau GitHub Projects avec colonnes Backlog / Sprint / En cours / Revue / Terminé.
- [ ] Stories Sprint 0 / 1 importées comme issues.

## Estimation
**2 pts** · Priorité **Haute**
"@ @("chore","epic:foundation","sprint-0","prio:haute","pts:2")

New-Issue "[CHORE] US-002 Environnement Docker Compose (API, PostgreSQL, Redis)" @"
## Description
En tant que développeur, je veux lancer toute la plateforme avec une seule commande afin d'avoir un environnement reproductible.

## Epic
E0 Fondations et DevOps

## Critères d'acceptation
- [ ] ``docker compose up`` démarre FastAPI, PostgreSQL et Redis.
- [ ] Route ``GET /health`` retourne 200 avec le statut de la base et de Redis.
- [ ] Variables dans ``.env.example`` (aucun secret commité).
- [ ] Rechargement à chaud activé en développement.

## Estimation
**3 pts** · Priorité **Haute**
"@ @("chore","ops","epic:foundation","sprint-0","prio:haute","pts:3")

New-Issue "[CHORE] US-003 Intégration continue GitHub Actions" @"
## Description
En tant que développeur, je veux que chaque Pull Request lance lint et tests afin de ne pas casser le calcul de zakat.

## Epic
E0 Fondations et DevOps

## Critères d'acceptation
- [ ] Workflow exécutant ``ruff``, ``pytest`` (backend) et lint/build (frontend).
- [ ] Échec de la CI bloque la fusion dans ``main``.
- [ ] Badge de statut dans le README.

## Estimation
**2 pts** · Priorité **Haute**
"@ @("chore","ops","epic:foundation","sprint-0","prio:haute","pts:2")

New-Issue "[DOC] US-004 Matrice des règles de zakat pour la Tunisie (sources et validation)" @"
## Description
En tant que Product Owner, je veux une matrice des règles tunisiennes avec sources afin que le moteur ne repose jamais sur une règle inventée.

## Epic
E0 Fondations et DevOps

## Critères d'acceptation
- [ ] Tableau dans ``docs/regles-tunisie.md`` : actif, règle, méthode, source, statut (``validé`` / ``to_validate``).
- [ ] Points couverts : nisab or (85 g) et argent (595 g), taux 2,5 %, hawl, bijoux portés, déductibilité des dettes, zakat sur salaire, source du prix de l'or en TND.
- [ ] Source officielle du nisab rattachée à l'annonce du Diwan de l'Ifta.
- [ ] Contact ou demande de validation auprès d'un expert religieux documentés.
- [ ] Cas de test de référence (au moins 6) dans ``docs/cas-de-reference.md``.

## Estimation
**3 pts** · Priorité **Haute**
"@ @("docs","epic:foundation","sprint-0","prio:haute","pts:3")

Write-Host "== Creating Sprint 1 issues =="

New-Issue "[FEAT] US-005 Modèle de données PostgreSQL et migrations" @"
## Description
En tant que développeur, je veux un schéma de base versionné afin de faire évoluer les données sans perte.

## Epic
E1 Authentification et profil

## Critères d'acceptation
- [ ] Migrations Alembic pour : Utilisateur, Profil, Revenu, Dépense, Dette, Actif, CalculZakat, CatégorieAsnaf, Répartition, JournalAudit.
- [ ] Clés étrangères et contraintes (montants positifs, types énumérés).
- [ ] Données de test (seed) pour le développement.
- [ ] Diagramme du modèle dans ``docs/modele-donnees.md``.

## Estimation
**5 pts** · Priorité **Haute**
"@ @("feat","epic:auth","sprint-1","prio:haute","pts:5")

New-Issue "[FEAT] US-006 Inscription et connexion sécurisées (JWT)" @"
## Description
En tant qu'utilisateur, je veux créer un compte et me connecter de façon sécurisée afin de protéger mes données financières.

## Epic
E1 Authentification et profil

## Critères d'acceptation
- [ ] ``POST /auth/register``, ``POST /auth/login``, ``POST /auth/refresh``.
- [ ] Mot de passe haché (argon2 ou bcrypt), jamais retourné ni journalisé.
- [ ] Jeton d'accès à durée courte + jeton de rafraîchissement.
- [ ] Validation d'e-mail et de la robustesse du mot de passe.
- [ ] Tests : doublon d'e-mail, mauvais mot de passe, jeton expiré.

## Estimation
**5 pts** · Priorité **Haute**
"@ @("feat","sec","epic:auth","sprint-1","prio:haute","pts:5")

New-Issue "[FEAT] US-007 Profil utilisateur, choix du pays et consentement explicite" @"
## Description
En tant qu'utilisateur, je veux renseigner mon profil, choisir mon pays (Tunisie) et consentir au traitement de mes données afin que les règles locales s'appliquent.

## Epic
E1 Authentification et profil

## Critères d'acceptation
- [ ] ``GET/PUT /me/profile`` (nom, pays, devise, école/autorité de référence).
- [ ] Liste des pays alimentée par les profils de règles disponibles (Tunisie seule pour l'instant).
- [ ] Case de consentement obligatoire à l'inscription, date de consentement enregistrée.
- [ ] Possibilité de supprimer son compte et ses données.

## Estimation
**3 pts** · Priorité **Haute**
"@ @("feat","epic:auth","sprint-1","prio:haute","pts:3")

New-Issue "[FEAT] US-008 Contrôle d'accès par rôle (RBAC) et journal d'audit de base" @"
## Description
En tant qu'administrateur, je veux des rôles et une traçabilité afin de savoir qui a fait quoi sur les données sensibles.

## Epic
E1 Authentification et profil

## Critères d'acceptation
- [ ] Rôles ``user``, ``admin``, ``expert`` ; dépendance FastAPI de vérification de rôle.
- [ ] Un utilisateur ne peut jamais lire les données d'un autre (test automatisé).
- [ ] Journal d'audit pour : connexion, création/modification de calcul, suppression de compte.

## Estimation
**3 pts** · Priorité **Moyenne**
"@ @("feat","sec","epic:auth","sprint-1","prio:moyenne","pts:3")

New-Issue "[FEAT] US-009 Squelette du frontend React (layout, routage, pages d'authentification)" @"
## Description
En tant qu'utilisateur, je veux une interface claire avec pages d'inscription et de connexion afin d'accéder à l'application.

## Epic
E1 Authentification et profil

## Critères d'acceptation
- [ ] React + Tailwind, routage, layout avec navigation, routes protégées.
- [ ] Pages Inscription, Connexion, Profil reliées à l'API.
- [ ] Gestion des erreurs et états de chargement.
- [ ] Interface adaptée au mobile (responsive).
- [ ] Structure prête pour l'internationalisation (français, arabe plus tard).

## Estimation
**5 pts** · Priorité **Haute**
"@ @("feat","epic:auth","sprint-1","prio:haute","pts:5")

Write-Host "== Done. Listing issues =="
gh issue list --repo $Repo --limit 20
