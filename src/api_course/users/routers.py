from fastapi import APIRouter, status

from api_course.db import DBSession
from api_course.users import services
from api_course.users.schemas import CreateUser, UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(payload: CreateUser, session: DBSession) -> UserResponse:
    return await services.create_user(payload, session)
