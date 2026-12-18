from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import ALLOWED_COUNTRIES
from app.api.deps import client_meta, get_current_user, require_roles
from app.db.session import get_db
from app.models import User
from app.models.enums import AuditAction, UserRole
from app.schemas.user import CountryOption, MessageResponse, ProfileUpdateRequest, UserPublic
from app.services.audit import write_audit

router = APIRouter(tags=["profile"])

AVAILABLE_COUNTRIES = [
    CountryOption(
        code="TN",
        name_fr="Tunisie",
        name_en="Tunisia",
        currency="TND",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/tn.json",
    ),
    CountryOption(
        code="MY",
        name_fr="Malaisie",
        name_en="Malaysia",
        currency="MYR",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/my.json",
    ),
    CountryOption(
        code="MA",
        name_fr="Maroc",
        name_en="Morocco",
        currency="MAD",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/ma.json",
    ),
    CountryOption(
        code="DZ",
        name_fr="Algérie",
        name_en="Algeria",
        currency="DZD",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/dz.json",
    ),
    CountryOption(
        code="EG",
        name_fr="Égypte",
        name_en="Egypt",
        currency="EGP",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/eg.json",
    ),
    CountryOption(
        code="SA",
        name_fr="Arabie Saoudite",
        name_en="Saudi Arabia",
        currency="SAR",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/sa.json",
    ),
    CountryOption(
        code="AE",
        name_fr="Émirats Arabes Unis",
        name_en="United Arab Emirates",
        currency="AED",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/ae.json",
    ),
    CountryOption(
        code="ID",
        name_fr="Indonésie",
        name_en="Indonesia",
        currency="IDR",
        rules_available=True,
        source="https://lina2306i.github.io/zakati-api/data/1448/id.json",
    ),
]


@router.get("/countries", response_model=list[CountryOption])
async def list_countries() -> list[CountryOption]:
    """Countries with available rule profiles (Tunisia only for MVP)."""
    return AVAILABLE_COUNTRIES


@router.get("/me/profile", response_model=UserPublic)
async def get_profile(user: User = Depends(get_current_user)) -> User:
    return user


@router.put("/me/profile", response_model=UserPublic)
async def update_profile(
    payload: ProfileUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> User:
    data = payload.model_dump(exclude_unset=True)
    if "pays_residence" in data and data["pays_residence"] is not None:
        country = data["pays_residence"].upper()
        if country not in ALLOWED_COUNTRIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Pays non pris en charge par Zakati API.",
            )
        data["pays_residence"] = country

    for key, value in data.items():
        setattr(user, key, value)

    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.PROFILE_UPDATE,
        utilisateur_id=user.id,
        details={"fields": list(data.keys())},
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/me", response_model=MessageResponse)
async def delete_account(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MessageResponse:
    user_id = user.id
    ip, ua = client_meta(request)
    await write_audit(
        db,
        action=AuditAction.ACCOUNT_DELETE,
        utilisateur_id=user_id,
        details={"email": user.email},
        ip_address=ip,
        user_agent=ua,
    )
    await db.delete(user)
    await db.commit()
    return MessageResponse(detail="Compte et données associées supprimés.")


@router.get("/admin/ping", response_model=MessageResponse)
async def admin_ping(
    _admin: User = Depends(require_roles(UserRole.ADMIN, UserRole.EXPERT)),
) -> MessageResponse:
    """RBAC smoke endpoint — admin/expert only."""
    return MessageResponse(detail="Accès autorisé.")
