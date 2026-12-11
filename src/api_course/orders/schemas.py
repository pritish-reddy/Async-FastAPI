from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from api_course.config import DBEntity
from api_course.orders.models import OrderStatus
from api_course.products.schemas import ProductSummary


class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0, examples=[1])
    quantity: int = Field(gt=0, le=100, examples=[2])


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(
        min_length=1,
        max_length=50,
        examples=[[{"product_id": 1, "quantity": 2}, {"product_id": 2, "quantity": 1}]],
    )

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
    id: int = Field(examples=[101])
    user_id: int = Field(examples=[1])
    status: OrderStatus = Field(examples=["pending"])
    total_amount: Decimal = Field(examples=["69.85"])
    created_at: datetime = Field(examples=["2026-01-15T11:00:00Z"])


class OrderItemResponse(DBEntity):
    product_id: int = Field(examples=[1])
    quantity: int = Field(examples=[2])
    unit_price: Decimal = Field(examples=["29.95"])
    product: ProductSummary = Field(
        examples=[{"id": 1, "name": "Desk Lamp", "sku": "LAMP-001"}]
    )


class OrderDetailResponse(OrderResponse):
    items: list[OrderItemResponse] = Field(
        examples=[
            [
                {
                    "product_id": 1,
                    "quantity": 2,
                    "unit_price": "29.95",
                    "product": {"id": 1, "name": "Desk Lamp", "sku": "LAMP-001"},
                },
                {
                    "product_id": 2,
                    "quantity": 1,
                    "unit_price": "9.95",
                    "product": {"id": 2, "name": "USB-C Cable", "sku": "CABLE-001"},
                },
            ]
        ]
    )


class OrderHistoryQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    limit: int = Field(default=20, ge=1, le=100)
    product_id: int | None = Field(default=None, gt=0)
    cursor: str | None = None


class OrderHistoryPage(BaseModel):
    items: list[OrderDetailResponse]
    has_more: bool = Field(examples=[False])
    next_cursor: str | None = Field(examples=[None])
