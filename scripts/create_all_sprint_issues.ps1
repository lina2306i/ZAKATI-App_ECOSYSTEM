# Create all missing labels + GitHub Issues for Sprints 0-11 (skip existing US-001..009)
$ErrorActionPreference = "Continue"
$Repo = "lina2306i/ZAKATI-App_ECOSYSTEM"

function Ensure-Label($name, $color, $desc) {
  cmd /c "gh label create `"$name`" --repo $Repo --color $color --description `"$desc`" >nul 2>&1"
  if ($LASTEXITCODE -eq 0) { Write-Host "  + label $name" } else { Write-Host "  = label $name" }
}

function Ensure-Milestone($title, $desc) {
  $existing = cmd /c "gh api repos/$Repo/milestones --jq "".[] | select(.title==\`"$title\`") | .number"" 2>nul"
  if ($existing -and $existing.Trim() -ne "") {
    Write-Host "  = milestone $title (#$($existing.Trim()))"
    return [int]$existing.Trim()
  }
  $json = gh api "repos/$Repo/milestones" -f title="$title" -f description="$desc" --jq .number
  Write-Host "  + milestone $title (#$json)"
  return [int]$json
}

Write-Host "== Labels =="
# Types
Ensure-Label "chore" "cfd3d7" "Chore / tooling"
Ensure-Label "feat" "a2eeef" "Feature"
Ensure-Label "docs" "0075ca" "Documentation"
Ensure-Label "sec" "d73a4a" "Security"
Ensure-Label "ops" "5319e7" "Ops / DevOps"
Ensure-Label "test" "bfd4f2" "Tests"
# Epics
Ensure-Label "epic:foundation" "0e8a16" "Epic E0 Foundation"
Ensure-Label "epic:auth" "1d76db" "Epic E1 Auth"
Ensure-Label "epic:finance" "fbca04" "Epic E2 Finance"
Ensure-Label "epic:assets" "f9d0c4" "Epic E3 Assets"
Ensure-Label "epic:rules-engine" "c2e0c6" "Epic E4 Rules engine"
Ensure-Label "epic:calcul" "0052cc" "Epic E5 Calcul"
Ensure-Label "epic:dashboard" "5319e7" "Epic E6 Dashboard"
Ensure-Label "epic:asnaf" "b60205" "Epic E7 Asnaf"
Ensure-Label "epic:rag" "d93f0b" "Epic E8 RAG"
Ensure-Label "epic:release" "000000" "Epic E9 Release"
Ensure-Label "epic:admin" "6f42c1" "Epic E10 Admin"
Ensure-Label "epic:partner" "e99695" "Epic E11 Partner"
Ensure-Label "epic:ocr" "c5def5" "Epic E12 OCR"
Ensure-Label "epic:notif" "bfdadc" "Epic E13 Notifications"
Ensure-Label "epic:bank" "d4c5f9" "Epic E14 Banking"
Ensure-Label "epic:mcp" "1d76db" "Epic E15 MCP"
# Priority / points / sprints
Ensure-Label "prio:haute" "b60205" "Priority high"
Ensure-Label "prio:moyenne" "fbca04" "Priority medium"
Ensure-Label "prio:basse" "0e8a16" "Priority low"
Ensure-Label "pts:1" "fef2c0" "1 story point"
Ensure-Label "pts:2" "edeeed" "2 story points"
Ensure-Label "pts:3" "e6e6e6" "3 story points"
Ensure-Label "pts:5" "d4d4d4" "5 story points"
Ensure-Label "pts:8" "c5c5c5" "8 story points"
0..11 | ForEach-Object {
  $c = @("7057ff","5319e7","1d76db","0052cc","0e8a16","fbca04","d93f0b","b60205","e99695","6f42c1","c2e0c6","000000")[$_]
  Ensure-Label "sprint-$_" $c "Sprint $_"
}

Write-Host "== Milestones =="
$ms = @{}
$ms[0]  = Ensure-Milestone "Sprint 0" "Cadrage technique (1 sem.)"
$ms[1]  = Ensure-Milestone "Sprint 1" "Comptes securises et base de donnees (2 sem.)"
$ms[2]  = Ensure-Milestone "Sprint 2" "Saisie financiere et actifs (2 sem.)"
$ms[3]  = Ensure-Milestone "Sprint 3" "Moteur de calcul et regles Tunisie (2 sem.)"
$ms[4]  = Ensure-Milestone "Sprint 4" "Resultat explicable, export et dashboard (2 sem.)"
$ms[5]  = Ensure-Milestone "Sprint 5" "Asnaf et assistant RAG (2 sem.)"
$ms[6]  = Ensure-Milestone "Sprint 6" "Securite, deploiement et demonstration (1 sem.)"
$ms[7]  = Ensure-Milestone "Sprint 7" "Dashboard admin et institutions (2 sem.)"
$ms[8]  = Ensure-Milestone "Sprint 8" "Partenariat et OCR (2 sem.)"
$ms[9]  = Ensure-Milestone "Sprint 9" "Notifications et rappels (2 sem.)"
$ms[10] = Ensure-Milestone "Sprint 10" "Integration bancaire (2 sem.)"
$ms[11] = Ensure-Milestone "Sprint 11" "Connecteur Claude MCP (1 sem.)"

function New-StoryIssue {
  param(
    [string]$UsId,
    [string]$Title,
    [string]$Epic,
    [string]$Description,
    [string[]]$Criteria,
    [int]$Points,
    [string]$Priority,
    [int]$Sprint,
    [string[]]$ExtraLabels
  )

  $existing = gh issue list -R $Repo --state all --search "$UsId in:title" --json number,title --jq ".[].title" 2>$null
  if ($existing -match [regex]::Escape($UsId)) {
    Write-Host "  SKIP $UsId (already exists)"
    return
  }

  $prioLabel = switch ($Priority.ToLower()) {
    "haute" { "prio:haute" }
    "moyenne" { "prio:moyenne" }
    default { "prio:basse" }
  }
  $ptsLabel = "pts:$Points"
  $sprintLabel = "sprint-$Sprint"
  $labels = @($ExtraLabels + @($sprintLabel, $prioLabel, $ptsLabel) | Select-Object -Unique)

  $criteriaMd = ($Criteria | ForEach-Object { "- [ ] $_" }) -join "`n"
  $body = @"
## $UsId

**Epic :** $Epic  
**Sprint :** $Sprint · **Points :** $Points · **Priorite :** $Priority

## Description
$Description

## Criteres d'acceptation
$criteriaMd

## Definition of Done
- [ ] Code merge via PR (`Closes #n`)
- [ ] Tests CI verts
- [ ] OpenAPI / README a jour si applicable
"@

  $labelArgs = @()
  foreach ($l in $labels) { $labelArgs += @("--label", $l) }
  $milestoneTitle = "Sprint $Sprint"

  $url = gh issue create -R $Repo --title $Title --body $body --milestone $milestoneTitle @labelArgs
  Write-Host "  OK $UsId -> $url"
}

