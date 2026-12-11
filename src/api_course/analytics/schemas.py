from datetime import date
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, model_validator


class SalesQuery(BaseModel):
    start_date: date = Field(examples=["2026-01-01"])
    end_date: date = Field(examples=["2026-02-01"])
    top_n: int = Field(default=5, ge=1, le=100)

    @model_validator(mode="after")
    def validate_period(self) -> Self:
        if not 1 <= (self.end_date - self.start_date).days <= 366:
            raise ValueError(
                "Use a date range between 1 and 366 days, with an exclusive end date."
            )
        return self


class BestSellingProduct(BaseModel):
    product_id: int = Field(examples=[1])
    name: str = Field(examples=["Desk Lamp"])
    units_sold: int = Field(examples=[110])
    rank: int = Field(examples=[1])


class SalesAnalyticsResponse(BaseModel):
    sales_revenue: Decimal = Field(examples=["250000.00"])
    total_orders: int = Field(examples=[125])
    average_order_value: Decimal = Field(examples=["2000.00"])
    units_sold: int = Field(examples=[310])
    best_selling_products: list[BestSellingProduct]
