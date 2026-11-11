from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Tuple, Optional
from ..models import IncomeSource, Budget, Goal
from ..schemas import GoalScenario


def round_kgs(val: Decimal) -> Decimal:
    """Округление до целых сомов (или 2 знаков тыйынов) согласно ТЗ."""
    return val.quantize(Decimal("1.00"), rounding=ROUND_HALF_UP)


def calculate_normalized_income(income_sources: List[IncomeSource], only_guaranteed: bool = False) -> Tuple[Decimal, Decimal]:
    """
    Приведение активных источников дохода к недельному и месячному эквиваленту.
    Раздел 5.2 ТЗ:
    - Ежедневно: сумма * 365 / 12 (месяц), сумма * 7 (неделя)
    - Еженедельно: сумма * 52 / 12 (месяц), сумма (неделя)
    - Ежемесячно: сумма (месяц), сумма * 12 / 52 (неделя)
    - Ежегодно: сумма / 12 (месяц), сумма / 52 (неделя)
    - Разовые: не включаются в регулярный прогноз без подтверждения.
    """
    total_monthly = Decimal("0.00")
    total_weekly = Decimal("0.00")

    for src in income_sources:
        if not src.is_active:
            continue
        if only_guaranteed and not src.is_guaranteed:
            continue

        amt = Decimal(str(src.amount))
        freq = src.frequency.lower()

        if freq == "daily":
            # 365 / 12 месяцев
            m = amt * Decimal("365") / Decimal("12")
            w = amt * Decimal("7")
        elif freq == "weekly":
            m = amt * Decimal("52") / Decimal("12")
            w = amt
        elif freq == "monthly":
            m = amt
            w = amt * Decimal("12") / Decimal("52")
        elif freq == "yearly":
            m = amt / Decimal("12")
            w = amt / Decimal("52")
        else:
            # one_time: пропускаем при расчете регулярного гарантированного потока
            continue

        total_monthly += m
        total_weekly += w

    return round_kgs(total_weekly), round_kgs(total_monthly)


def calculate_weeks_between(start_dt: date, target_dt: date) -> int:
    """Вычисляет количество недель между датами."""
    delta_days = (target_dt - start_dt).days
    if delta_days <= 0:
        return 1
    weeks = delta_days / 7.0
    # Округляем в большую сторону или минимум 1 неделя
    return max(1, int(round(weeks)))


