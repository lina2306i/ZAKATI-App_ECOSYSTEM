import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import FluxType


class RevenuDepense(Base):
    """REVENU_DEPENSE — income, expense, or debt line items."""

    __tablename__ = "revenus_depenses"
    __table_args__ = (CheckConstraint("montant > 0", name="ck_revenus_depenses_montant_positif"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    utilisateur_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type_flux: Mapped[FluxType] = mapped_column(
        Enum(FluxType, name="flux_type", values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    categorie: Mapped[str] = mapped_column(String(100), nullable=False)
    est_deductible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    date_operation: Mapped[date] = mapped_column(Date, nullable=False)
    notes: Mapped[str | None] = mapped_column(String(500), nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    utilisateur = relationship("User", back_populates="revenus_depenses")
