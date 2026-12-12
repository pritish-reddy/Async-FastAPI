import pytest
from pydantic import ValidationError

from api_course.inventory.schemas import IncreaseStockCreate


@pytest.mark.parametrize(
    ("product_id", "quantity"),
    [(0, 1), (-1, 1), (1, -1), (1, "1.5"), (1, None)],
)
def test_stock_request_rejects_invalid_products_and_quantities(
    product_id: int, quantity: object
) -> None:
    with pytest.raises(ValidationError):
        IncreaseStockCreate.model_validate(
            {"product_id": product_id, "available_quantity": quantity}
        )


def test_stock_request_defaults_to_zero_units() -> None:
    assert IncreaseStockCreate(product_id=1).available_quantity == 0
