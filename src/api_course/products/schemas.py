from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from api_course.config import DBEntity
from api_course.inventory.schemas import InventorySummary


class ProductCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    sku: str = Field(min_length=3, max_length=50)
    description: str | None = Field(min_length=3, max_length=200)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class ProductSummary(DBEntity):
    id: int
    name: str
    sku: str


class ProductResponse(ProductSummary):
    description: str | None
    price: Decimal
    is_active: bool
    created_at: datetime


class ProductDetailResponse(ProductResponse):
    inventory: InventorySummary | None


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=200)
    sku: str | None = Field(default=None, min_length=3, max_length=50)
    description: str | None = Field(default=None, min_length=3, max_length=200)
    price: Decimal | None = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    is_active: bool | None = None

    @field_validator("name", "sku", "price", "is_active")
    @classmethod
    def reject_explicit_none(cls, v):
        if v is None:
            raise ValueError("Field cannot be null")
        return v