Write-Host "== Issues Sprint 2+ (US-010 .. US-054) =="

# --- SPRINT 2 ---
New-StoryIssue "US-010" "[FEAT] US-010 Gestion des revenus (CRUD)" "E2 Revenus, depenses, dettes" `
  "En tant qu'utilisateur, je veux saisir mes revenus (salaire, primes, freelance, passifs) afin de suivre ma capacite d'epargne." `
  @("Endpoints CRUD /incomes, filtres sur l'utilisateur connecte.","Champs : type, montant, devise, date, recurrence.","Validation : montant > 0, date valide.","Tests d'integration (CRUD).") `
  3 "Haute" 2 @("feat","epic:finance")

New-StoryIssue "US-011" "[FEAT] US-011 Gestion des depenses par categorie (CRUD)" "E2 Revenus, depenses, dettes" `
  "En tant qu'utilisateur, je veux enregistrer mes depenses par categorie afin de comprendre mes habitudes financieres." `
  @("Endpoints CRUD /expenses ; categories predefinies.","Indicateur depense deductible (booleen).","Filtre par periode et categorie.","Champ category_source (manuel / auto) pour NLP futur.") `
  2 "Haute" 2 @("feat","epic:finance")

New-StoryIssue "US-012" "[FEAT] US-012 Gestion des dettes et echeances (CRUD)" "E2 Revenus, depenses, dettes" `
  "En tant qu'utilisateur, je veux enregistrer mes dettes afin qu'elles soient prises en compte selon la regle applicable." `
  @("Endpoints CRUD /debts : creancier, montant restant, echeance, type.","Champ due_within_hawl.","La deductibilite est decidee par le moteur, pas ici.") `
  3 "Haute" 2 @("feat","epic:finance")

New-StoryIssue "US-013" "[FEAT] US-013 Declaration des liquidites et de l'epargne" "E3 Actifs" `
  "En tant qu'utilisateur, je veux declarer mes liquidites et mon epargne afin de les inclure dans le calcul." `
  @("CRUD /assets pour cash et savings.","Champs : montant, devise, date d'acquisition/hawl.","Validation montants/dates ; messages FR clairs.") `
  3 "Haute" 2 @("feat","epic:assets")

