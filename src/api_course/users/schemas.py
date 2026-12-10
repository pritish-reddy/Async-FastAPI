from datetime import datetime

from pydantic import BaseModel, EmailStr

from api_course.config import DBEntity


class CreateUser(BaseModel):
    email: EmailStr


class UserResponse(DBEntity):
    id: int
    email: EmailStr
    is_active: bool
    created_at: datetime
