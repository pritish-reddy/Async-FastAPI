from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from api_course.auth.dependencies import require_admin
from api_course.db import DBSession
from api_course.products import services
from api_course.products.dependencies import ValidProduct
from api_course.products.schemas import (
    ProductCatalogPage,
    ProductCatalogQuery,
    ProductCreate,
    ProductDetailResponse,
    ProductResponse,
    ProductUpdate,
)

router = APIRouter(
    prefix="/products",
    tags=["Products"],
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ProductResponse,
    dependencies=[Depends(require_admin)],
)
async def create_product(payload: ProductCreate, session: DBSession) -> ProductResponse:
    product = await services.create_product(session, payload)
    return ProductResponse.model_validate(product)


@router.get("", response_model=ProductCatalogPage)
async def list_all_products(
    session: DBSession, query: Annotated[ProductCatalogQuery, Query()]
) -> ProductCatalogPage:
    return await services.list_all_products(session, query)


@router.get("/{product_id}", response_model=ProductDetailResponse)
async def get_product(product_id: int, session: DBSession) -> ProductDetailResponse:
    return await services.get_product_detail(session, product_id)


@router.patch(
    "/{product_id}",
    response_model=ProductResponse,
    dependencies=[Depends(require_admin)],
)
async def update_product(
    payload: ProductUpdate, product: ValidProduct, session: DBSession
) -> ProductResponse:
    updated_product = await services.update_product(session, payload, product)
    return ProductResponse.model_validate(updated_product)


@router.delete(
    "/{product_id}",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_admin)],
)
async def delete_product(product: ValidProduct, session: DBSession) -> dict[str, str]:
    sku = product.sku
    await services.delete_product(session, product)
    return {"message": f"deleted product {sku}"}
