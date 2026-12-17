from app.models import (
    Actif,
    CalculZakat,
    CategorieAsnaf,
    JournalAudit,
    PaysRegle,
    RepartitionAsnaf,
    RevenuDepense,
    User,
)


def test_model_table_names() -> None:
    assert User.__tablename__ == "users"
    assert RevenuDepense.__tablename__ == "revenus_depenses"
    assert Actif.__tablename__ == "actifs"
    assert CalculZakat.__tablename__ == "calculs_zakat"
    assert CategorieAsnaf.__tablename__ == "categories_asnaf"
    assert RepartitionAsnaf.__tablename__ == "repartitions_asnaf"
    assert PaysRegle.__tablename__ == "pays_regles"
    assert JournalAudit.__tablename__ == "journal_audit"
