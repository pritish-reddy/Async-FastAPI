from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, Index, Numeric, String, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from api_course.db import Base

if TYPE_CHECKING:
    from api_course.inventory.models import Inventory
    from api_course.orders.models import OrderItem


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(200))

    sku: Mapped[str] = mapped_column(String(50), unique=True)

    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    price: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (CheckConstraint("price > 0", name="ck_products_price"),)

    inventory: Mapped[Inventory | None] = relationship(
        back_populates="product", lazy="raise"
    )

    items: Mapped[list[OrderItem]] = relationship(
        back_populates="product", lazy="raise"
    )


Index(
    "ix_products_active_name_trgm",
    Product.name,
    postgresql_using="gin",
    postgresql_ops={"name": "gin_trgm_ops"},
    postgresql_where=Product.is_active.is_(True),
)
Index(
    "ix_products_active_price_id",
    Product.price,
    Product.id,
    postgresql_where=Product.is_active.is_(True),
)
