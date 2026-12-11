from sqlalchemy import Update, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.inventory.exceptions import (
    InsufficientStockError,
    InventoryNotFoundError,
)
from api_course.inventory.models import Inventory
from api_course.inventory.schemas import IncreaseStockCreate, InventoryResponse
from api_course.products.dependencies import valid_product
from api_course.products.models import Product


async def deduct_stock(session: AsyncSession, product_id: int, quantity: int) -> None:
    if quantity <= 0:
        raise ValueError("Quantity to deduct must be greater than 0")

    stmt = (
        Update(Inventory)
        .where(
            Inventory.product_id == product_id,
            Inventory.available_quantity >= quantity,
        )
        .values(available_quantity=Inventory.available_quantity - quantity)
        .returning(Inventory.available_quantity)
    )

    result = await session.execute(stmt)
    remaning = result.scalar_one_or_none()

    if remaning is None:
        raise InsufficientStockError(product_id=product_id, requested=quantity)


async def increase_stock(
    session: AsyncSession, data: IncreaseStockCreate
) -> InventoryResponse:
    await valid_product(data.product_id, session)

    stmt = (
        pg_insert(Inventory)
        .values(product_id=data.product_id, available_quantity=data.available_quantity)
        .on_conflict_do_update(
            index_elements=[Inventory.product_id],
            set_={
                "available_quantity": Inventory.available_quantity
                + data.available_quantity
            },
        )
        .returning(Inventory)
    )

    inv = await session.scalar(stmt)
    await session.commit()
    return InventoryResponse.model_validate(inv)


async def get_inventory(session: AsyncSession, product: Product) -> InventoryResponse:
    stmt = select(Inventory).where(Inventory.product_id == product.id)
    inv = await session.scalar(stmt)
    if inv is None:
        raise InventoryNotFoundError(product.id)
    return InventoryResponse.model_validate(inv)


async def list_all_inventory(
    session: AsyncSession, limit: int, offset: int
) -> list[InventoryResponse]:
    stmt = (
        select(Inventory)
        .order_by(Inventory.product_id.asc())
        .offset(offset)
        .limit(limit)
    )
    items = (await session.scalars(stmt)).all()
    return [InventoryResponse.model_validate(item) for item in items]
