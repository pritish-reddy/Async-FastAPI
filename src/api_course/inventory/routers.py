from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from api_course.auth.dependencies import require_admin
from api_course.db import DBSession
from api_course.inventory import services
from api_course.inventory.schemas import IncreaseStockCreate, InventoryResponse
from api_course.products.dependencies import ValidProduct

router = APIRouter(prefix="/inventory", tags=["Inventory"])


@router.post(
    "",
    response_model=InventoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def increase_stock(
    session: DBSession, payload: IncreaseStockCreate
) -> InventoryResponse:
    return await services.increase_stock(session, payload)


@router.get("", response_model=list[InventoryResponse])
async def list_all_inventory(
    session: DBSession,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=0, le=100)] = 20,
):
    return await services.list_all_inventory(session, limit=limit, offset=offset)


@router.get("/{product_id}", response_model=InventoryResponse)
async def get_inventory(session: DBSession, product: ValidProduct) -> InventoryResponse:
    return await services.get_inventory(session, product)
