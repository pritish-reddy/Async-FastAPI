from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from api_course.config import DBEntity
from api_course.orders.models import OrderStatus
from api_course.products.schemas import ProductSummary


class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)

    @field_validator("items")
    @classmethod
    def reject_duplicate_products(
        cls, items: list[OrderItemCreate]
    ) -> list[OrderItemCreate]:
        product_ids: set[int] = set()
        for item in items:
            if item.product_id in product_ids:
                raise ValueError(
                    f"Product ID {item.product_id} appears more than once."
                )
            product_ids.add(item.product_id)
        return items


class OrderResponse(DBEntity):
    id: int
    user_id: int
    status: OrderStatus
    total_amount: Decimal
    created_at: datetime


class OrderItemResponse(DBEntity):
    product_id: int
    quantity: int
    unit_price: Decimal
    product: ProductSummary


class OrderDetailResponse(OrderResponse):
    items: list[OrderItemResponse]
