from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.orm import Session
from ..models import Goal, IncomeSource, Budget
from ..schemas import GoalRead, GoalScenario
from .budgeting import (
    calculate_normalized_income,
    calculate_weeks_between,
    calculate_goal_scenarios,
    round_kgs
)


def enrich_goal(goal: Goal, db: Session, user_id: int) -> GoalRead:
    """Обогащает объект цели вычисляемыми полями и сценариями."""
    today = date.today()
    target_amt = Decimal(str(goal.target_amount))
    saved_amt = Decimal(str(goal.saved_amount))

    remaining = max(Decimal("0.00"), target_amt - saved_amt)
    progress_pct = 0.0
    if target_amt > 0:
        progress_pct = float(min(Decimal("100.0"), (saved_amt / target_amt) * Decimal("100.0")))

    weeks_left = calculate_weeks_between(today, goal.target_date)
    required_weekly = round_kgs(remaining / Decimal(str(weeks_left)))
    required_monthly = round_kgs(required_weekly * Decimal("52") / Decimal("12"))

    # Получаем доходы и бюджет пользователя для расчёта сценариев
    income_sources = db.query(IncomeSource).filter(
        IncomeSource.user_id == user_id,
        IncomeSource.is_active == True
    ).all()

    weekly_income, monthly_income = calculate_normalized_income(income_sources)

    budget = db.query(Budget).filter(Budget.user_id == user_id).first()

    # Считаем сценарии
    scenarios = calculate_goal_scenarios(goal, weekly_income, monthly_income, budget, today)

    # Проверка реализуемости сбалансированного сценария
    balanced_scenario = next((s for s in scenarios if s.scenario_type == "balanced"), None)
    is_feasible = balanced_scenario.is_feasible if balanced_scenario else True

    deficit = Decimal("0.00")
    if not is_feasible and balanced_scenario:
        # Разница между необходимым взносом и доступным недельным остатком
        if budget:
            mandatory_weekly = Decimal(str(budget.mandatory_expenses)) * Decimal("12") / Decimal("52")
            reserve_weekly = Decimal(str(budget.reserve_amount)) * Decimal("12") / Decimal("52")
        else:
            mandatory_weekly = Decimal("0.00")
            reserve_weekly = Decimal("0.00")
        avail_weekly = max(Decimal("0.00"), weekly_income - mandatory_weekly - reserve_weekly)
        deficit = max(Decimal("0.00"), required_weekly - avail_weekly)

    return GoalRead(
        id=goal.id,
        user_id=goal.user_id,
        title=goal.title,
        target_amount=target_amt,
        saved_amount=saved_amt,
        target_date=goal.target_date,
        priority=goal.priority,
        note=goal.note,
        product_offer_id=goal.product_offer_id,
        is_completed=goal.is_completed,
        created_at=goal.created_at,
        remaining_amount=remaining,
        progress_percentage=round(progress_pct, 1),
        weeks_left=weeks_left,
        required_weekly_contribution=required_weekly,
        required_monthly_contribution=required_monthly,
        is_feasible=is_feasible,
        deficit_amount=round_kgs(deficit),
        product_offer=goal.product_offer,
        scenarios=scenarios
    )

