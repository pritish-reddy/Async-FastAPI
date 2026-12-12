from fastapi import APIRouter, status

from api_course.auth import services
from api_course.auth.dependencies import AuthConfig
from api_course.auth.schemas import RegisterRequest
from api_course.db import DBSession
from api_course.users.schemas import UserResponse

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: RegisterRequest, session: DBSession, settings: AuthConfig
) -> UserResponse:
    return await services.register(session, payload, settings)