New-StoryIssue "US-014" "[FEAT] US-014 Declaration de l'or et de l'argent (conserve / porte)" "E3 Actifs" `
  "En tant qu'utilisateur, je veux declarer mon or et mon argent avec leur type d'usage afin que bijoux portes et or conserve soient traites selon la regle." `
  @("Champs : type (conserve/porte/investissement), poids g, carat, valeur optionnelle, date.","Conversion en or pur documentee et testee.","Alerte incoherence (poids negatif, carat > 24).","Support argent metal.") `
  5 "Haute" 2 @("feat","epic:assets")

New-StoryIssue "US-015" "[FEAT] US-015 Ecrans de saisie financiere (revenus, depenses, dettes, actifs)" "E2 Revenus, depenses, dettes" `
  "En tant qu'utilisateur, je veux des formulaires clairs afin de renseigner ma situation en quelques minutes." `
  @("Ecrans listes + formulaires pour revenus, depenses, dettes, actifs.","Validation client alignee API.","Indicateur de progression du profil financier.","Parcours teste sur mobile.") `
  5 "Haute" 2 @("feat","epic:finance")

# --- SPRINT 3 ---
New-StoryIssue "US-016" "[FEAT] US-016 Client Zakati API avec cache Redis" "E4 Moteur de regles" `
  "En tant que systeme, je veux lire les donnees officielles (nisab, asnaf) depuis Zakati API afin de ne pas les coder en dur." `
  @("Client HTTP data/{annee}/{pays}.json.","Validation schema publie.","Cache Redis + repli derniere valeur.","Tests avec mocks.") `
  3 "Haute" 3 @("feat","epic:rules-engine")

New-StoryIssue "US-017" "[FEAT] US-017 Profil de regles Tunisie (JSON) avec statuts de validation" "E4 Moteur de regles" `
  "En tant que Product Owner, je veux un profil de regles pour la Tunisie, avec points non valides marques, afin que le moteur n'invente rien." `
  @("Fichier rules/tunisia.json complet.","Champs non valides = to_validate.","JSON Schema + test echec si champ manquant.","Chaque regle a une source URL.","Ajouter un pays = ajouter un fichier sans modifier le code.") `
  3 "Haute" 3 @("feat","epic:rules-engine")

New-StoryIssue "US-018" "[FEAT] US-018 Moteur : zakat sur l'or conserve" "E4 Moteur de regles" `
  "En tant qu'utilisateur, je veux que ma zakat sur l'or conserve soit calculee selon le nisab afin de connaitre le montant exact." `
  @("Fonction pure zakat_engine.calculate sans dependance web.","Or conserve >= nisab 85g -> 2.5% sinon 0 + explication.","Resultat structure (base, nisab, taux, etapes, source).","Cas ref : 100g, 84g, 85g.","Exec < 200 ms.") `
  3 "Haute" 3 @("feat","epic:rules-engine")

New-StoryIssue "US-019" "[FEAT] US-019 Moteur : liquidites, epargne, nisab monetaire et hawl" "E4 Moteur de regles" `
  "En tant qu'utilisateur, je veux que mes liquidites et epargne soient zakatees si elles atteignent le nisab et ont ete detenues un an." `
  @("Base = actifs zakatables - dettes deductibles selon regle.","Verif nisab monetaire et hawl.","Hawl non atteint -> 0 + date previsionnelle.","Cas ref : sous nisab, pile nisab, hawl incomplet.") `
  5 "Haute" 3 @("feat","epic:rules-engine")

