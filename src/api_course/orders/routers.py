from typing import Annotated

from fastapi import APIRouter, Path, Query, status

from api_course.db import DBSession
from api_course.orders import services
from api_course.orders.dependencies import OrderCustomerID
from api_course.orders.schemas import OrderCreate, OrderDetailResponse, OrderResponse

router = APIRouter(
    prefix="/orders",
    tags=["Orders"],
)


@router.post("/{id}", status_code=status.HTTP_201_CREATED, response_model=OrderResponse)
async def create_order(
    user_id: Annotated[int, Path(alias="id", description="Buyer ID")],
    payload: OrderCreate,
    session: DBSession,
) -> OrderResponse:
    return await services.create_order(payload, user_id, session)


@router.get("", response_model=list[OrderDetailResponse])
async def list_order_history(
    session: DBSession,
    customer_id: OrderCustomerID,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    product_id: Annotated[int | None, Query(gt=0)] = None,
) -> list[OrderDetailResponse]:
    return await services.list_order_history(
        session, customer_id=customer_id, limit=limit, product_id=product_id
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
