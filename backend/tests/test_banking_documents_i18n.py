"""Point 4 — /banking and /documents expose FR/EN/AR labels (RTL-ready)."""

from app.services.i18n_labels import translate_label


def test_document_status_translations():
    assert translate_label("document_status", "needs_review", "fr") == "À revoir"
    assert translate_label("document_status", "needs_review", "en") == "Needs review"
    assert translate_label("document_status", "needs_review", "ar") == "يحتاج مراجعة"


def test_banking_connection_status_translations():
    assert translate_label("banking_status", "reauth_required", "fr")
    assert translate_label("banking_status", "reauth_required", "en")
    ar = translate_label("banking_status", "reauth_required", "ar")
    assert ar
    # Arabic script present (RTL content)
    assert any("\u0600" <= ch <= "\u06FF" for ch in ar)


def test_flux_and_category_translations():
    assert translate_label("flux_type", "depense", "fr") == "Dépense"
    assert translate_label("flux_type", "depense", "en") == "Expense"
    assert translate_label("flux_type", "depense", "ar")
    assert translate_label("category", "alimentation", "ar")
    assert translate_label("category", "alimentation", "en") == "Food"


def test_api_error_messages_are_localizable():
    assert translate_label("error", "document_not_found", "fr")
    assert translate_label("error", "document_not_found", "en")
    assert translate_label("error", "document_not_found", "ar")
