from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from api_course.config import DBEntity
from api_course.inventory.schemas import InventorySummary


class ProductCreate(BaseModel):
    name: str = Field(min_length=3, max_length=200, examples=["Desk Lamp"])
    sku: str = Field(min_length=3, max_length=50, examples=["LAMP-001"])
    description: str | None = Field(
        min_length=3, max_length=200, examples=["Adjustable LED desk lamp"]
    )
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2, examples=["29.95"])


class ProductSummary(DBEntity):
    id: int = Field(examples=[1])
    name: str = Field(examples=["Desk Lamp"])
    sku: str = Field(examples=["LAMP-001"])


class ProductResponse(ProductSummary):
    description: str | None = Field(examples=["Adjustable LED desk lamp"])
    price: Decimal = Field(examples=["29.95"])
    is_active: bool = Field(examples=[True])
    created_at: datetime = Field(examples=["2026-01-15T10:00:00Z"])


class ProductDetailResponse(ProductResponse):
    inventory: InventorySummary | None = Field(examples=[{"stock": 15}])


class ProductUpdate(BaseModel):
    name: str | None = Field(
        default=None, min_length=3, max_length=200, examples=["Desk Lamp"]
    )
    sku: str | None = Field(
        default=None, min_length=3, max_length=50, examples=["LAMP-001"]
    )
    description: str | None = Field(
        default=None,
        min_length=3,
        max_length=200,
        examples=["LED desk lamp with three brightness levels"],
    )
    price: Decimal | None = Field(
        default=None, gt=0, max_digits=12, decimal_places=2, examples=["34.95"]
    )
    is_active: bool | None = Field(default=None, examples=[True])

    @field_validator("name", "sku", "price", "is_active")
    @classmethod
    def reject_explicit_none(cls, v):
        if v is None:
            raise ValueError("Field cannot be null")
        return v
