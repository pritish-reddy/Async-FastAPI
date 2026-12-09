from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from api_course.products.exceptions import ProductNotFoundError
from api_course.products.models import Product
from api_course.products.schemas import ProductCreate


async def create_product(session: AsyncSession, data: ProductCreate) -> Product:
    product = Product(**data.model_dump())

    session.add(product)
    await session.commit()
    return product


async def get_product(session: AsyncSession, id: int) -> Product:
    stmt = select(Product).where(Product.id == id, Product.is_active.is_(True))
    product = await session.scalar(stmt)
    if not product:
        raise ProductNotFoundError(id)
    return product