New-StoryIssue "US-020" "[FEAT] US-020 Moteur : bijoux portes et dettes selon la regle de l'autorite" "E4 Moteur de regles" `
  "En tant qu'utilisateur, je veux savoir si mes bijoux portes et mes dettes comptent selon la regle de ma reference." `
  @("Methodes : exempt, excess_over_uruf, full_if_over_uruf, full.","Si to_validate : afficher les deux scenarios sans choisir.","Deduction dettes pilotee uniquement par la regle.","Test Selangor 800g pour independance pays.") `
  5 "Haute" 3 @("feat","epic:rules-engine")

New-StoryIssue "US-021" "[FEAT] US-021 Prix de l'or en TND par gramme (source et repli manuel)" "E4 Moteur de regles" `
  "En tant qu'utilisateur, je veux que la valeur de mon or soit estimee avec un prix du jour, ou saisir ce prix moi-meme." `
  @("Prix depuis source documentee (API ou nisab CDN) avec date.","Saisie manuelle possible.","Prix + date dans le detail calcul.","Mise en cache.") `
  3 "Haute" 3 @("feat","epic:rules-engine")

# --- SPRINT 4 ---
New-StoryIssue "US-022" "[FEAT] US-022 Endpoint de calcul et historique des calculs" "E5 Calcul, explication, export" `
  "En tant qu'utilisateur, je veux lancer un calcul global et conserver son historique afin de comparer d'une annee a l'autre." `
  @("POST /zakat/calculate assemble profil/actifs/dettes/regles.","Resultat enregistre dans CalculZakat.","GET /zakat/history et GET /zakat/{id}.","Calculs immuables apres creation.") `
  3 "Haute" 4 @("feat","epic:calcul")

New-StoryIssue "US-023" "[FEAT] US-023 Ecran de resultat detaille et explicable" "E5 Calcul, explication, export" `
  "En tant qu'utilisateur, je veux voir comment ma zakat a ete calculee afin de comprendre et de faire confiance au resultat." `
  @("Affichage regle, autorite, nisab, base, deductions, taux, montant, date.","Lien source de chaque regle.","Avertissement visible ne remplace pas un mufti.","Regles to_validate signalees.","Temps total < 3 min profil complet.") `
  5 "Haute" 4 @("feat","epic:calcul")

New-StoryIssue "US-024" "[FEAT] US-024 Export PDF du recapitulatif de zakat" "E5 Calcul, explication, export" `
  "En tant qu'utilisateur, je veux exporter mon recapitulatif en PDF afin de le conserver ou le presenter a une institution." `
  @("PDF serveur avec contenu resultat + version regles.","Avertissement et sources inclus.","Nom fichier zakati-recap-AAAA-MM-JJ.pdf.","Pas de fuite donnees autre utilisateur.") `
  3 "Haute" 4 @("feat","epic:calcul")

New-StoryIssue "US-025" "[FEAT] US-025 Dashboard utilisateur (revenus, depenses, actifs)" "E6 Dashboard" `
  "En tant qu'utilisateur, je veux visualiser l'evolution de mes revenus, depenses et actifs afin de suivre ma situation." `
  @("Graphiques revenus vs depenses, repartition actifs, evolution zakat.","Endpoint /dashboard/summary.","Etat vide soigne.","Lisible mobile.") `
  5 "Moyenne" 4 @("feat","epic:dashboard")

New-StoryIssue "US-026" "[FEAT] US-026 Alerte vous approchez du nisab" "E6 Dashboard" `
  "En tant qu'utilisateur, je veux etre prevenu quand mon patrimoine approche du nisab afin d'anticiper ma zakat." `
  @("Seuil configurable (ex. 90% nisab).","Message dashboard avec montant restant.","N'utilise que les valeurs du moteur.") `
  2 "Moyenne" 4 @("feat","epic:dashboard")

New-StoryIssue "US-027" "[FEAT] US-027 Estimation mensuelle pour planifier le paiement" "E6 Dashboard" `
  "En tant qu'utilisateur, je veux connaitre le montant mensuel a mettre de cote afin de payer ma zakat sans difficulte." `
  @("Montant mensuel = zakat estimee / mois restants avant hawl.","Affiche date d'echeance.","Message clair si aucune zakat due.") `
  2 "Moyenne" 4 @("feat","epic:dashboard")

