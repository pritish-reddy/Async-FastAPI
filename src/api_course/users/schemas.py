from datetime import datetime

from pydantic import EmailStr, Field

from api_course.config import DBEntity


class UserResponse(DBEntity):
    id: int = Field(examples=[1])
    email: EmailStr = Field(examples=["shopper@example.com"])
    is_active: bool = Field(examples=[True])
    created_at: datetime = Field(examples=["2026-01-15T10:30:00Z"])
