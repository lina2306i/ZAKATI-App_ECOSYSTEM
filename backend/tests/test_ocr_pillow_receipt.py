"""Test OCR behavior on a 600x800 Pillow image with drawn text (no OCR engine -> needs_review, nulls)."""

import io

from PIL import Image, ImageDraw

from app.services.ocr_service import extract_receipt_fields


def test_pillow_600x800_drawn_text_returns_needs_review_with_nulls():
    img = Image.new("RGB", (600, 800), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((40, 60), "Carrefour Tunisie", fill=(0, 0, 0))
    draw.text((40, 120), "Date: 15/11/2026", fill=(0, 0, 0))
    draw.text((40, 180), "Total TTC: 120.500 TND", fill=(0, 0, 0))

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    res = extract_receipt_fields(buf.getvalue(), "receipt_600x800.png")

    assert res["needs_review"] is True
    assert res["montant"] is None
    assert res["commercant"] is None
    assert res["detected_currency"] is None
