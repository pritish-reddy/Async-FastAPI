from fastapi import APIRouter, status

from api_course.db import DBSession
from api_course.orders import services
from api_course.orders.schemas import OrderCreate, OrderResponse

router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.post(
    "/{user_id}", status_code=status.HTTP_201_CREATED, response_model=OrderResponse
)
async def create_order(
    user_id: int, payload: OrderCreate, session: DBSession
) -> OrderResponse:
    return await services.create_order(payload, user_id, session)
