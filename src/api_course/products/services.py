from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload

from api_course.inventory.models import Inventory
from api_course.products.exceptions import DuplicateSKUError, ProductNotFoundError
from api_course.products.models import Product
from api_course.products.schemas import (
    ProductCreate,
    ProductDetailResponse,
    ProductUpdate,
)

SKU_UNIQUE_CONSTRAINT = "products_sku_key"  # Replace with your exact constraint name


def _is_duplicate_sku_error(exc: IntegrityError) -> bool:
    orig = getattr(exc, "orig", None)
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    if sqlstate != "23505":
        return False

    diag = getattr(orig, "diag", None)
    constraint_name = getattr(diag, "constraint_name", None)
    return constraint_name == SKU_UNIQUE_CONSTRAINT


async def create_product(session: AsyncSession, data: ProductCreate) -> Product:
    stmt = select(Product.id).where(Product.sku == data.sku)
    existing_id = await session.scalar(stmt)
    if existing_id is not None:
        raise DuplicateSKUError(data.sku)

    product = Product(**data.model_dump())
    session.add(product)

    try:
        await session.flush()
        inventory = Inventory(product_id=product.id, available_quantity=0)
        session.add(inventory)
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if _is_duplicate_sku_error(exc):
            raise DuplicateSKUError(data.sku) from exc
        raise

    return product


async def get_product(session: AsyncSession, product_id: int) -> Product:
    stmt = select(Product).where(Product.id == product_id, Product.is_active.is_(True))
    product = await session.scalar(stmt)
    if not product:
        raise ProductNotFoundError(product_id)
    return product


async def get_product_detail(
    session: AsyncSession, product_id: int
) -> ProductDetailResponse:
    stmt = (
        select(Product)
        .where(Product.id == product_id, Product.is_active.is_(True))
        .options(
            joinedload(Product.inventory).load_only(
                Inventory.available_quantity, raiseload=True
            )
        )
    )
    product = await session.scalar(stmt)
    if product is None:
        raise ProductNotFoundError(product_id)
    return ProductDetailResponse.model_validate(product)


async def update_product(
    session: AsyncSession, data: ProductUpdate, product: Product
) -> Product:
    changes = data.model_dump(exclude_unset=True)

    if not changes:
        return product

    if "sku" in changes and changes["sku"] != product.sku:
        existing_id = await session.scalar(
            select(Product.id).where(Product.sku == changes["sku"])
        )
        if existing_id is not None:
            raise DuplicateSKUError(changes["sku"])

    for field, value in changes.items():
        setattr(product, field, value)

    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        if "sku" in changes and _is_duplicate_sku_error(exc):
            raise DuplicateSKUError(changes["sku"]) from exc
        raise

    await session.refresh(product)
    return product


async def delete_product(session: AsyncSession, product: Product) -> None:
    product.is_active = False
    await session.commit()


async def list_all_products(
    session: AsyncSession, limit: int, offset: int
) -> list[Product]:
    stmt = (
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list((await session.scalars(stmt)).all())
