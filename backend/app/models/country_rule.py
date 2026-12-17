from decimal import Decimal

from sqlalchemy import Integer, Numeric, PrimaryKeyConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PaysRegle(Base):
    """PAYS_REGLE — cached / local mirror of official country rules (CDN remains source of truth)."""

    __tablename__ = "pays_regles"
    __table_args__ = (PrimaryKeyConstraint("code_iso", "annee_hegire", "region_etat"),)

    code_iso: Mapped[str] = mapped_column(String(2), nullable=False)
    nom_pays: Mapped[str] = mapped_column(String(120), nullable=False)
    region_etat: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    annee_hegire: Mapped[int] = mapped_column(Integer, nullable=False)
    nisab_or_grammes: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    nisab_argent_grammes: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    nisab_cash: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)
    taux_pourcentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("2.50"), nullable=False)
    seuil_uruf_bijoux: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    methode_uruf: Mapped[str | None] = mapped_column(String(120), nullable=True)
    devise: Mapped[str] = mapped_column(String(3), nullable=False)
    url_decret_officiel: Mapped[str | None] = mapped_column(Text, nullable=True)
    statut: Mapped[str] = mapped_column(String(20), default="to_validate", nullable=False)
