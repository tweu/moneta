from datetime import date, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..auth import get_current_user
from ..models import User, Transaction
from ..schemas import TransactionCreate, TransactionUpdate, TransactionRead

router = APIRouter(prefix="/api/transactions", tags=["Операции"])

STANDARD_EXPENSE_CATEGORIES = [
    "Питание",
    "Транспорт",
    "Жильё",
    "Связь",
    "Образование",
    "Здоровье",
    "Развлечения",
    "Покупки",
    "Прочее"
]

STANDARD_INCOME_CATEGORIES = [
    "Основная работа",
    "Подработка",
    "Стипендия",
    "Подарки",
    "Продажа вещей",
    "Прочее"
]


@router.get("/categories")
def get_categories():
    """Список стандартных категорий расходов и доходов."""
    return {
        "expense_categories": STANDARD_EXPENSE_CATEGORIES,
        "income_categories": STANDARD_INCOME_CATEGORIES
    }


@router.get("", response_model=List[TransactionRead])
def list_transactions(
    period: str = Query("month", pattern="^(week|month|all)$"),
    type: Optional[str] = Query(None, pattern="^(expense|income)$"),
    category: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Список фактических операций пользователя с фильтрацией."""
    q = db.query(Transaction).filter(Transaction.user_id == current_user.id)

    today = date.today()
    if period == "week":
        q = q.filter(Transaction.occurred_at >= today - timedelta(days=7))
    elif period == "month":
        q = q.filter(Transaction.occurred_at >= today - timedelta(days=30))

    if type:
        q = q.filter(Transaction.type == type)

    if category:
        q = q.filter(Transaction.category == category)

    return q.order_by(Transaction.occurred_at.desc(), Transaction.id.desc()).all()


@router.post("", response_model=TransactionRead, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Добавить новую операцию (доход или расход)."""
    tx = Transaction(
        user_id=current_user.id,
        type=payload.type,
        amount=payload.amount,
        category=payload.category,
        occurred_at=payload.occurred_at,
        note=payload.note,
        income_source_id=payload.income_source_id,
        goal_id=payload.goal_id
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


@router.put("/{tx_id}", response_model=TransactionRead)
def update_transaction(
    tx_id: int,
    payload: TransactionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Редактировать существующую операцию."""
    tx = db.query(Transaction).filter(
        Transaction.id == tx_id,
        Transaction.user_id == current_user.id
    ).first()

    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Операция не найдена.")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(tx, field, val)

    db.commit()
    db.refresh(tx)
    return tx


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    tx_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить операцию (требует подтверждения со стороны UI)."""
    tx = db.query(Transaction).filter(
        Transaction.id == tx_id,
        Transaction.user_id == current_user.id
    ).first()

    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Операция не найдена.")

    db.delete(tx)
    db.commit()
    return None