# --- SPRINT 5 ---
New-StoryIssue "US-028" "[FEAT] US-028 Referentiel des 8 categories d'asnaf" "E7 Recommandation asnaf" `
  "En tant que systeme, je veux un referentiel des huit categories d'asnaf afin de proposer une repartition coherente." `
  @("Categories depuis Zakati API (FR/AR/EN).","Table CategorieAsnaf synchronisee.","Endpoint GET /asnaf.") `
  2 "Moyenne" 5 @("feat","epic:asnaf")

New-StoryIssue "US-029" "[FEAT] US-029 Recommandation simple d'affectation, validee ou refusee par l'utilisateur" "E7 Recommandation asnaf" `
  "En tant qu'utilisateur, je veux une proposition de repartition de ma zakat vers les asnaf, que je peux modifier ou refuser." `
  @("Proposition par regles/ponderations configurables.","Chaque proposition expliquee.","Ajuster %, valider ou refuser ; statut enregistre.","Aucun paiement/transfert.","Texte : recommandation n'est pas decision finale.") `
  5 "Moyenne" 5 @("feat","epic:asnaf")

New-StoryIssue "US-030" "[FEAT] US-030 Base de connaissances RAG validee (ingestion et indexation)" "E8 Assistant RAG" `
  "En tant que systeme, je veux indexer uniquement des documents valides afin que l'assistant ne puisse pas inventer de regle." `
  @("Dossier knowledge/ avec metadonnees.","Pipeline chunking/vectorisation (Chroma/FAISS/Qdrant).","Chaque fragment conserve sa source.","Script reindexation.","15-20 questions de test.") `
  5 "Moyenne" 5 @("feat","epic:rag")

New-StoryIssue "US-031" "[FEAT] US-031 Assistant FAQ source avec appel de fonction vers le moteur" "E8 Assistant RAG" `
  "En tant qu'utilisateur, je veux poser mes questions sur la zakat et obtenir des reponses sourcees." `
  @("POST /assistant/ask.","Calculs via function call au zakat_engine.","Cite sources ; sinon dit ne sait pas.","Refuse d'emettre une fatwa.","Exemple 100g or conserve valide.","100% reponses test avec source.","UI chat simple.") `
  8 "Moyenne" 5 @("feat","epic:rag")

# --- SPRINT 6 ---
New-StoryIssue "US-032" "[SEC] US-032 Renforcement de la securite" "E9 Qualite et mise en production" `
  "En tant qu'utilisateur, je veux que mes donnees financieres soient protegees afin d'utiliser l'application en confiance." `
  @("Chiffrement champs sensibles ou volume documente.","Rate limiting auth + assistant.","Headers securite, CORS restrictif, HTTPS.","Dependabot + OWASP documente.","Aucune donnee sensible dans les logs.") `
  3 "Haute" 6 @("sec","epic:release")

New-StoryIssue "US-033" "[OPS] US-033 Deploiement staging et production avec supervision de base" "E9 Qualite et mise en production" `
  "En tant que developpeur, je veux deployer automatiquement l'application afin de la presenter en ligne." `
  @("Images Docker CI deployees.","Secrets hors depot.","Sauvegarde auto DB.","Supervision /health + alertes.") `
  3 "Haute" 6 @("ops","epic:release")

New-StoryIssue "US-034" "[TEST] US-034 Tests de bout en bout du parcours de demonstration" "E9 Qualite et mise en production" `
  "En tant que developpeur, je veux automatiser le parcours principal afin de detecter toute regression avant la soutenance." `
  @("Scenario Playwright : inscription -> revenus -> 100g or -> calcul -> resultat -> PDF.","Execute en CI sur main.","Cas de reference moteur 100% conformes.") `
  2 "Haute" 6 @("test","epic:release")

New-StoryIssue "US-035" "[DOC] US-035 Documentation finale et video de demonstration" "E9 Qualite et mise en production" `
  "En tant que Product Owner, je veux une documentation complete et une demo enregistree afin de livrer le projet." `
  @("README install/architecture/ajout pays + OpenAPI.","Guide ajouter un pays teste.","Video 3-5 min parcours.","Liste limites et to_validate.") `
  2 "Haute" 6 @("docs","epic:release")

# --- SPRINT 7 ---
New-StoryIssue "US-036" "[FEAT] US-036 Gestion des utilisateurs et des profils de regles (admin)" "E10 Admin et institutions" `
  "En tant qu'administrateur, je veux gerer les utilisateurs et les profils de regles afin de superviser la plateforme." `
  @("Liste users role/statut sans donnees financieres.","Consultation profils regles et statut.","Actions admin dans journal audit.","Acces reserve role admin.") `
  5 "Moyenne" 7 @("feat","epic:admin")

New-StoryIssue "US-037" "[FEAT] US-037 Dashboard administrateur : collecte et distribution" "E10 Admin et institutions" `
  "En tant qu'administrateur, je veux suivre les montants collectes et distribues afin de mesurer l'impact." `
  @("KPIs : users actifs, zakat calculee, repartition asnaf.","Donnees agreges anonymisees.","Filtres periode.","Export CSV.") `
  5 "Moyenne" 7 @("feat","epic:admin")

