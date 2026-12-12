from decimal import Decimal

import pytest
from pydantic import ValidationError

from api_course.products.schemas import (
    ProductCatalogQuery,
    ProductCreate,
    ProductUpdate,
)


@pytest.mark.parametrize("field", ["name", "sku", "price", "is_active"])
def test_product_patch_rejects_explicit_null_for_required_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        ProductUpdate.model_validate({field: None})


def test_product_patch_distinguishes_omitted_description_from_null() -> None:
    assert ProductUpdate().model_dump(exclude_unset=True) == {}
    assert ProductUpdate(description=None).model_dump(exclude_unset=True) == {
        "description": None
    }


@pytest.mark.parametrize("price", ["0", "-0.01", "1.001", "10000000000.00", "Infinity"])
def test_product_price_must_fit_the_numeric_column(price: str) -> None:
    with pytest.raises(ValidationError):
        ProductCreate.model_validate(
            {"name": "Desk Lamp", "sku": "LAMP", "description": None, "price": price}
        )


def test_product_price_uses_decimal() -> None:
    product = ProductCreate.model_validate(
        {"name": "Desk Lamp", "sku": "LAMP", "description": None, "price": "29.95"}
    )
    assert isinstance(product.price, Decimal)
    assert product.price == Decimal("29.95")


@pytest.mark.parametrize(
    "params",
    [
        {"min_price": "2", "max_price": "1"},
        {"page": 0},
        {"limit": 101},
        {"sort": "name"},
        {"unknown": True},
    ],
)
def test_catalog_rejects_invalid_filters(params: dict) -> None:
    with pytest.raises(ValidationError):
        ProductCatalogQuery.model_validate(params)
