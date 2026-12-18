from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import Actif, User
from app.schemas.finance import AssetCreate, AssetOut, AssetUpdate, compute_pure_metal_grams

router = APIRouter(prefix="/assets", tags=["assets"])


def _to_asset_out(row: Actif) -> AssetOut:
    pure = compute_pure_metal_grams(row.type_actif, row.quantite_ou_poids, row.precision_sous_type)
    return AssetOut(
        id=row.id,
        type_actif=row.type_actif,
        precision_sous_type=row.precision_sous_type,
        quantite_ou_poids=row.quantite_ou_poids,
        unite=row.unite,
        valeur_monetaire=row.valeur_monetaire,
        soumis_uruf=row.soumis_uruf,
        date_acquisition=row.date_acquisition,
        date_creation=row.date_creation,
        poids_pur_grammes=pure,
    )


async def _get_owned_asset(db: AsyncSession, asset_id: UUID, user_id: UUID) -> Actif:
    result = await db.execute(
        select(Actif).where(Actif.id == asset_id, Actif.utilisateur_id == user_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Actif introuvable.")
    return row


@router.get("", response_model=list[AssetOut])
async def list_assets(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[AssetOut]:
    result = await db.execute(
        select(Actif).where(Actif.utilisateur_id == user.id).order_by(Actif.date_creation.desc())
    )
    return [_to_asset_out(row) for row in result.scalars().all()]


@router.post("", response_model=AssetOut, status_code=status.HTTP_201_CREATED)
async def create_asset(
    payload: AssetCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AssetOut:
    row = Actif(
        utilisateur_id=user.id,
        type_actif=payload.type_actif,
        precision_sous_type=payload.precision_sous_type,
        quantite_ou_poids=payload.quantite_ou_poids,
        unite=payload.unite,
        valeur_monetaire=payload.valeur_monetaire,
        soumis_uruf=payload.soumis_uruf,
        date_acquisition=payload.date_acquisition,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return _to_asset_out(row)


@router.put("/{asset_id}", response_model=AssetOut)
async def update_asset(
    asset_id: UUID,
    payload: AssetUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AssetOut:
    row = await _get_owned_asset(db, asset_id, user.id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    return _to_asset_out(row)


@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = await _get_owned_asset(db, asset_id, user.id)
    await db.delete(row)
    await db.commit()
