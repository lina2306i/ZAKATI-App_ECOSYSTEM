import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnomalyAlert(Base):
    """ANOMALIE_ZAKAT — detected declaration inconsistency awaiting admin validation."""

    __tablename__ = "anomalies_zakat"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    utilisateur_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    categorie_anomalie: Mapped[str] = mapped_column(String(80), nullable=False)
    severite: Mapped[str] = mapped_column(String(20), default="warn", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    statut: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class InstitutionProfile(Base):
    """INSTITUTION — partner Zakat institution created by an admin."""

    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    nom_institution: Mapped[str] = mapped_column(String(160), nullable=False)
    pays_iso: Mapped[str] = mapped_column(String(2), default="TN", nullable=False)
    agrement_ref: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class InstitutionReceipt(Base):
    """INSTITUTION_RECEIPT — funds received and tracked per Asnaf by an institution."""

    __tablename__ = "institution_receipts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    asnaf_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("categories_asnaf.id", ondelete="RESTRICT"), nullable=False
    )
    montant: Mapped[Decimal] = mapped_column(Numeric(14, 3), nullable=False)
    devise: Mapped[str] = mapped_column(String(3), default="TND", nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