def calculate_goal_scenarios(
    goal: Goal,
    weekly_income: Decimal,
    monthly_income: Decimal,
    budget: Optional[Budget] = None,
    current_date: Optional[date] = None
) -> List[GoalScenario]:
    """
    Расчёт сценариев накопления (Раздел 5.3 ТЗ):
    1. Комфортный: более низкий взнос, больше свободных средств, более длительный срок.
    2. Сбалансированный: компромисс между сроком, обязательными расходами и свободными деньгами.
    3. Ускоренный: более высокий взнос, если укладывается в безопасный бюджет.
    Правило безопасности: если взнос превышает доступный остаток, явно указать дефицит.
    """
    today = current_date or date.today()
    remaining = max(Decimal("0.00"), Decimal(str(goal.target_amount)) - Decimal(str(goal.saved_amount)))

    weeks_left = calculate_weeks_between(today, goal.target_date)

    # Обязательные расходы и резерв из бюджета
    if budget:
        mandatory_monthly = Decimal(str(budget.mandatory_expenses))
        reserve_monthly = Decimal(str(budget.reserve_amount))
        mandatory_weekly = mandatory_monthly * Decimal("12") / Decimal("52")
        reserve_weekly = reserve_monthly * Decimal("12") / Decimal("52")
    else:
        mandatory_weekly = Decimal("0.00")
        reserve_weekly = Decimal("0.00")

    # Безопасный доступный бюджет в неделю на накопления и дискреционные расходы
    available_discretionary_weekly = max(
        Decimal("0.00"),
        weekly_income - mandatory_weekly - reserve_weekly
    )

    if remaining <= 0:
        # Цель уже достигнута
        return [
            GoalScenario(
                scenario_type="balanced",
                name="Цель достигнута",
                description="Сумма уже полностью накоплена!",
                weekly_contribution=Decimal("0.00"),
                monthly_contribution=Decimal("0.00"),
                projected_weeks=0,
                estimated_completion_date=today,
                discretionary_left_per_week=available_discretionary_weekly,
                is_feasible=True,
                warning_message=None
            )
        ]

    # Сбалансированный (к целевой дате)
    balanced_weekly = round_kgs(remaining / Decimal(str(weeks_left)))
    balanced_monthly = round_kgs(balanced_weekly * Decimal("52") / Decimal("12"))
    balanced_feasible = (available_discretionary_weekly >= balanced_weekly)
    balanced_left = max(Decimal("0.00"), available_discretionary_weekly - balanced_weekly)
    balanced_warning = None
    if not balanced_feasible:
        deficit = balanced_weekly - available_discretionary_weekly
        balanced_warning = f"Дефицит: {deficit:.2f} сом/нед. Необходимый взнос превышает свободный бюджет ({available_discretionary_weekly:.2f} сом)."

    # Комфортный (взнос меньше: например, 50% от доступного или 65% от сбалансированного, но не более доступного)
    if available_discretionary_weekly > Decimal("0.00"):
        comfortable_weekly = round_kgs(min(balanced_weekly * Decimal("0.65"), available_discretionary_weekly * Decimal("0.50")))
        if comfortable_weekly < Decimal("100.00"):
            comfortable_weekly = min(Decimal("100.00"), available_discretionary_weekly)
    else:
        comfortable_weekly = Decimal("0.00")

    if comfortable_weekly > Decimal("0.00"):
        comf_weeks = max(1, int(round((remaining / comfortable_weekly))))
        comf_date = today + timedelta(weeks=comf_weeks)
        comf_monthly = round_kgs(comfortable_weekly * Decimal("52") / Decimal("12"))
        comf_left = available_discretionary_weekly - comfortable_weekly
        comf_feasible = True
        comf_warning = None
    else:
        comf_weeks = weeks_left * 2
        comf_date = today + timedelta(weeks=comf_weeks)
        comf_monthly = Decimal("0.00")
        comf_left = Decimal("0.00")
        comf_feasible = False
        comf_warning = "Недостаточно доходов для формирования комфортного плана."

    # Ускоренный (берет до 80-85% доступного свободного бюджета, позволяя закрыть цель быстрее)
    accelerated_weekly = round_kgs(available_discretionary_weekly * Decimal("0.85"))
    if accelerated_weekly <= balanced_weekly and available_discretionary_weekly > balanced_weekly:
        accelerated_weekly = round_kgs(min(available_discretionary_weekly, balanced_weekly * Decimal("1.30")))

    if accelerated_weekly > Decimal("0.00"):
        acc_weeks = max(1, int(round((remaining / accelerated_weekly))))
        acc_date = today + timedelta(weeks=acc_weeks)
        acc_monthly = round_kgs(accelerated_weekly * Decimal("52") / Decimal("12"))
        acc_left = available_discretionary_weekly - accelerated_weekly
        acc_feasible = (accelerated_weekly <= available_discretionary_weekly)
        acc_warning = None if acc_feasible else "Превышает безопасный бюджет."
    else:
        acc_weeks = weeks_left
        acc_date = goal.target_date
        acc_monthly = Decimal("0.00")
        acc_left = Decimal("0.00")
        acc_feasible = False
        acc_warning = "Недостаточно свободного бюджета для ускоренного сценария."

    return [
        GoalScenario(
            scenario_type="comfortable",
            name="Комфортный",
            description="Ниже взнос, больше денег на повседневные расходы, срок больше.",
            weekly_contribution=comfortable_weekly,
            monthly_contribution=comf_monthly,
            projected_weeks=comf_weeks,
            estimated_completion_date=comf_date,
            discretionary_left_per_week=round_kgs(comf_left),
            is_feasible=comf_feasible,
            warning_message=comf_warning
        ),
        GoalScenario(
            scenario_type="balanced",
            name="Сбалансированный",
            description="Покупка к желаемой дате с балансом трат и взноса.",
            weekly_contribution=balanced_weekly,
            monthly_contribution=balanced_monthly,
            projected_weeks=weeks_left,
            estimated_completion_date=goal.target_date,
            discretionary_left_per_week=round_kgs(balanced_left),
            is_feasible=balanced_feasible,
            warning_message=balanced_warning
        ),
        GoalScenario(
            scenario_type="accelerated",
            name="Ускоренный",
            description="Повышенный взнос в рамках безопасного бюджета для быстрой покупки.",
            weekly_contribution=accelerated_weekly,
            monthly_contribution=acc_monthly,
            projected_weeks=acc_weeks,
            estimated_completion_date=acc_date,
            discretionary_left_per_week=round_kgs(acc_left),
            is_feasible=acc_feasible,
            warning_message=acc_warning
        ),
    ]

