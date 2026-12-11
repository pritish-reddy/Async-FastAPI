from pydantic import BaseModel, Field

from api_course.config import DBEntity


class IncreaseStockCreate(BaseModel):
    product_id: int = Field(gt=0)
    available_quantity: int = Field(ge=0, default=0)


class InventoryResponse(DBEntity):
    product_id: int
    available_quantity: int


class InventorySummary(DBEntity):
    stock: int = Field(validation_alias="available_quantity")
