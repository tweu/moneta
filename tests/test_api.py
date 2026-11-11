import pytest
from datetime import date, timedelta
from decimal import Decimal
from fastapi.testclient import TestClient
from backend.main import app
from backend.database import Base, engine, SessionLocal
from backend.models import User, ProductOffer

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    # Очистка для изоляции тестов
    Base.metadata.drop_all(bind=engine)


def test_health_check():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_product_catalog_seeded_and_search():
    # Запуск lifespan через клиент
    with TestClient(app) as test_client:
        res = test_client.get("/api/products/laptops")
        assert res.status_code == 200
        data = res.json()
        assert len(data) > 0

        # Поиск по запросу "Asus"
        res_asus = test_client.get("/api/products/laptops?q=Asus")
        assert res_asus.status_code == 200
        asus_laptops = res_asus.json()
        assert any("asus" in item["title"].lower() for item in asus_laptops)


def test_income_and_transactions_flow():
    with TestClient(app) as test_client:
        headers = {"X-Dev-Telegram-User-Id": "555123"}

        # 1. Добавляем источник дохода
        res = test_client.post(
            "/api/income-sources",
            headers=headers,
            json={
                "name": "Основная работа",
                "amount": 45000,
                "frequency": "monthly",
                "is_active": True,
                "is_guaranteed": True
            }
        )
        assert res.status_code == 201
        source_id = res.json()["id"]

        # 2. Добавляем фактический доход
        res_inc = test_client.post(
            "/api/transactions",
            headers=headers,
            json={
                "type": "income",
                "amount": 45000,
                "category": "Основная работа",
                "occurred_at": date.today().isoformat(),
                "note": "Зарплата"
            }
        )
        assert res_inc.status_code == 201

        # 3. Добавляем расход (продукты)
        res_exp = test_client.post(
            "/api/transactions",
            headers=headers,
            json={
                "type": "expense",
                "amount": 2500,
                "category": "Питание",
                "occurred_at": date.today().isoformat(),
                "note": "Супермаркет Народный"
            }
        )
        assert res_exp.status_code == 201

        # 4. Проверяем дашборд
        dash = test_client.get("/api/analytics/dashboard", headers=headers)
        assert dash.status_code == 200
        dash_data = dash.json()
        assert Decimal(str(dash_data["balance"])) == Decimal("42500.00")
        assert Decimal(str(dash_data["month_expense"])) == Decimal("2500.00")


def test_goal_creation_and_contribution():
    with TestClient(app) as test_client:
        headers = {"X-Dev-Telegram-User-Id": "777888"}

        target_date = (date.today() + timedelta(weeks=26)).isoformat()

        # Создаем цель
        res = test_client.post(
            "/api/goals",
            headers=headers,
            json={
                "title": "Ноутбук Lenovo IdeaPad",
                "target_amount": 35000,
                "saved_amount": 5000,
                "target_date": target_date,
                "priority": "medium"
            }
        )
        assert res.status_code == 201
        goal = res.json()
        assert Decimal(str(goal["remaining_amount"])) == Decimal("30000.00")
        assert len(goal["scenarios"]) == 3

        goal_id = goal["id"]

        # Вносим взнос
        res_contrib = test_client.post(
            f"/api/goals/{goal_id}/contribute",
            headers=headers,
            json={"amount": 3000, "note": "Первый взнос"}
        )
        assert res_contrib.status_code == 200
        updated_goal = res_contrib.json()
        assert Decimal(str(updated_goal["saved_amount"])) == Decimal("8000.00")
        assert Decimal(str(updated_goal["remaining_amount"])) == Decimal("27000.00")

