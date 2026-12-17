import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class CalculZakat(Base):
    """CALCUL_ZAKAT — stored calculation with explainable details_calcul JSON."""

    __tablename__ = "calculs_zakat"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    utilisateur_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code_pays: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    annee_hegire: Mapped[int] = mapped_column(Integer, nullable=False)
    region_etat: Mapped[str] = mapped_column(String(100), nullable=False, default="")

    assiette_brute: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    deductions_totales: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False, default=0)
    assiette_nette: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    taux_applique: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    montant_zakat_total: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    details_calcul: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    date_calcul: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    utilisateur = relationship("User", back_populates="calculs")
    repartitions = relationship(
        "RepartitionAsnaf", back_populates="calcul", cascade="all, delete-orphan"
    )
