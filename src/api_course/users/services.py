from sqlalchemy.ext.asyncio import AsyncSession

from api_course.users.models import User
from api_course.users.schemas import CreateUser, UserResponse


async def create_user(payload: CreateUser, session: AsyncSession) -> UserResponse:
    user = User(**payload.model_dump())
    session.add(user)
    await session.commit()
    return UserResponse.model_validate(user)
