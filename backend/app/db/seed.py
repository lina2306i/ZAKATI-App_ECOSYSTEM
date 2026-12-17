"""Development seed data — Tunisia rules + 8 asnaf categories."""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CategorieAsnaf, PaysRegle

ASNAF_SEED = [
    ("الفقراء", "Al-Fuqara", "The poor", "Persons with insufficient means."),
    ("المساكين", "Al-Masakin", "The needy", "Persons in hardship needing assistance."),
    ("العاملون عليها", "Al-Amilina Alayha", "Zakat administrators", "Those who collect and administer Zakat."),
    ("المؤلفة قلوبهم", "Al-Mu'allafati Qulubuhum", "Hearts to be reconciled", "Those whose hearts are to be inclined."),
    ("في الرقاب", "Fi al-Riqab", "Freeing captives", "Emancipation / liberation causes."),
    ("الغارمون", "Al-Gharimin", "Debtors", "Insolvent debtors."),
    ("في سبيل الله", "Fi Sabilillah", "In the cause of God", "Public-interest causes in the path of God."),
    ("ابن السبيل", "Ibn al-Sabil", "Wayfarer", "Stranded travelers."),
]


def seed_reference_data(session: Session) -> None:
    existing = session.scalar(select(CategorieAsnaf).limit(1))
    if existing is None:
        for ar, en, fr, desc in ASNAF_SEED:
            session.add(
                CategorieAsnaf(code_arabe=ar, libelle_en=en, libelle_fr=fr, description=desc)
            )

    tn = session.get(PaysRegle, {"code_iso": "TN", "annee_hegire": 1448, "region_etat": ""})
    if tn is None:
        session.add(
            PaysRegle(
                code_iso="TN",
                nom_pays="Tunisia",
                region_etat="",
                annee_hegire=1448,
                nisab_or_grammes=Decimal("85"),
                nisab_argent_grammes=Decimal("595"),
                nisab_cash=Decimal("34369.356"),
                taux_pourcentage=Decimal("2.50"),
                devise="TND",
                url_decret_officiel=(
                    "https://lina2306i.github.io/zakati-api/data/1448/tn.json"
                ),
                statut="validé",
            )
        )
    session.commit()
