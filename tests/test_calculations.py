import unittest
from datetime import date, timedelta
from decimal import Decimal
from backend.services.budgeting import (
    calculate_normalized_income,
    calculate_weeks_between,
    calculate_goal_scenarios,
    round_kgs
)
from backend.models import IncomeSource, Goal, Budget


class MockIncomeSource:
    def __init__(self, amount, frequency, is_active=True, is_guaranteed=True):
        self.amount = Decimal(str(amount))
        self.frequency = frequency
        self.is_active = is_active
        self.is_guaranteed = is_guaranteed


class MockGoal:
    def __init__(self, target_amount, saved_amount, target_date):
        self.target_amount = Decimal(str(target_amount))
        self.saved_amount = Decimal(str(saved_amount))
        self.target_date = target_date


class MockBudget:
    def __init__(self, limit_amount, mandatory_expenses, reserve_amount):
        self.limit_amount = Decimal(str(limit_amount))
        self.mandatory_expenses = Decimal(str(mandatory_expenses))
        self.reserve_amount = Decimal(str(reserve_amount))
        self.period_type = "monthly"


class TestMonetaCalculations(unittest.TestCase):

    def test_appendix_a_calculation(self):
        """
        Проверка примера расчёта из Приложения А ТЗ:
        Цена ноутбука: 40 000 сом.
        Уже накоплено: 5 000 сом.
        Срок до покупки: 52 недели.
        Остаток до цели: 35 000 сом.
        Необходимый средний взнос: около 673 сом в неделю (35 000 / 52 ≈ 673.08 сом).
        """
        today = date(2026, 1, 1)
        target_date = today + timedelta(weeks=52)

        weeks = calculate_weeks_between(today, target_date)
        self.assertEqual(weeks, 52)

        target_amount = Decimal("40000.00")
        saved_amount = Decimal("5000.00")
        remaining = target_amount - saved_amount
        self.assertEqual(remaining, Decimal("35000.00"))

        required_weekly = round_kgs(remaining / Decimal(str(weeks)))
        self.assertEqual(required_weekly, Decimal("673.08"))

    def test_income_normalization(self):
        """
        Проверка приведения периодичности доходов (Раздел 5.2):
        - Ежемесячно 30 000 сом -> месяц: 30 000, неделя: 30000*12/52 ≈ 6923.08
        - Еженедельно 2 000 сом -> месяц: 2000*52/12 ≈ 8666.67, неделя: 2 000
        - Разовые не включаются в гарантированный прогноз.
        """
        sources = [
            MockIncomeSource(amount="30000.00", frequency="monthly"),
            MockIncomeSource(amount="2000.00", frequency="weekly"),
            MockIncomeSource(amount="15000.00", frequency="one_time"),  # разовый доход
            MockIncomeSource(amount="5000.00", frequency="monthly", is_active=False)  # неактивный
        ]

        weekly, monthly = calculate_normalized_income(sources)

        # 30000 + 8666.67 = 38666.67
        self.assertEqual(monthly, Decimal("38666.67"))
        # 6923.08 + 2000 = 8923.08
        self.assertEqual(weekly, Decimal("8923.08"))

    def test_goal_scenarios_and_budget_safety(self):
        """
        Проверка правила безопасности бюджета (Раздел 5.3):
        Если необходимый взнос превышает доступную сумму, Moneta сообщает о дефиците.
        """
        today = date(2026, 1, 1)
        target_date = today + timedelta(weeks=10)

        # Цель: ноутбук за 50 000 сом на 10 недель -> нужно 5 000 сом/нед
        goal = MockGoal(target_amount="50000.00", saved_amount="0.00", target_date=target_date)

        # Доход пользователя: 8 000 сом в неделю
        # Обязательные расходы: 6 000 сом / нед (26 000 в месяц)
        # Резерв: 1 000 сом / нед
        # Доступно на накопления: 8 000 - 6 000 - 1 000 = 1 000 сом в неделю.
        budget = MockBudget(
            limit_amount="25000.00",
            mandatory_expenses="26000.00",
            reserve_amount="4333.33"
        )
        weekly_income = Decimal("8000.00")
        monthly_income = Decimal("34666.67")

        scenarios = calculate_goal_scenarios(goal, weekly_income, monthly_income, budget, current_date=today)
        self.assertEqual(len(scenarios), 3)

        # Сбалансированный сценарий должен зафиксировать дефицит бюджета!
        balanced = next(s for s in scenarios if s.scenario_type == "balanced")
        self.assertFalse(balanced.is_feasible)
        self.assertIsNotNone(balanced.warning_message)
        self.assertIn("Дефицит", balanced.warning_message)


if __name__ == "__main__":
    unittest.main()

