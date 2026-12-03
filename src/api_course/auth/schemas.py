from datetime import date

from pydantic import BaseModel, EmailStr, Field

from api_course.core.config import DBEntity


class UserCreate(BaseModel):
    first_name: str = Field(min_length=3, max_length=50)
    last_name: str | None = Field(default=None, max_length=50)
    email: EmailStr
    phone_number: str = Field(min_length=10, max_length=10)


class UserResponse(DBEntity):
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    phone_number: str
    is_active: bool
    created_at: date
