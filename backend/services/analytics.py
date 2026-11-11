from datetime import date, timedelta
from decimal import Decimal
from typing import List
from sqlalchemy.orm import Session
from sqlalchemy import func
from ..models import Transaction, Goal
from ..schemas import AnalyticsSummary, CategorySummary


def get_analytics_summary(db: Session, user_id: int, period: str = "month") -> AnalyticsSummary:
    """
    Расчёт аналитики за выбранный период:
    - 'week': последние 7 дней (или текущая календарная неделя)
    - 'month': последние 30 дней (или текущий календарный месяц)
    - 'all': за всё время
    """
    today = date.today()
    query = db.query(Transaction).filter(Transaction.user_id == user_id)

    if period == "week":
        start_date = today - timedelta(days=7)
        query = query.filter(Transaction.occurred_at >= start_date)
    elif period == "month":
        start_date = today - timedelta(days=30)
        query = query.filter(Transaction.occurred_at >= start_date)
    else:
        period = "all"

    transactions = query.all()

    total_income = Decimal("0.00")
    total_expense = Decimal("0.00")
    category_map = {}

    for tx in transactions:
        amt = Decimal(str(tx.amount))
        if tx.type == "income":
            total_income += amt
        elif tx.type == "expense":
            total_expense += amt
            cat = tx.category or "Прочее"
            category_map[cat] = category_map.get(cat, Decimal("0.00")) + amt

    net_savings = total_income - total_expense

    # Накоплено по активным целям
    goals = db.query(Goal).filter(Goal.user_id == user_id).all()
    total_saved_in_goals = sum((Decimal(str(g.saved_amount)) for g in goals), Decimal("0.00"))

    categories_list: List[CategorySummary] = []
    if total_expense > Decimal("0.00"):
        for cat, amt in sorted(category_map.items(), key=lambda x: x[1], reverse=True):
            pct = float((amt / total_expense) * Decimal("100.0"))
            categories_list.append(CategorySummary(
                category=cat,
                amount=amt,
                percentage=round(pct, 1)
            ))

    return AnalyticsSummary(
        total_income=total_income,
        total_expense=total_expense,
        net_savings=net_savings,
        total_saved_in_goals=total_saved_in_goals,
        period=period,
        categories=categories_list
    )

