"""OCR extraction service with strict binary/JSONB sanitization and currency detection (US-043 / Fix Sprint 8)."""

import re
from typing import Any

BINARY_MAGIC_PREFIXES = (b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"%PDF-", b"PK\x03\x04")
BINARY_MARKERS = re.compile(r"\b(?:JFIF|Exif|IHDR|IDAT|IEND|endobj|endstream|xref|trailer)\b", re.IGNORECASE)

AMOUNT_PATTERNS = [
    re.compile(
        r"(?:total\s*ttc|total\s*net|net\s*[aà]\s*payer|total|montant|ttc|amount|المبلغ|الإجمالي|المجموع)\s*[:=\-]?\s*"
        r"(\d+(?:[.,]\d{1,3})?)\s*(?:tnd|dt|eur|usd|sar|aed|mad|dzd|myr|€|\$|د\.ت|دينار)?",
        re.IGNORECASE,
    ),
    re.compile(r"(\d+[.,]\d{2,3})\s*(?:tnd|dt|eur|usd|sar|aed|mad|dzd|myr|€|\$|د\.ت)", re.IGNORECASE),
    re.compile(r"(?:^|\s)(\d+[.,]\d{2,3})(?:\s|$)"),
]

DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "ymd"),
    (re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b"), "dmy"),
    (re.compile(r"\b(\d{2})-(\d{2})-(\d{4})\b"), "dmy"),
]

