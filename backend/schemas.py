from datetime import date, datetime
from decimal import Decimal
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


# --- USER ---
class UserBase(BaseModel):
    currency: str = "KGS"
    locale: str = "ru"


class UserRead(UserBase):
    id: int
    telegram_user_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- INCOME SOURCES ---
class IncomeSourceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    amount: Decimal = Field(..., gt=0)
    frequency: str = Field(..., pattern="^(daily|weekly|monthly|yearly|one_time)$")
    start_date: date = Field(default_factory=date.today)
    next_date: Optional[date] = None
    is_active: bool = True
    is_guaranteed: bool = True


class IncomeSourceCreate(IncomeSourceBase):
    pass


class IncomeSourceUpdate(BaseModel):
    name: Optional[str] = None
    amount: Optional[Decimal] = Field(None, gt=0)
    frequency: Optional[str] = Field(None, pattern="^(daily|weekly|monthly|yearly|one_time)$")
    start_date: Optional[date] = None
    next_date: Optional[date] = None
    is_active: Optional[bool] = None
    is_guaranteed: Optional[bool] = None


class IncomeSourceRead(IncomeSourceBase):
    id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- TRANSACTIONS ---
class TransactionBase(BaseModel):
    type: str = Field(..., pattern="^(expense|income)$")
    amount: Decimal = Field(..., gt=0)
    category: str = Field(..., min_length=1, max_length=100)
    occurred_at: date = Field(default_factory=date.today)
    note: Optional[str] = Field(None, max_length=255)
    income_source_id: Optional[int] = None
    goal_id: Optional[int] = None


class TransactionCreate(TransactionBase):
    pass


class TransactionUpdate(BaseModel):
    type: Optional[str] = Field(None, pattern="^(expense|income)$")
    amount: Optional[Decimal] = Field(None, gt=0)
    category: Optional[str] = None
    occurred_at: Optional[date] = None
    note: Optional[str] = None
    income_source_id: Optional[int] = None
    goal_id: Optional[int] = None


class TransactionRead(TransactionBase):
    id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# --- BUDGET ---
class BudgetBase(BaseModel):
    period_type: str = Field("monthly", pattern="^(weekly|monthly)$")
    limit_amount: Decimal = Field(..., ge=0)
    mandatory_expenses: Decimal = Field(default=Decimal("0.00"), ge=0)
    reserve_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    start_date: date = Field(default_factory=date.today)


class BudgetCreate(BudgetBase):
    pass


class BudgetUpdate(BaseModel):
    period_type: Optional[str] = Field(None, pattern="^(weekly|monthly)$")
    limit_amount: Optional[Decimal] = Field(None, ge=0)
    mandatory_expenses: Optional[Decimal] = Field(None, ge=0)
    reserve_amount: Optional[Decimal] = Field(None, ge=0)
    start_date: Optional[date] = None


class BudgetRead(BudgetBase):
    id: int
    user_id: int
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BudgetStatusRead(BaseModel):
    period_type: str
    limit_amount: Decimal
    spent_amount: Decimal
    remaining_budget: Decimal
    spent_percentage: float
    mandatory_expenses: Decimal
    reserve_amount: Decimal
    is_warning: bool  # >= 80%
    is_exceeded: bool # > 100%
    available_for_discretionary: Decimal  # Доступно на необязательные траты


# --- PRODUCT OFFERS (LAPTOPS BISHKEK) ---
class ProductOfferRead(BaseModel):
    id: int
    source_name: str
    title: str
    brand: Optional[str] = None
    specs: Optional[str] = None
    price: Decimal
    currency: str
    product_url: str
    image_url: Optional[str] = None
    checked_at: datetime
    availability_status: str

    model_config = ConfigDict(from_attributes=True)


# --- GOALS ---
class GoalBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    target_amount: Decimal = Field(..., gt=0)
    saved_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    target_date: date
    priority: str = Field("medium", pattern="^(high|medium|low)$")
    note: Optional[str] = None
    product_offer_id: Optional[int] = None


class GoalCreate(GoalBase):
    pass


class GoalUpdate(BaseModel):
    title: Optional[str] = None
    target_amount: Optional[Decimal] = Field(None, gt=0)
    saved_amount: Optional[Decimal] = Field(None, ge=0)
    target_date: Optional[date] = None
    priority: Optional[str] = Field(None, pattern="^(high|medium|low)$")
    note: Optional[str] = None
    product_offer_id: Optional[int] = None
    is_completed: Optional[bool] = None


class GoalScenario(BaseModel):
    scenario_type: str  # comfortable, balanced, accelerated
    name: str           # "Комфортный", "Сбалансированный", "Ускоренный"
    description: str
    weekly_contribution: Decimal
    monthly_contribution: Decimal
    projected_weeks: int
    estimated_completion_date: date
    discretionary_left_per_week: Decimal
    is_feasible: bool
    warning_message: Optional[str] = None


class GoalRead(GoalBase):
    id: int
    user_id: int
    is_completed: bool
    created_at: datetime
    remaining_amount: Decimal
    progress_percentage: float
    weeks_left: int
    required_weekly_contribution: Decimal
    required_monthly_contribution: Decimal
    is_feasible: bool
    deficit_amount: Decimal
    product_offer: Optional[ProductOfferRead] = None
    scenarios: List[GoalScenario] = []

    model_config = ConfigDict(from_attributes=True)


class GoalContributionCreate(BaseModel):
    amount: Decimal = Field(..., gt=0)
    contributed_at: date = Field(default_factory=date.today)
    note: Optional[str] = None


# --- ANALYTICS ---
class CategorySummary(BaseModel):
    category: str
    amount: Decimal
    percentage: float


class AnalyticsSummary(BaseModel):
    total_income: Decimal
    total_expense: Decimal
    net_savings: Decimal
    total_saved_in_goals: Decimal
    period: str
    categories: List[CategorySummary]

