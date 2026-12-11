from api_course.exceptions import ConflictError, NotFoundError


class InventoryNotFoundError(NotFoundError):
    error_code = "INVENTORY_NOT_FOUND"

    def __init__(self, product_id: int) -> None:
        super().__init__(f"Inventory for product {product_id} was not found.")


class InsufficientStockError(ConflictError):
    error_code = "INSUFFICIENT_STOCK"

    def __init__(
        self,
        product_id: int,
        requested: int,
        available: int | None = None,
    ) -> None:
        detail = f"Insufficient stock for product {product_id} (requested {requested}"
        if available is not None:
            detail += f", available {available}"
        detail += ")."

        super().__init__(message=detail)
