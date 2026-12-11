from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


class ProductSort(StrEnum):
    NEWEST = "newest"
    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"


class ProductCatalogQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    search: str | None = Field(default=None, examples=["desk lamp"])
    min_price: Decimal | None = Field(default=None, ge=0, examples=["10.00"])
    max_price: Decimal | None = Field(default=None, ge=0, examples=["50.00"])
    in_stock: bool | None = Field(default=None, examples=[True])
    sort: ProductSort = ProductSort.NEWEST
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def validate_price_range(self) -> Self:
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must be less than or equal to max_price.")
        return self


class ProductCatalogPage(BaseModel):
    items: list[ProductDetailResponse]
    total: int = Field(examples=[125])
    page: int = Field(examples=[1])
    limit: int = Field(examples=[20])
    total_pages: int = Field(examples=[7])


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
