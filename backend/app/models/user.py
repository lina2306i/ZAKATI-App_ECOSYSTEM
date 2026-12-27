import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import UserRole


class User(Base):
    """UTILISATEUR — account + profile fields for MVP."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    nom: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role", values_callable=lambda obj: [e.value for e in obj]),
        default=UserRole.USER,
    )

    pays_residence: Mapped[str | None] = mapped_column(String(2), nullable=True)  # ISO country code
    region_etat: Mapped[str | None] = mapped_column(String(100), nullable=True)
    devise_preferee: Mapped[str | None] = mapped_column(String(3), nullable=True)
    ecole_autorite: Mapped[str | None] = mapped_column(String(120), nullable=True)

    consentement_rgpd: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    date_consentement: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mcp_preconsent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mcp_default_reminder_types: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    date_creation: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    date_mise_a_jour: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    revenus_depenses = relationship("RevenuDepense", back_populates="utilisateur", cascade="all, delete-orphan")
    actifs = relationship("Actif", back_populates="utilisateur", cascade="all, delete-orphan")
    calculs = relationship("CalculZakat", back_populates="utilisateur", cascade="all, delete-orphan")
    audit_logs = relationship("JournalAudit", back_populates="utilisateur", cascade="all, delete-orphan")
