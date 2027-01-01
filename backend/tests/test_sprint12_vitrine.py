"""Sprint 12 tests: vitrine routes, zero hardcoded hex across all JSX, FR/EN/AR i18n parity, roadmap doc."""

import re
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
FRONTEND_SRC = ROOT_DIR / "frontend" / "src"


def test_zero_hardcoded_hex_in_all_jsx():
    if not FRONTEND_SRC.exists():
        pytest.skip("frontend/src not mounted in backend-only container")
    jsx_files = list(FRONTEND_SRC.rglob("*.jsx"))
    assert len(jsx_files) >= 10
    offenders = []
    for path in jsx_files:
        content = path.read_text(encoding="utf-8")
        matches = re.findall(r"#[0-9a-fA-F]{3,8}\b", content)
        if matches:
            offenders.append((str(path.relative_to(FRONTEND_SRC)), matches))
    assert offenders == [], f"Hardcoded hex colors found in JSX: {offenders}"


def test_sprint12_vitrine_i18n_parity():
    if not FRONTEND_SRC.exists():
        pytest.skip("frontend/src not mounted in backend-only container")
    tr_text = (FRONTEND_SRC / "i18n" / "translations.js").read_text(encoding="utf-8")
    for key in [
        "skipToContent",
        "heroBadge",
        "heroTitle",
        "heroSubtitle",
        "productGrid",
        "aboutZakatTitle",
        "donationWaysTitle",
        "aboutZakatiTitle",
        "faqTitle",
        "communityTitle",
        "downloadTitle",
        "contactTitle",
        "privacyTitle",
        "termsTitle",
        "sitemapTitle",
        "bannerText",
        "continue",
    ]:
        assert tr_text.count(f"{key}:") == 3, f"Expected 3 translations for key '{key}'"


def test_sprint12_routes_and_roadmap_doc():
    if not FRONTEND_SRC.exists():
        pytest.skip("frontend/src not mounted in backend-only container")
    app_jsx = (FRONTEND_SRC / "App.jsx").read_text(encoding="utf-8")
    for route_path in ['path="privacy"', 'path="terms"', 'path="sitemap"']:
        assert route_path in app_jsx
    assert (ROOT_DIR / "docs" / "roadmap-plateforme.md").exists()
