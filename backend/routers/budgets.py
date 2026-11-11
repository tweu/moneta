from datetime import date, timedelta
from decimal import Decimal
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from ..database import get_db
from ..auth import get_current_user
from ..models import User, Budget, Transaction, IncomeSource
from ..schemas import BudgetCreate, BudgetRead, BudgetStatusRead
from ..services.budgeting import calculate_normalized_income, round_kgs

router = APIRouter(prefix="/api/budgets", tags=["Бюджет"])


@router.get("/current", response_model=BudgetStatusRead)
def get_current_budget_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Текущий статус бюджета, доступный остаток и предупреждения о лимитах."""
    budget = db.query(Budget).filter(Budget.user_id == current_user.id).first()
    today = date.today()

    if not budget:
        # Бюджет по умолчанию
        limit = Decimal("30000.00")
        mandatory = Decimal("10000.00")
        reserve = Decimal("5000.00")
        period_type = "monthly"
        start_date = today.replace(day=1)
    else:
        limit = Decimal(str(budget.limit_amount))
        mandatory = Decimal(str(budget.mandatory_expenses))
        reserve = Decimal(str(budget.reserve_amount))
        period_type = budget.period_type
        start_date = budget.start_date

    # Считаем фактические расходы за период
    if period_type == "weekly":
        period_start = today - timedelta(days=today.weekday())
    else:
        period_start = today.replace(day=1)

    expenses = db.query(Transaction).filter(
        Transaction.user_id == current_user.id,
        Transaction.type == "expense",
        Transaction.occurred_at >= period_start
    ).all()

    spent = sum((Decimal(str(e.amount)) for e in expenses), Decimal("0.00"))
    remaining = max(Decimal("0.00"), limit - spent)

    spent_pct = 0.0
    if limit > 0:
        spent_pct = float(min(Decimal("999.0"), (spent / limit) * Decimal("100.0")))

    is_warning = spent_pct >= 80.0
    is_exceeded = spent > limit

    # Расчёт доходов для определения доступного остатка на необязательные траты
    sources = db.query(IncomeSource).filter(
        IncomeSource.user_id == current_user.id,
        IncomeSource.is_active == True
    ).all()
    weekly_income, monthly_income = calculate_normalized_income(sources)
    expected_income = weekly_income if period_type == "weekly" else monthly_income

    available_for_discretionary = max(
        Decimal("0.00"),
        expected_income - mandatory - reserve - spent
    )

    return BudgetStatusRead(
        period_type=period_type,
        limit_amount=round_kgs(limit),
        spent_amount=round_kgs(spent),
        remaining_budget=round_kgs(remaining),
        spent_percentage=round(spent_pct, 1),
        mandatory_expenses=round_kgs(mandatory),
        reserve_amount=round_kgs(reserve),
        is_warning=is_warning,
        is_exceeded=is_exceeded,
        available_for_discretionary=round_kgs(available_for_discretionary)
    )


@router.post("", response_model=BudgetRead)
def set_or_update_budget(
    payload: BudgetCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Установить или обновить параметры бюджета (лимит, обязательные расходы, резерв)."""
    budget = db.query(Budget).filter(Budget.user_id == current_user.id).first()

    if not budget:
        budget = Budget(
            user_id=current_user.id,
            period_type=payload.period_type,
            limit_amount=payload.limit_amount,
            mandatory_expenses=payload.mandatory_expenses,
            reserve_amount=payload.reserve_amount,
            start_date=payload.start_date
        )
        db.add(budget)
    else:
        budget.period_type = payload.period_type
        budget.limit_amount = payload.limit_amount
        budget.mandatory_expenses = payload.mandatory_expenses
        budget.reserve_amount = payload.reserve_amount
        budget.start_date = payload.start_date

    db.commit()
    db.refresh(budget)
    return budget