CURRENCY_PATTERNS = [
    ("TND", re.compile(r"\b(?:TND|DT)\b|د\.ت|دينار", re.IGNORECASE)),
    ("EUR", re.compile(r"\bEUR\b|€", re.IGNORECASE)),
    ("USD", re.compile(r"\bUSD\b|\$", re.IGNORECASE)),
    ("SAR", re.compile(r"\bSAR\b|ر\.س", re.IGNORECASE)),
    ("AED", re.compile(r"\bAED\b|د\.إ", re.IGNORECASE)),
    ("MAD", re.compile(r"\bMAD\b|د\.م", re.IGNORECASE)),
    ("DZD", re.compile(r"\bDZD\b|د\.ج", re.IGNORECASE)),
    ("MYR", re.compile(r"\bMYR\b|\bRM\b", re.IGNORECASE)),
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

INCOME_KEYWORDS = ("salaire", "paie", "virement reçu", "remboursement", "honoraires", "revenu", "salary", "payroll", "راتب")


def sanitize_text(value: str, *, max_length: int = 1000) -> str:
    """Strip NUL bytes, non-printable control chars (except \\n/\\r/\\t), and enforce valid UTF-8."""
    cleaned = value.encode("utf-8", errors="ignore").decode("utf-8", errors="ignore")
    cleaned = cleaned.replace("\x00", "")
    cleaned = "".join(
        ch for ch in cleaned if ch in ("\n", "\r", "\t") or ord(ch) >= 32
    )
    return cleaned.strip()[:max_length]


def sanitize_json_value(value: Any, *, max_length: int = 1000) -> Any:
    """Recursively sanitize any value before PostgreSQL JSONB persistence."""
    if isinstance(value, str):
        return sanitize_text(value, max_length=max_length)
    if isinstance(value, dict):
        return {
            sanitize_text(str(k), max_length=120): sanitize_json_value(v, max_length=max_length)
            for k, v in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [sanitize_json_value(v, max_length=max_length) for v in value]
    return value


def _looks_binary(raw: bytes) -> bool:
    if not raw:
        return True
    if raw.startswith((b"\xff\xd8\xff", b"\x89PNG", b"GIF8", b"PK\x03\x04")):
        return True
    if raw.startswith(b"%PDF-"):
        # Check whether readable UTF-8 receipt lines exist (e.g. PDF text stream / test fixture)
        sample = sanitize_text(raw.decode("utf-8", errors="ignore"), max_length=4000)
        readable_tokens = re.findall(r"[A-Za-zÀ-ÿ\u0600-\u06FF]{3,}", sample)
        meaningful = [tok for tok in readable_tokens if not BINARY_MARKERS.fullmatch(tok)]
        return len(meaningful) < 3
    nul_ratio = raw.count(b"\x00") / max(1, len(raw))
    if nul_ratio > 0.05:
        sample = sanitize_text(raw.decode("utf-8", errors="ignore"), max_length=4000)
        readable_tokens = re.findall(r"[A-Za-zÀ-ÿ\u0600-\u06FF]{3,}", sample)
        return len(readable_tokens) < 3
    return False


def _extract_text_from_bytes(raw: bytes) -> str:
    if _looks_binary(raw):
        return ""
    decoded = sanitize_text(raw.decode("utf-8", errors="ignore"), max_length=8000)
    # Remove binary marker noise if present
    cleaned = BINARY_MARKERS.sub(" ", decoded)
    return sanitize_text(cleaned, max_length=4000)


def _infer_category(text: str) -> str:
    low = text.lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in low for kw in keywords):
            return cat
    return "autre"


def _infer_flux_type(text: str) -> str:
    low = text.lower()
    if any(kw in low for kw in INCOME_KEYWORDS):
        return "revenu"
    return "depense"


def _detect_currency(text: str) -> str | None:
    for code, pat in CURRENCY_PATTERNS:
        if pat.search(text):
            return code
    return None


def extract_receipt_fields(raw: bytes, filename: str = "") -> dict:
    """Extract receipt fields safely; flag binary/unreadable docs as needs_review without crashing JSONB."""
    safe_filename = sanitize_text(filename, max_length=160)
    text = _extract_text_from_bytes(raw)
    is_binary_unreadable = len(text) < 4

    # 1. Amount
    montant = None
    montant_conf = 0.0
    if not is_binary_unreadable:
        for idx, pat in enumerate(AMOUNT_PATTERNS):
            m = pat.search(text)
            if m:
                try:
                    val = float(m.group(1).replace(",", "."))
                    if 0 < val < 1_000_000_000:
                        montant = f"{val:.3f}"
                        montant_conf = 0.94 if idx == 0 else (0.85 if idx == 1 else 0.72)
                        break
                except ValueError:
                    continue

    # 2. Date (never invent today's date silently when unreadable)
    extracted_date = None
    date_conf = 0.0
    if not is_binary_unreadable:
        for pat, fmt in DATE_PATTERNS:
            m = pat.search(text)
            if m:
                y, mo, d = (m.group(1), m.group(2), m.group(3)) if fmt == "ymd" else (m.group(3), m.group(2), m.group(1))
                try:
                    if 1 <= int(mo) <= 12 and 1 <= int(d) <= 31:
                        extracted_date = f"{y}-{mo}-{d}"
                        date_conf = 0.92
                        break
                except ValueError:
                    continue

    # 3. Merchant
    commercant = None
    commercant_conf = 0.0
    if not is_binary_unreadable:
        m_merch = MERCHANT_PREFIX.search(text)
        if m_merch:
            commercant = sanitize_text(m_merch.group(1).splitlines()[0], max_length=80)
            commercant_conf = 0.91
        else:
            lines = [sanitize_text(ln, max_length=80) for ln in text.splitlines() if ln.strip()]
            for ln in lines[:4]:
                if not any(ch.isdigit() for ch in ln) and 2 <= len(ln) <= 60 and not BINARY_MARKERS.search(ln):
                    commercant = ln
                    commercant_conf = 0.76
                    break
    # Never invent merchant / amount / currency from filename when there is no text layer
    if not is_binary_unreadable and not commercant and safe_filename:
        stem = safe_filename.rsplit(".", 1)[0]
        if stem and stem.upper() not in {"PNG", "JPG", "JPEG", "PDF"}:
            commercant = sanitize_text(stem, max_length=60)
            commercant_conf = 0.40

    if is_binary_unreadable:
        commercant = None
        commercant_conf = 0.0
        montant = None
        montant_conf = 0.0

    detected_currency = _detect_currency(text) if not is_binary_unreadable else None
    missing_fields = []
    if not montant:
        missing_fields.append("montant")
    if not extracted_date:
        missing_fields.append("date_operation")
    if not commercant:
        missing_fields.append("commercant")

    needs_review = is_binary_unreadable or bool(missing_fields)

    result = {
        "montant": montant,
        "date_operation": extracted_date,
        "commercant": commercant,
        "detected_currency": detected_currency,
        "suggested_type_flux": _infer_flux_type(f"{commercant or ''} {text}"),
        "suggested_category": _infer_category(f"{commercant or ''} {text}"),
        "needs_review": needs_review,
        "missing_fields": missing_fields,
        "confidence": {
            "montant": montant_conf,
            "date_operation": date_conf,
            "commercant": commercant_conf,
        },
    }
    return sanitize_json_value(result)
