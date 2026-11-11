from decimal import Decimal
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from ..database import get_db
from ..auth import get_current_user
from ..models import User, Goal, GoalContribution, ProductOffer
from ..schemas import GoalCreate, GoalUpdate, GoalRead, GoalContributionCreate
from ..services.goals import enrich_goal

router = APIRouter(prefix="/api/goals", tags=["Финансовые цели"])


@router.get("", response_model=List[GoalRead])
def list_goals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Список всех целей пользователя со сценариями и расчетами."""
    goals = db.query(Goal).filter(Goal.user_id == current_user.id).order_by(Goal.is_completed.asc(), Goal.id.desc()).all()
    return [enrich_goal(g, db, current_user.id) for g in goals]


@router.get("/{goal_id}", response_model=GoalRead)
def get_goal(
    goal_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить подробную информацию по одной цели."""
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == current_user.id
    ).first()

    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Цель не найдена.")

    return enrich_goal(goal, db, current_user.id)


@router.post("", response_model=GoalRead, status_code=status.HTTP_201_CREATED)
def create_goal(
    payload: GoalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Создать цель вручную или из выбранного предложения ноутбука (product_offer_id).
    """
    # Если привязан товар, проверяем его наличие
    if payload.product_offer_id:
        offer = db.query(ProductOffer).filter(ProductOffer.id == payload.product_offer_id).first()
        if not offer:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Выбранный товар не найден в каталоге.")

    goal = Goal(
        user_id=current_user.id,
        title=payload.title,
        target_amount=payload.target_amount,
        saved_amount=payload.saved_amount,
        target_date=payload.target_date,
        priority=payload.priority,
        note=payload.note,
        product_offer_id=payload.product_offer_id
    )
    if goal.saved_amount >= goal.target_amount:
        goal.is_completed = True

    db.add(goal)
    db.commit()
    db.refresh(goal)
    return enrich_goal(goal, db, current_user.id)


@router.put("/{goal_id}", response_model=GoalRead)
def update_goal(
    goal_id: int,
    payload: GoalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Обновить параметры цели."""
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == current_user.id
    ).first()

    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Цель не найдена.")

    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(goal, field, val)

    if goal.saved_amount >= goal.target_amount:
        goal.is_completed = True

    db.commit()
    db.refresh(goal)
    return enrich_goal(goal, db, current_user.id)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_goal(
    goal_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить цель."""
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == current_user.id
    ).first()

    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Цель не найдена.")

    db.delete(goal)
    db.commit()
    return None


@router.post("/{goal_id}/contribute", response_model=GoalRead)
def contribute_to_goal(
    goal_id: int,
    payload: GoalContributionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Внести взнос в накопление по цели.
    Увеличивает saved_amount и регистрирует вклад без двойного списания.
    """
    goal = db.query(Goal).filter(
        Goal.id == goal_id,
        Goal.user_id == current_user.id
    ).first()

    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Цель не найдена.")

    amt = Decimal(str(payload.amount))
    goal.saved_amount = Decimal(str(goal.saved_amount)) + amt

    if goal.saved_amount >= goal.target_amount:
        goal.is_completed = True

    contribution = GoalContribution(
        user_id=current_user.id,
        goal_id=goal.id,
        amount=amt,
        contributed_at=payload.contributed_at,
        note=payload.note
    )
    db.add(contribution)
    db.commit()
    db.refresh(goal)

    return enrich_goal(goal, db, current_user.id)

