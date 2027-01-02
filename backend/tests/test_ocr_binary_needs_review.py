"""Point 1 — OCR on real binary images without a text layer must be needs_review only."""

from pathlib import Path

from app.services.ocr_service import extract_receipt_fields

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def test_blank_png_needs_review_without_amount_merchant_or_currency():
    raw = (FIXTURES / "blank.png").read_bytes()
    assert raw.startswith(b"\x89PNG")
    res = extract_receipt_fields(raw, "Carrefour_ticket.png")
    assert res["needs_review"] is True
    assert res["montant"] is None
    assert res["commercant"] is None  # must NOT invent from filename
    assert res["detected_currency"] is None


def test_blank_jpeg_needs_review_without_amount_merchant_or_currency():
    raw = (FIXTURES / "blank.jpg").read_bytes()
    assert raw.startswith(b"\xff\xd8\xff")
    res = extract_receipt_fields(raw, "Monoprix_2026.jpg")
    assert res["needs_review"] is True
    assert res["montant"] is None
    assert res["commercant"] is None
    assert res["detected_currency"] is None
