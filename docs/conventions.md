# Conventions ZakatiApp

## Branches

```text
feat/US-00x-short-name
fix/US-00x-short-name
chore/US-00x-short-name
docs/US-00x-short-name
```

## Commits (Conventional Commits)

```text
feat(auth): add JWT login endpoints
fix(engine): correct nisab comparison for Tunisia
chore(docker): add redis healthcheck
docs(rules): update Tunisia matrix
test(engine): add cas-de-reference #1
```

## Pull Requests

- Une story = une PR quand c'est possible.
- Mentionner `Closes #n` pour fermer l'issue GitHub.
- CI verte (ruff + pytest + frontend lint/build) avant merge.

## Règles produit (non négociables)

1. Jamais coder un pays en dur — consommer les JSON de [zakati-api](https://github.com/lina2306i/zakati-api).
2. `zakat_engine` est une fonction pure (pas d'I/O web/DB).
3. Tout calcul retourne une explication (règle, nisab, déductions, source).
4. Champ religieux non validé → statut `to_validate`, jamais inventé.
5. Aucune distribution finale sans validation utilisateur.
