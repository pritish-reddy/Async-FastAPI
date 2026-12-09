from fastapi import APIRouter, status

from api_course.main import DBSession
from api_course.products import services
from api_course.products.schemas import ProductCreate, ProductResponse

router = APIRouter(
    prefix="/products",
    tags=["Products"],
)


@router.post("/", status_code=status.HTTP_201_CREATED, response_model=ProductResponse)
async def create_product(payload: ProductCreate, session: DBSession) -> ProductResponse:
    product = await services.create_product(session, payload)
    return ProductResponse.model_validate(product)


@router.get("/{product_id}", response_model=ProductResponse)
async def get_product(payload: int, session: DBSession) -> ProductCreate:
    product = services.get_product(session, payload)
    return ProductResponse.model_validate(product)
