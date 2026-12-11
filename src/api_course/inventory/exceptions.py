from api_course.exceptions import ConflictError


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
