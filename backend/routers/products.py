from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from ..database import get_db
from ..models import ProductOffer
from ..schemas import ProductOfferRead
from ..services.products import search_laptop_offers

router = APIRouter(prefix="/api/products", tags=["Каталог товаров в Бишкеке"])


@router.get("/laptops", response_model=List[ProductOfferRead])
def get_laptops(
    q: Optional[str] = Query(None, description="Поиск по названию или характеристикам"),
    brand: Optional[str] = Query(None, description="Фильтр по бренду"),
    min_price: Optional[Decimal] = Query(None, ge=0),
    max_price: Optional[Decimal] = Query(None, ge=0),
    source_name: Optional[str] = Query(None, description="Магазин в Бишкеке"),
    db: Session = Depends(get_db)
):
    """Каталог и поиск товаров и техники по магазинам Бишкека."""
    return search_laptop_offers(
        db=db,
        query=q,
        brand=brand,
        min_price=min_price,
        max_price=max_price,
        source_name=source_name
    )


@router.get("/sources")
def get_available_sources():
    """Список поддерживаемых магазинов Бишкека."""
    return {
        "sources": [
            {"id": "DNS Shop KG", "name": "DNS Shop KG", "city": "Бишкек"},
            {"id": "Baasy.kg", "name": "Baasy.kg (Агрегатор цен)", "city": "Бишкек"},
            {"id": "Wizard Computers", "name": "Wizard Computers", "city": "Бишкек"},
            {"id": "NetCo.kg", "name": "NetCo.kg", "city": "Бишкек"},
            {"id": "Softech KG", "name": "Softech KG", "city": "Бишкек"}
        ]
    }


@router.get("/{product_id}", response_model=ProductOfferRead)
def get_laptop_detail(product_id: int, db: Session = Depends(get_db)):
    """Детальная карточка предложения ноутбука."""
    offer = db.query(ProductOffer).filter(ProductOffer.id == product_id).first()
    if not offer:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Товар не найден в каталоге.")
    return offer