New-StoryIssue "US-038" "[FEAT] US-038 Anomalies et beneficiaires prioritaires (admin)" "E10 Admin et institutions" `
  "En tant qu'administrateur, je veux reperer les anomalies et les beneficiaires prioritaires afin d'orienter les actions." `
  @("Liste anomalies avec statut traitement.","Classement besoins asnaf sans donnees perso.","Aucune decision auto : admin valide/rejette.") `
  3 "Basse" 7 @("feat","epic:admin")

New-StoryIssue "US-039" "[FEAT] US-039 Espace institution de zakat (role et comptes partenaires)" "E11 Partenariat institutions" `
  "En tant qu'institution de zakat, je veux un espace dedie afin de suivre les collectes et la repartition." `
  @("Role institution avec perimetre limite.","Compte cree par admin.","Page suivi montants / asnaf.") `
  5 "Basse" 7 @("feat","epic:partner")

# --- SPRINT 8 ---
New-StoryIssue "US-040" "[FEAT] US-040 Don ou transmission de zakat a une institution partenaire (avec consentement)" "E11 Partenariat institutions" `
  "En tant qu'utilisateur, je veux transmettre ma repartition validee a une institution partenaire afin de faciliter le paiement." `
  @("Consentement explicite revocable.","Partage limite au montant + repartition.","Aucun paiement par Zakati.","Statut partage trace.") `
  5 "Basse" 8 @("feat","sec","epic:partner")

New-StoryIssue "US-041" "[FEAT] US-041 API et export pour partenaires" "E11 Partenariat institutions" `
  "En tant qu'institution partenaire, je veux recuperer les donnees agreges via une API afin de les integrer a mes outils." `
  @("Cles API par institution, revocables, rate limit.","Endpoints lecture seule agreges anonymises.","OpenAPI dedie.") `
  5 "Basse" 8 @("feat","epic:partner")

New-StoryIssue "US-042" "[FEAT] US-042 Televersement securise de documents (recus, releves)" "E12 OCR" `
  "En tant qu'utilisateur, je veux televerser un recu ou un releve afin d'eviter la saisie manuelle." `
  @("Formats PDF/JPG/PNG ; taille max.","Stockage chiffre, proprietaire seul.","Suppression possible a tout moment.") `
  3 "Basse" 8 @("feat","sec","epic:ocr")

New-StoryIssue "US-043" "[FEAT] US-043 Extraction OCR des montants, dates et libelles" "E12 OCR" `
  "En tant qu'utilisateur, je veux que les informations du document soient extraites automatiquement afin de gagner du temps." `
  @("Extraction montant, date, commercant (FR/AR si possible).","Score confiance par champ.","Jeu 20 docs test avec taux mesure.") `
  8 "Basse" 8 @("feat","epic:ocr")

New-StoryIssue "US-044" "[FEAT] US-044 Validation et correction avant import" "E12 OCR" `
  "En tant qu'utilisateur, je veux verifier et corriger les donnees extraites avant leur enregistrement." `
  @("Ecran relecture champs modifiables + confiance.","Rien enregistre sans validation.","Creation depense/revenu depuis document.") `
  5 "Basse" 8 @("feat","epic:ocr")

# --- SPRINT 9 ---
New-StoryIssue "US-045" "[FEAT] US-045 Moteur de rappels et preferences de notification" "E13 Notifications" `
  "En tant qu'utilisateur, je veux choisir quels rappels recevoir et sur quel canal afin de ne pas manquer mes echeances." `
  @("Types : approche nisab, hawl, montant mensuel, repartition non validee.","Preferences par canal et type.","Worker + file sans doublons.","Consentement + desinscription 1 clic.") `
  5 "Moyenne" 9 @("feat","epic:notif")

New-StoryIssue "US-046" "[FEAT] US-046 Notifications par email" "E13 Notifications" `
  "En tant qu'utilisateur, je veux recevoir mes rappels par email afin d'etre prevenu simplement." `
  @("SMTP ou API transactionnelle.","Modeles FR + lien desinscription.","Aucun montant sensible dans l'objet.") `
  2 "Moyenne" 9 @("feat","epic:notif")

New-StoryIssue "US-047" "[FEAT] US-047 Notifications par bot Telegram" "E13 Notifications" `
  "En tant qu'utilisateur, je veux recevoir mes rappels sur Telegram afin de les voir rapidement." `
  @("Liaison compte par code usage unique.","Rappels + /stop.","Token bot hors depot.") `
  3 "Moyenne" 9 @("feat","epic:notif")

