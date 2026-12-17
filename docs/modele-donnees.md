# Modèle de données Zakati (Sprint 0)

Schéma aligné sur l'ERD du cahier des charges + backlog US-005.

```mermaid
erDiagram
    users ||--o{ revenus_depenses : declare
    users ||--o{ actifs : possede
    users ||--o{ calculs_zakat : effectue
    users ||--o{ journal_audit : genere
    calculs_zakat ||--o{ repartitions_asnaf : ventile
    categories_asnaf ||--o{ repartitions_asnaf : cible
    pays_regles ||--o{ calculs_zakat : reference

    users {
        uuid id PK
        string nom
        string email UK
        string password_hash
        enum role
        string pays_residence
        string region_etat
        bool consentement_rgpd
    }

    revenus_depenses {
        uuid id PK
        uuid utilisateur_id FK
        enum type_flux
        decimal montant
        string categorie
        bool est_deductible
    }

    actifs {
        uuid id PK
        uuid utilisateur_id FK
        enum type_actif
        decimal quantite_ou_poids
        decimal valeur_monetaire
        bool soumis_uruf
    }

    calculs_zakat {
        uuid id PK
        uuid utilisateur_id FK
        string code_pays
        int annee_hegire
        decimal montant_zakat_total
        jsonb details_calcul
    }

    categories_asnaf {
        int id PK
        string code_arabe
        string libelle_fr
    }

    repartitions_asnaf {
        uuid id PK
        uuid calcul_id FK
        int asnaf_id FK
        decimal pourcentage_attribue
        decimal montant_alloue
    }

    pays_regles {
        string code_iso PK
        int annee_hegire PK
        string region_etat PK
        decimal nisab_cash
        string url_decret_officiel
    }

    journal_audit {
        uuid id PK
        uuid utilisateur_id FK
        enum action
        jsonb details
    }
```

## Tables

| Table | Modèle SQLAlchemy | Rôle |
|---|---|---|
| `users` | `User` | Compte + profil |
| `revenus_depenses` | `RevenuDepense` | Revenus, dépenses, dettes |
| `actifs` | `Actif` | Liquidités, or, investissements |
| `pays_regles` | `PaysRegle` | Miroir local des règles (CDN = source) |
| `calculs_zakat` | `CalculZakat` | Résultats + explication JSON |
| `categories_asnaf` | `CategorieAsnaf` | 8 catégories |
| `repartitions_asnaf` | `RepartitionAsnaf` | Allocation validée |
| `journal_audit` | `JournalAudit` | Traçabilité |

Migration initiale : `backend/alembic/versions/0001_initial_schema.py`.
