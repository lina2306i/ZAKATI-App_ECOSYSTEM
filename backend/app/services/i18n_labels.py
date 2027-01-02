"""FR / EN / AR labels for banking & documents APIs (RTL-ready Arabic strings)."""

from __future__ import annotations

LABELS: dict[str, dict[str, dict[str, str]]] = {
    "document_status": {
        "uploaded": {"fr": "Téléversé", "en": "Uploaded", "ar": "تم الرفع"},
        "extracted": {"fr": "Extrait", "en": "Extracted", "ar": "تم الاستخراج"},
        "needs_review": {"fr": "À revoir", "en": "Needs review", "ar": "يحتاج مراجعة"},
        "validated": {"fr": "Validé", "en": "Validated", "ar": "تم التحقق"},
    },
    "banking_status": {
        "active": {"fr": "Active", "en": "Active", "ar": "نشطة"},
        "reauth_required": {
            "fr": "Réauthentification requise",
            "en": "Re-authentication required",
            "ar": "يلزم إعادة المصادقة",
        },
        "MFA_REQUIRED": {
            "fr": "MFA requis",
            "en": "MFA required",
            "ar": "يلزم التحقق الثنائي",
        },
        "LOGIN_ERROR": {
            "fr": "Erreur de connexion",
            "en": "Login error",
            "ar": "خطأ في تسجيل الدخول",
        },
        "revoked": {"fr": "Révoquée", "en": "Revoked", "ar": "ملغاة"},
    },
    "flux_type": {
        "depense": {"fr": "Dépense", "en": "Expense", "ar": "مصروف"},
        "revenu": {"fr": "Revenu", "en": "Income", "ar": "دخل"},
        "dette": {"fr": "Dette", "en": "Debt", "ar": "دين"},
    },
    "category": {
        "alimentation": {"fr": "Alimentation", "en": "Food", "ar": "تغذية"},
        "loyer": {"fr": "Loyer", "en": "Rent", "ar": "كراء"},
        "transport": {"fr": "Transport", "en": "Transport", "ar": "نقل"},
        "sante": {"fr": "Santé", "en": "Health", "ar": "صحة"},
        "education": {"fr": "Éducation", "en": "Education", "ar": "تعليم"},
        "autre": {"fr": "Autre", "en": "Other", "ar": "أخرى"},
        "court_terme": {"fr": "Court terme", "en": "Short-term", "ar": "قصير الأجل"},
    },
    "error": {
        "document_not_found": {
            "fr": "Document introuvable.",
            "en": "Document not found.",
            "ar": "المستند غير موجود.",
        },
        "bank_connection_not_found": {
            "fr": "Connexion bancaire introuvable.",
            "en": "Bank connection not found.",
            "ar": "الاتصال البنكي غير موجود.",
        },
        "currency_conversion_required_fields": {
            "fr": "Taux de change, date et source obligatoires pour convertir la devise.",
            "en": "Exchange rate, date and source are required to convert currency.",
            "ar": "سعر الصرف والتاريخ والمصدر مطلوبة لتحويل العملة.",
        },
    },
}


def translate_label(namespace: str, key: str, lang: str = "fr") -> str:
    lang = (lang or "fr").lower()
    if lang.startswith("ar"):
        lang = "ar"
    elif lang.startswith("en"):
        lang = "en"
    else:
        lang = "fr"
    entry = (LABELS.get(namespace) or {}).get(key) or {}
    return entry.get(lang) or entry.get("fr") or key


def localize_payload(payload: dict, *, lang: str = "fr") -> dict:
    """Attach *_label fields for known status/type/category keys."""
    out = dict(payload)
    if "status" in out:
        out["status_label"] = translate_label(
            "document_status" if out["status"] in LABELS["document_status"] else "banking_status",
            str(out["status"]),
            lang,
        )
        out["status_dir"] = "rtl" if lang == "ar" else "ltr"
    if "type_flux" in out:
        out["type_flux_label"] = translate_label("flux_type", str(out["type_flux"]), lang)
    if "categorie" in out or "category" in out:
        cat = str(out.get("categorie") or out.get("category") or "")
        out["category_label"] = translate_label("category", cat, lang)
    return out
