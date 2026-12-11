from base64 import b64decode, urlsafe_b64encode
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from api_course.orders.exceptions import InvalidOrderCursorError

MAX_CURSOR_LENGTH = 512
PositiveID = Annotated[int, Field(gt=0, le=2_147_483_647)]


class OrderHistoryCursor(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    created_at: AwareDatetime
    id: PositiveID
    customer_id: PositiveID
    product_id: PositiveID | None
    sort: Literal["created_at_desc_id_desc"] = "created_at_desc_id_desc"

    def encode(self) -> str:
        return (
            urlsafe_b64encode(self.model_dump_json().encode())
            .rstrip(b"=")
            .decode("ascii")
        )

    @classmethod
    def decode(cls, token: str, *, customer_id: int, product_id: int | None) -> Self:
        if not 1 <= len(token) <= MAX_CURSOR_LENGTH:
            raise InvalidOrderCursorError()
        try:
            padded = token + "=" * (-len(token) % 4)
            cursor = cls.model_validate_json(
                b64decode(padded, altchars=b"-_", validate=True)
            )
        except ValueError:
            raise InvalidOrderCursorError() from None

        if (
            cursor.encode() != token
            or cursor.customer_id != customer_id
            or cursor.product_id != product_id
        ):
            raise InvalidOrderCursorError()
        return cursor
