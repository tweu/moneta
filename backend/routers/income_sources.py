from decimal import Decimal
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..database import get_db
from ..auth import get_current_user
from ..models import User, IncomeSource
from ..schemas import IncomeSourceCreate, IncomeSourceUpdate, IncomeSourceRead
from ..services.budgeting import calculate_normalized_income

router = APIRouter(prefix="/api/income-sources", tags=["Источники дохода"])


@router.get("", response_model=List[IncomeSourceRead])
def list_income_sources(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Список всех источников дохода пользователя."""
    return db.query(IncomeSource).filter(IncomeSource.user_id == current_user.id).order_by(IncomeSource.id.desc()).all()


@router.post("", response_model=IncomeSourceRead, status_code=status.HTTP_201_CREATED)
def create_income_source(
    payload: IncomeSourceCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Создать новый источник дохода."""
    source = IncomeSource(
        user_id=current_user.id,
        name=payload.name,
        amount=payload.amount,
        frequency=payload.frequency,
        start_date=payload.start_date,
        next_date=payload.next_date,
        is_active=payload.is_active,
        is_guaranteed=payload.is_guaranteed
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


@router.put("/{source_id}", response_model=IncomeSourceRead)
def update_income_source(
    source_id: int,
    payload: IncomeSourceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Обновить существующий источник дохода."""
    source = db.query(IncomeSource).filter(
        IncomeSource.id == source_id,
        IncomeSource.user_id == current_user.id
    ).first()

    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Источник дохода не найден.")

    update_data = payload.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(source, field, val)

    db.commit()
    db.refresh(source)
    return source


@router.delete("/{source_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income_source(
    source_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить источник дохода."""
    source = db.query(IncomeSource).filter(
        IncomeSource.id == source_id,
        IncomeSource.user_id == current_user.id
    ).first()

    if not source:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Источник дохода не найден.")

    db.delete(source)
    db.commit()
    return None


@router.get("/summary/projected")
def get_projected_income_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Расчет суммарного ожидаемого дохода (в неделю и в месяц)."""
    sources = db.query(IncomeSource).filter(
        IncomeSource.user_id == current_user.id,
        IncomeSource.is_active == True
    ).all()

    weekly, monthly = calculate_normalized_income(sources)
    return {
        "weekly_projected_income": weekly,
        "monthly_projected_income": monthly,
        "currency": "KGS"
    }

