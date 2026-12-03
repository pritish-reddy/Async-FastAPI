from datetime import date

from pydantic import BaseModel, Field

from api_course.core.config import DBEntity


class CreatePost(BaseModel):
    user_id: int
    title: str = Field(min_length=3, max_length=50)
    content: str = Field(min_length=3, max_length=200)


class PostOutput(DBEntity):
    id: int
    user_id: int
    title: str
    content: str
    published: bool
    created_at: date
