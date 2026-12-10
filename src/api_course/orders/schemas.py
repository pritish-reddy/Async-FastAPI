from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from api_course.config import DBEntity
from api_course.orders.models import OrderStatus


class OrderItemCreate(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, le=100)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1, max_length=50)


class OrderResponse(DBEntity):
    id: int
    user_id: int
    status: OrderStatus
    total_amount: Decimal
    created_at: datetime


class OrderItemCreateResponse(DBEntity):
    product_id: int
    quantity: int
    unit_price: Decimal
