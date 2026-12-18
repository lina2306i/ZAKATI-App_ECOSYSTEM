from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models import RevenuDepense, User
from app.models.enums import FluxType
from app.schemas.finance import (
    DebtCreate,
    DebtUpdate,
    ExpenseCreate,
    ExpenseUpdate,
    FluxOut,
    IncomeCreate,
    IncomeUpdate,
)

router = APIRouter(tags=["finance"])


async def _get_owned_flux(
    db: AsyncSession,
    item_id: UUID,
    user_id: UUID,
    flux_type: FluxType,
) -> RevenuDepense:
    result = await db.execute(
        select(RevenuDepense).where(
            RevenuDepense.id == item_id,
            RevenuDepense.utilisateur_id == user_id,
            RevenuDepense.type_flux == flux_type,
        )
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Élément introuvable.")
    return row


async def _list_flux(
    db: AsyncSession,
    user_id: UUID,
    flux_type: FluxType,
    categorie: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[RevenuDepense]:
    stmt = (
        select(RevenuDepense)
        .where(RevenuDepense.utilisateur_id == user_id, RevenuDepense.type_flux == flux_type)
        .order_by(RevenuDepense.date_operation.desc())
    )
    if categorie:
        stmt = stmt.where(RevenuDepense.categorie == categorie)
    if date_from:
        stmt = stmt.where(RevenuDepense.date_operation >= date_from)
    if date_to:
        stmt = stmt.where(RevenuDepense.date_operation <= date_to)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def _create_flux(
    db: AsyncSession,
    user_id: UUID,
    flux_type: FluxType,
    *,
    categorie: str,
    montant,
    est_deductible: bool,
    date_operation: date,
    notes: str | None,
) -> RevenuDepense:
    row = RevenuDepense(
        utilisateur_id=user_id,
        type_flux=flux_type,
        categorie=categorie,
        montant=montant,
        est_deductible=est_deductible,
        date_operation=date_operation,
        notes=notes,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def _update_flux(
    db: AsyncSession,
    row: RevenuDepense,
    updates: dict,
) -> RevenuDepense:
    if "due_within_hawl" in updates:
        updates["est_deductible"] = updates.pop("due_within_hawl")
    for key, value in updates.items():
        setattr(row, key, value)
    await db.commit()
    await db.refresh(row)
    return row


async def _delete_flux(db: AsyncSession, row: RevenuDepense) -> None:
    await db.delete(row)
    await db.commit()


# --- Incomes (US-010) ---
@router.get("/incomes", response_model=list[FluxOut])
async def list_incomes(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RevenuDepense]:
    return await _list_flux(db, user.id, FluxType.REVENU)


@router.post("/incomes", response_model=FluxOut, status_code=status.HTTP_201_CREATED)
async def create_income(
    payload: IncomeCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    return await _create_flux(
        db,
        user.id,
        FluxType.REVENU,
        categorie=payload.categorie,
        montant=payload.montant,
        est_deductible=False,
        date_operation=payload.date_operation,
        notes=payload.notes,
    )


@router.put("/incomes/{income_id}", response_model=FluxOut)
async def update_income(
    income_id: UUID,
    payload: IncomeUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    row = await _get_owned_flux(db, income_id, user.id, FluxType.REVENU)
    return await _update_flux(db, row, payload.model_dump(exclude_unset=True))


@router.delete("/incomes/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_income(
    income_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = await _get_owned_flux(db, income_id, user.id, FluxType.REVENU)
    await _delete_flux(db, row)


# --- Expenses (US-011) ---
@router.get("/expenses", response_model=list[FluxOut])
async def list_expenses(
    categorie: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RevenuDepense]:
    return await _list_flux(
        db,
        user.id,
        FluxType.DEPENSE,
        categorie=categorie,
        date_from=date_from,
        date_to=date_to,
    )


@router.post("/expenses", response_model=FluxOut, status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ExpenseCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    return await _create_flux(
        db,
        user.id,
        FluxType.DEPENSE,
        categorie=payload.categorie,
        montant=payload.montant,
        est_deductible=payload.est_deductible,
        date_operation=payload.date_operation,
        notes=payload.notes,
    )


@router.put("/expenses/{expense_id}", response_model=FluxOut)
async def update_expense(
    expense_id: UUID,
    payload: ExpenseUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    row = await _get_owned_flux(db, expense_id, user.id, FluxType.DEPENSE)
    return await _update_flux(db, row, payload.model_dump(exclude_unset=True))


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = await _get_owned_flux(db, expense_id, user.id, FluxType.DEPENSE)
    await _delete_flux(db, row)


# --- Debts (US-012) ---
@router.get("/debts", response_model=list[FluxOut])
async def list_debts(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[RevenuDepense]:
    return await _list_flux(db, user.id, FluxType.DETTE)


@router.post("/debts", response_model=FluxOut, status_code=status.HTTP_201_CREATED)
async def create_debt(
    payload: DebtCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    return await _create_flux(
        db,
        user.id,
        FluxType.DETTE,
        categorie=payload.categorie,
        montant=payload.montant,
        est_deductible=payload.due_within_hawl,
        date_operation=payload.date_operation,
        notes=payload.notes,
    )


@router.put("/debts/{debt_id}", response_model=FluxOut)
async def update_debt(
    debt_id: UUID,
    payload: DebtUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> RevenuDepense:
    row = await _get_owned_flux(db, debt_id, user.id, FluxType.DETTE)
    return await _update_flux(db, row, payload.model_dump(exclude_unset=True))


@router.delete("/debts/{debt_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_debt(
    debt_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    row = await _get_owned_flux(db, debt_id, user.id, FluxType.DETTE)
    await _delete_flux(db, row)