New-StoryIssue "US-048" "[FEAT] US-048 Notifications WhatsApp" "E13 Notifications" `
  "En tant qu'utilisateur, je veux recevoir mes rappels sur WhatsApp afin d'utiliser mon canal habituel." `
  @("API officielle WhatsApp Business (templates).","Opt-in et desinscription.","Messages courts sans details financiers.","Cout/delai approbation documentes.") `
  5 "Basse" 9 @("feat","epic:notif")

# --- SPRINT 10 ---
New-StoryIssue "US-049" "[FEAT] US-049 Import de releves bancaires (CSV / PDF) valide par l'utilisateur" "E14 Integration bancaire" `
  "En tant qu'utilisateur, je veux importer un releve bancaire afin d'alimenter revenus/depenses sans connexion directe." `
  @("Import CSV mapping colonnes ; PDF via OCR.","Detection doublons.","Validation utilisateur avant enregistrement.") `
  3 "Moyenne" 10 @("feat","epic:bank")

New-StoryIssue "US-050" "[FEAT] US-050 Connexion bancaire securisee via un aggregateur (Open Banking)" "E14 Integration bancaire" `
  "En tant qu'utilisateur, je veux connecter mon compte bancaire afin de synchroniser soldes et transactions." `
  @("Faisabilite aggregateur banques tunisiennes d'abord.","Consentement lecture seule revocable.","Aucun identifiant bancaire stocke.","Si impossible, abandon au profit US-049.") `
  8 "Basse" 10 @("feat","sec","epic:bank")

New-StoryIssue "US-051" "[FEAT] US-051 Synchronisation des soldes et categorisation des transactions" "E14 Integration bancaire" `
  "En tant qu'utilisateur, je veux que mes soldes et transactions soient synchronises et classes afin de calculer ma zakat sur des donnees a jour." `
  @("MAJ planifiee soldes pour le moteur.","Categorisation (regles puis NLP).","Correction/exclusion par utilisateur.") `
  8 "Basse" 10 @("feat","epic:bank")

# --- SPRINT 11 ---
New-StoryIssue "US-052" "[FEAT] US-052 Serveur MCP Zakati en lecture seule avec authentification OAuth" "E15 Connecteur Claude (MCP)" `
  "En tant qu'utilisateur de Claude, je veux connecter mon compte Zakati a Claude afin de consulter ma situation zakat." `
  @("Serveur MCP HTTPS teste avec MCP Inspector.","OAuth navigateur sans partager mot de passe.","Lecture seule uniquement.","Acces revocable depuis Zakati.","Rate limit + audit log.") `
  5 "Basse" 11 @("feat","sec","epic:mcp")

New-StoryIssue "US-053" "[FEAT] US-053 Outils MCP : resume zakat et rappels a venir" "E15 Connecteur Claude (MCP)" `
  "En tant qu'utilisateur de Claude, je veux demander mes rappels et mon resume zakat afin d'etre informe dans mon assistant." `
  @("Outil get_upcoming_reminders.","Outil get_zakat_summary avec avertissement mufti.","Outil calculate_zakat via zakat_engine.","Donnees minimales exposees.","Descriptions outils claires.") `
  3 "Basse" 11 @("feat","epic:mcp")

New-StoryIssue "US-054" "[FEAT] US-054 Canal Claude (MCP) dans les preferences de notification" "E15 Connecteur Claude (MCP)" `
  "En tant qu'utilisateur, je veux activer ou desactiver le canal Claude afin de controler quelles donnees Claude peut consulter." `
  @("Option preferences (US-045) + consentement.","Choix types rappels visibles Claude.","Guide Connecter Zakati a Claude.") `
  2 "Basse" 11 @("feat","epic:mcp")

Write-Host ""
Write-Host "== Summary =="
gh issue list -R $Repo --state all --limit 100
Write-Host ""
Write-Host "Open count:"
gh issue list -R $Repo --state open --json number --jq "length"
Write-Host "All count:"
gh issue list -R $Repo --state all --json number --jq "length"
