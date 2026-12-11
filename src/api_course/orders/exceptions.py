from decimal import Decimal

from api_course.exceptions import AppError, NotFoundError


class InvalidOrderCursorError(AppError):
    error_code = "INVALID_ORDER_CURSOR"

    def __init__(self) -> None:
        super().__init__("The cursor is invalid for this order history request.")


class BuyerNotFoundError(NotFoundError):
    error_code = "BUYER_NOT_FOUND"

    def __init__(self, user_id: int) -> None:
        super().__init__(f"Buyer with ID {user_id} was not found.")


class OrderNotFoundError(NotFoundError):
    error_code = "ORDER_NOT_FOUND"

    def __init__(self, order_id: int) -> None:
        super().__init__(f"Order with ID {order_id} was not found.")


class OrderTotalTooLargeError(AppError):
    status_code = 422
    error_code = "ORDER_TOTAL_TOO_LARGE"

    def __init__(self, max_total: Decimal) -> None:
        super().__init__(f"Order total cannot exceed {max_total}.")
