from decimal import Decimal
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from ..database import get_db
from ..auth import get_current_user
from ..models import User, Transaction, Goal, IncomeSource, Budget
from ..schemas import AnalyticsSummary
from ..services.analytics import get_analytics_summary
from ..services.goals import enrich_goal
from ..services.budgeting import calculate_normalized_income, round_kgs

router = APIRouter(prefix="/api/analytics", tags=["Аналитика"])


@router.get("/summary", response_model=AnalyticsSummary)
def get_summary(
    period: str = Query("month", pattern="^(week|month|all)$"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Сводка аналитики по доходам, расходам и категориям."""
    return get_analytics_summary(db=db, user_id=current_user.id, period=period)


@router.get("/dashboard")
def get_dashboard_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Единый эндпоинт для главного экрана Mini App:
    - Общий баланс
    - Доходы и расходы за текущий месяц
    - Доступный остаток бюджета
    - Топ активных финансовых целей
    - Последние 5 операций
    """
    # Все операции за всё время для общего баланса
    all_txs = db.query(Transaction).filter(Transaction.user_id == current_user.id).all()
    total_in = sum((Decimal(str(t.amount)) for t in all_txs if t.type == "income"), Decimal("0.00"))
    total_out = sum((Decimal(str(t.amount)) for t in all_txs if t.type == "expense"), Decimal("0.00"))
    balance = total_in - total_out

    # Аналитика за месяц
    month_summary = get_analytics_summary(db=db, user_id=current_user.id, period="month")

    # Бюджет
    budget = db.query(Budget).filter(Budget.user_id == current_user.id).first()
    limit = Decimal(str(budget.limit_amount)) if budget else Decimal("30000.00")
    mandatory = Decimal(str(budget.mandatory_expenses)) if budget else Decimal("10000.00")
    reserve = Decimal(str(budget.reserve_amount)) if budget else Decimal("5000.00")

    # Источники дохода
    sources = db.query(IncomeSource).filter(
        IncomeSource.user_id == current_user.id,
        IncomeSource.is_active == True
    ).all()
    weekly_income, monthly_income = calculate_normalized_income(sources)

    # Доступно на свободные траты
    discretionary_budget = max(Decimal("0.00"), monthly_income - mandatory - reserve - month_summary.total_expense)

    # Цели
    goals = db.query(Goal).filter(
        Goal.user_id == current_user.id,
        Goal.is_completed == False
    ).order_by(Goal.priority.asc(), Goal.id.desc()).limit(3).all()
    enriched_goals = [enrich_goal(g, db, current_user.id) for g in goals]

    # Последние операции
    recent_txs = db.query(Transaction).filter(
        Transaction.user_id == current_user.id
    ).order_by(Transaction.occurred_at.desc(), Transaction.id.desc()).limit(5).all()

    return {
        "user": {
            "first_name": current_user.first_name or "Пользователь",
            "currency": current_user.currency
        },
        "balance": round_kgs(balance),
        "month_income": round_kgs(month_summary.total_income),
        "month_expense": round_kgs(month_summary.total_expense),
        "available_budget": round_kgs(discretionary_budget),
        "monthly_limit": round_kgs(limit),
        "goals": enriched_goals,
        "recent_transactions": [
            {
                "id": t.id,
                "type": t.type,
                "amount": round_kgs(Decimal(str(t.amount))),
                "category": t.category,
                "occurred_at": t.occurred_at.isoformat(),
                "note": t.note
            }
            for t in recent_txs
        ]
    }

