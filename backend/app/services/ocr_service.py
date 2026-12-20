"""OCR extraction service for receipts/statements in French and Arabic (US-043)."""

import re
from datetime import date

AMOUNT_PATTERNS = [
    re.compile(
        r"(?:total|montant|ttc|net\s*[aà]\s*payer|amount|المبلغ|الإجمالي|المجموع)\s*[:=\-]?\s*"
        r"(\d+(?:[.,]\d{1,3})?)\s*(?:tnd|dt|eur|usd|د\.ت|دينار)?",
        re.IGNORECASE,
    ),
    re.compile(r"(\d+[.,]\d{2,3})\s*(?:tnd|dt|eur|usd|د\.ت)", re.IGNORECASE),
    re.compile(r"(\d+[.,]\d{2,3})"),
]

DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ymd"),
    (re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b"), "dmy"),
    (re.compile(r"\b(\d{2})-(\d{2})-(\d{4})\b"), "dmy"),
]

MERCHANT_PREFIX = re.compile(
    r"(?:commer[çc]ant|magasin|fournisseur|merchant|vendor|المتجر|البائع|المؤسسة)\s*[:\-]\s*(.+)",
    re.IGNORECASE,
)

CATEGORY_KEYWORDS = {
    "loyer": ("loyer", "bail", "appartement", "كراء", "إيجار"),
    "alimentation": ("carrefour", "monoprix", "aziza", "mg", "alimentation", "supermarché", "مواد غذائية", "مغازة"),
    "transport": ("bolt", "uber", "taxi", "carburant", "sncft", "نقل", "وقود"),
    "sante": ("pharmacie", "clinique", "médecin", "santé", "صيدلية", "طبيب", "صحة"),
    "education": ("école", "université", "librairie", "éducation", "مدرسة", "جامعة", "تعليم"),
}


def _extract_text_from_bytes(raw: bytes, filename: str) -> str:
    text = raw.decode("utf-8", errors="ignore")
    # If binary PDF/image contains readable ASCII/UTF-8 fragments, combine with filename hints
    printable = " ".join(re.findall(r"[\wÀ-ÿ\u0600-\u06FF.,:/\-]{2,}", text))
    if len(printable) < 8:
        printable = filename.replace("_", " ").replace("-", " ")
    return printable


def _infer_category(text: str) -> str:
    low = text.lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in low for kw in keywords):
            return cat
    return "autre"


def extract_receipt_fields(raw: bytes, filename: str = "") -> dict:
    """Extract amount, date, merchant, and suggested category with per-field confidence."""
    text = _extract_text_from_bytes(raw, filename)

    # 1. Amount
    montant = None
    montant_conf = 0.0
    for idx, pat in enumerate(AMOUNT_PATTERNS):
        m = pat.search(text)
        if m:
            montant = f"{float(m.group(1).replace(',', '.')):.3f}"
            montant_conf = 0.94 if idx == 0 else (0.85 if idx == 1 else 0.72)
            break

    # 2. Date
    extracted_date = None
    date_conf = 0.0
    for pat, fmt in DATE_PATTERNS:
        m = pat.search(text)
        if m:
            if fmt == "ymd":
                extracted_date = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
            else:
                extracted_date = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
            date_conf = 0.92
            break
    if extracted_date is None:
        extracted_date = date.today().isoformat()
        date_conf = 0.35

    # 3. Merchant
    commercant = None
    commercant_conf = 0.0
    m_merch = MERCHANT_PREFIX.search(text)
    if m_merch:
        commercant = m_merch.group(1).strip()[:80]
        commercant_conf = 0.91
    else:
        lines = [ln.strip() for ln in raw.decode("utf-8", errors="ignore").splitlines() if ln.strip()]
        for ln in lines[:4]:
            if not any(ch.isdigit() for ch in ln) and 2 <= len(ln) <= 60:
                commercant = ln
                commercant_conf = 0.76
                break
    if not commercant:
        commercant = filename.rsplit(".", 1)[0][:60] if filename else "Document"
        commercant_conf = 0.40

    return {
        "montant": montant,
        "date_operation": extracted_date,
        "commercant": commercant,
        "suggested_category": _infer_category(f"{commercant} {text}"),
        "confidence": {
            "montant": montant_conf,
            "date_operation": date_conf,
            "commercant": commercant_conf,
        },
    }
