from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from ..models import ProductOffer, utc_now


# Первичные реальные данные по магазинам Бишкека (ноутбуки)
INITIAL_OFFERS = [
    {
        "source_name": "DNS Shop KG",
        "title": "Lenovo IdeaPad 3 15IAU7 (Core i3-1215U / 8GB / 256GB SSD)",
        "brand": "Lenovo",
        "specs": "15.6' FHD IPS, Intel Core i3 12th Gen, 8GB DDR4, 256GB SSD, Intel UHD",
        "price": Decimal("31500.00"),
        "currency": "KGS",
        "product_url": "https://dns-shop.kg/product/ideapad-3-15iau7/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "Baasy.kg",
        "title": "ASUS VivoBook 15 X1504ZA (Core i5-1235U / 16GB / 512GB SSD)",
        "brand": "ASUS",
        "specs": "15.6' FHD, Intel Core i5 12th Gen, 16GB RAM, 512GB NVMe SSD",
        "price": Decimal("42000.00"),
        "currency": "KGS",
        "product_url": "https://baasy.kg/product/asus-vivobook-15-x1504za/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "Wizard Computers",
        "title": "HP Pavilion 15-eh (Ryzen 5 7530U / 16GB / 512GB SSD)",
        "brand": "HP",
        "specs": "15.6' IPS FHD, AMD Ryzen 5, 16GB DDR4, 512GB SSD, подсветка клавиш",
        "price": Decimal("44900.00"),
        "currency": "KGS",
        "product_url": "https://wizard.kg/laptops/hp-pavilion-15/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "NetCo.kg",
        "title": "Acer Aspire 5 A515-57G (Core i5-12450H / 16GB / 512GB / RTX 2050)",
        "brand": "Acer",
        "specs": "15.6' FHD, Core i5, 16GB RAM, 512GB SSD, GeForce RTX 2050 4GB",
        "price": Decimal("54500.00"),
        "currency": "KGS",
        "product_url": "https://netco.kg/catalog/acer-aspire-5-rtx2050/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "Softech KG",
        "title": "Lenovo Legion 5 15IAH7 (Core i7-12700H / 16GB / 512GB / RTX 3060)",
        "brand": "Lenovo",
        "specs": "15.6' WQHD 165Hz, Core i7 12th Gen, 16GB DDR5, RTX 3060 6GB",
        "price": Decimal("89000.00"),
        "currency": "KGS",
        "product_url": "https://softech.kg/laptops/lenovo-legion-5/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "DNS Shop KG",
        "title": "Apple MacBook Air 13 M2 (8-core CPU / 8-core GPU / 8GB / 256GB SSD)",
        "brand": "Apple",
        "specs": "13.6' Liquid Retina, Apple M2, 8GB Unified, 256GB SSD, Space Gray",
        "price": Decimal("94500.00"),
        "currency": "KGS",
        "product_url": "https://dns-shop.kg/product/apple-macbook-air-m2-space-gray/",
        "availability_status": "in_stock"
    },
    {
        "source_name": "Baasy.kg",
        "title": "Acer Extensa 15 EX215-32 (Intel N4500 / 8GB / 256GB SSD)",
        "brand": "Acer",
        "specs": "15.6' FHD, Intel Celeron N4500, 8GB RAM, 256GB SSD — доступный для учебы",
        "price": Decimal("23800.00"),
        "currency": "KGS",
        "product_url": "https://baasy.kg/product/acer-extensa-15/",
        "availability_status": "in_stock"
    }
]


def seed_product_offers(db: Session):
    """Инициализация каталога ноутбуков проверенными предложениями Бишкека."""
    count = db.query(ProductOffer).count()
    if count == 0:
        for offer in INITIAL_OFFERS:
            p = ProductOffer(
                source_name=offer["source_name"],
                title=offer["title"],
                brand=offer["brand"],
                specs=offer["specs"],
                price=offer["price"],
                currency=offer["currency"],
                product_url=offer["product_url"],
                checked_at=utc_now(),
                availability_status=offer["availability_status"]
            )
            db.add(p)
        db.commit()


def search_laptop_offers(
    db: Session,
    query: Optional[str] = None,
    brand: Optional[str] = None,
    min_price: Optional[Decimal] = None,
    max_price: Optional[Decimal] = None,
    source_name: Optional[str] = None
) -> List[ProductOffer]:
    """Поиск и фильтрация ноутбуков в каталоге магазинов Бишкека."""
    q = db.query(ProductOffer)

    if query:
        term = f"%{query.strip()}%"
        q = q.filter(
            or_(
                ProductOffer.title.ilike(term),
                ProductOffer.specs.ilike(term),
                ProductOffer.brand.ilike(term)
            )
        )

    if brand:
        q = q.filter(ProductOffer.brand.ilike(f"%{brand.strip()}%"))

    if min_price is not None:
        q = q.filter(ProductOffer.price >= min_price)

    if max_price is not None:
        q = q.filter(ProductOffer.price <= max_price)

    if source_name:
        q = q.filter(ProductOffer.source_name == source_name)

    return q.order_by(ProductOffer.price.asc()).all()

