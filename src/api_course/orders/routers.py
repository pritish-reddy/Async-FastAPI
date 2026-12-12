from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from api_course.auth.dependencies import AccessUserID
from api_course.db import DBSession
from api_course.exceptions import PermissionDeniedError
from api_course.orders import services
from api_course.orders.dependencies import OrderCustomerID
from api_course.orders.schemas import (
    OrderCreate,
    OrderDetailResponse,
    OrderHistoryPage,
    OrderHistoryQuery,
    OrderResponse,
)

router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.post("/{id}", status_code=status.HTTP_201_CREATED, response_model=OrderResponse)
async def create_order(
    user_id: Annotated[int, Path(alias="id", description="Buyer ID")],
    payload: OrderCreate,
    session: DBSession,
    authenticated_user_id: AccessUserID,
) -> OrderResponse:
    if user_id != authenticated_user_id:
        raise PermissionDeniedError("You can only create orders for your own account.")
    return await services.create_order(payload, user_id, session)


@router.get("", response_model=OrderHistoryPage)
async def list_order_history(
    session: DBSession,
    customer_id: OrderCustomerID,
    query: Annotated[OrderHistoryQuery, Query()],
) -> OrderHistoryPage:
    return await services.list_order_history(
        session,
        customer_id=customer_id,
        limit=query.limit,
        product_id=query.product_id,
        cursor=query.cursor,
    )


@router.get("/{id}", response_model=OrderDetailResponse)
async def get_order_detail(
    order_id: Annotated[int, Path(alias="id", gt=0, description="Order ID")],
    session: DBSession,
    customer_id: OrderCustomerID,
) -> OrderDetailResponse:
    return await services.get_order_detail(
        session, order_id=order_id, customer_id=customer_id
    )
