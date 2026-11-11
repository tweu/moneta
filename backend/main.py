import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from .database import engine, Base, SessionLocal
from . import models  # Регистрирует все модели SQLAlchemy в Base.metadata
from .services.products import seed_product_offers
from .routers import transactions, income_sources, budgets, goals, products, analytics


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Инициализация таблиц БД
    Base.metadata.create_all(bind=engine)
    # Наполнение каталога ноутбуков проверенными предложениями Бишкека
    db = SessionLocal()
    try:
        seed_product_offers(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Moneta API",
    description="Персональный финансовый планировщик на базе Telegram Mini App (Бишкек, Кыргызстан)",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware для интеграции с Telegram WebApp
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Подключение роутеров
app.include_router(transactions.router)
app.include_router(income_sources.router)
app.include_router(budgets.router)
app.include_router(goals.router)
app.include_router(products.router)
app.include_router(analytics.router)


@app.get("/health")
def health_check():
    return {"status": "ok", "app": "Moneta", "version": "1.0.0"}


# Подключение раздачи frontend статики
frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

