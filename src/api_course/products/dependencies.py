from typing import Annotated

from fastapi import Depends

from api_course.db import DBSession
from api_course.products import services
from api_course.products.models import Product


async def valid_product(product_id: int, session: DBSession) -> Product:
    return await services.get_product(session, product_id)


ValidProduct = Annotated[Product, Depends(valid_product)]