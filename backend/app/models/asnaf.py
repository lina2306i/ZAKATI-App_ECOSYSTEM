import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CategorieAsnaf(Base):
    """CATEGORIE_ASNAF — the eight legitimate beneficiary categories."""

    __tablename__ = "categories_asnaf"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code_arabe: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    libelle_fr: Mapped[str] = mapped_column(String(120), nullable=False)
    libelle_en: Mapped[str | None] = mapped_column(String(120), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    repartitions = relationship("RepartitionAsnaf", back_populates="categorie")


class RepartitionAsnaf(Base):
    """REPARTITION_ASNAF — user-validated allocation of a calculation across asnaf."""

    __tablename__ = "repartitions_asnaf"
    __table_args__ = (
        CheckConstraint("pourcentage_attribue >= 0 AND pourcentage_attribue <= 100", name="ck_repart_pct"),
        CheckConstraint("montant_alloue >= 0", name="ck_repart_montant"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    calcul_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("calculs_zakat.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asnaf_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories_asnaf.id", ondelete="RESTRICT"), nullable=False
    )
    pourcentage_attribue: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    montant_alloue: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)

    calcul = relationship("CalculZakat", back_populates="repartitions")
    categorie = relationship("CategorieAsnaf", back_populates="repartitions")
