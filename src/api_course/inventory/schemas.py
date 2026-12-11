from pydantic import BaseModel, Field

from api_course.config import DBEntity


class IncreaseStockCreate(BaseModel):
    product_id: int = Field(gt=0, examples=[1])
    available_quantity: int = Field(ge=0, default=0, examples=[15])


class InventoryResponse(DBEntity):
    product_id: int = Field(examples=[1])
    available_quantity: int = Field(examples=[15])


class InventorySummary(DBEntity):
    stock: int = Field(validation_alias="available_quantity", examples=[15])
