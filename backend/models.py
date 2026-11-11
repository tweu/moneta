from datetime import datetime, date, timezone
from decimal import Decimal
from sqlalchemy import (
    Column, Integer, BigInteger, String, Numeric, Boolean, Date, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import relationship
from .database import Base


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    telegram_user_id = Column(BigInteger, unique=True, index=True, nullable=False)
    username = Column(String(100), nullable=True)
    first_name = Column(String(100), nullable=True)
    currency = Column(String(10), default="KGS", nullable=False)
    locale = Column(String(10), default="ru", nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    income_sources = relationship("IncomeSource", back_populates="user", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="user", cascade="all, delete-orphan")
    budgets = relationship("Budget", back_populates="user", cascade="all, delete-orphan")
    goals = relationship("Goal", back_populates="user", cascade="all, delete-orphan")
    goal_contributions = relationship("GoalContribution", back_populates="user", cascade="all, delete-orphan")


class IncomeSource(Base):
    __tablename__ = "income_sources"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)  # Сумма в сомах
    frequency = Column(String(30), nullable=False)    # daily, weekly, monthly, yearly, one_time
    start_date = Column(Date, default=date.today, nullable=False)
    next_date = Column(Date, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_guaranteed = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="income_sources")
    transactions = relationship("Transaction", back_populates="income_source")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(20), nullable=False)  # 'expense' или 'income'
    amount = Column(Numeric(12, 2), nullable=False)
    category = Column(String(100), nullable=False)
    occurred_at = Column(Date, default=date.today, nullable=False, index=True)
    note = Column(String(255), nullable=True)
    income_source_id = Column(Integer, ForeignKey("income_sources.id"), nullable=True)
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="transactions")
    income_source = relationship("IncomeSource", back_populates="transactions")
    goal = relationship("Goal", back_populates="transactions")


class Budget(Base):
    __tablename__ = "budgets"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    period_type = Column(String(20), default="monthly", nullable=False)  # weekly, monthly
    limit_amount = Column(Numeric(12, 2), nullable=False)               # Лимит расходов
    mandatory_expenses = Column(Numeric(12, 2), default=0, nullable=False) # Обязательные расходы (аренда, комм. и т.д.)
    reserve_amount = Column(Numeric(12, 2), default=0, nullable=False)     # Подушка / резерв
    start_date = Column(Date, default=date.today, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="budgets")


class ProductOffer(Base):
    __tablename__ = "product_offers"

    id = Column(Integer, primary_key=True, index=True)
    source_name = Column(String(100), nullable=False)  # DNS Shop KG, Baasy.kg, Wizard, NetCo, Softech
    title = Column(String(255), nullable=False)
    brand = Column(String(50), nullable=True)
    specs = Column(String(255), nullable=True)
    price = Column(Numeric(12, 2), nullable=False)      # Цена в сомах (KGS)
    currency = Column(String(10), default="KGS", nullable=False)
    product_url = Column(String(500), nullable=False)
    image_url = Column(String(500), nullable=True)
    checked_at = Column(DateTime, default=utc_now, nullable=False)
    availability_status = Column(String(50), default="in_stock", nullable=False)  # in_stock, out_of_stock, price_updated

    goals = relationship("Goal", back_populates="product_offer")


class Goal(Base):
    __tablename__ = "goals"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(200), nullable=False)
    target_amount = Column(Numeric(12, 2), nullable=False)
    saved_amount = Column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    target_date = Column(Date, nullable=False)
    priority = Column(String(20), default="medium", nullable=False)  # high, medium, low
    note = Column(Text, nullable=True)
    product_offer_id = Column(Integer, ForeignKey("product_offers.id"), nullable=True)
    is_completed = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="goals")
    product_offer = relationship("ProductOffer", back_populates="goals")
    transactions = relationship("Transaction", back_populates="goal")
    contributions = relationship("GoalContribution", back_populates="goal", cascade="all, delete-orphan")


class GoalContribution(Base):
    __tablename__ = "goal_contributions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    goal_id = Column(Integer, ForeignKey("goals.id"), nullable=False, index=True)
    amount = Column(Numeric(12, 2), nullable=False)
    contributed_at = Column(Date, default=date.today, nullable=False)
    note = Column(String(255), nullable=True)

    user = relationship("User", back_populates="goal_contributions")
    goal = relationship("Goal", back_populates="contributions")

