from api_course.exceptions import ConflictError, NotFoundError


class ProductNotFoundError(NotFoundError):
    error_code = "PRODUCT_NOT_FOUND"

    def __init__(self, product_id: int):
        self.product_id = product_id
        super().__init__(f"Product with id '{product_id}' is not found.")


class DuplicateSKUError(ConflictError):
    error_code = "DUPLICATE_SKU"

    def __init__(self, sku: str):
        self.sku = sku
        super().__init__(f"Product with SKU '{sku}' already exists.")
