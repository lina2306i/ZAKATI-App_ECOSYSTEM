import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, Enum, ForeignKey, Numeric, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import AssetType


class Actif(Base):
    """ACTIF — zakatable assets (cash, gold stored/worn, silver, investments…)."""

    __tablename__ = "actifs"
    __table_args__ = (
        CheckConstraint("quantite_ou_poids IS NULL OR quantite_ou_poids >= 0", name="ck_actifs_quantite"),
        CheckConstraint("valeur_monetaire IS NULL OR valeur_monetaire >= 0", name="ck_actifs_valeur"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    utilisateur_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type_actif: Mapped[AssetType] = mapped_column(
        Enum(AssetType, name="asset_type", values_callable=lambda obj: [e.value for e in obj]),
        nullable=False,
    )
    precision_sous_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    quantite_ou_poids: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)
    unite: Mapped[str | None] = mapped_column(String(20), nullable=True)  # g, TND, unit…
    valeur_monetaire: Mapped[Decimal | None] = mapped_column(Numeric(14, 3), nullable=True)
    soumis_uruf: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    date_acquisition: Mapped[date | None] = mapped_column(Date, nullable=True)
    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    utilisateur = relationship("User", back_populates="actifs")
