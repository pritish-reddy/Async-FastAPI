from typing import Annotated

from fastapi import Depends

from api_course.auth.dependencies import CurrentUser


async def get_order_customer_id(user: CurrentUser) -> int:
    return user.id


OrderCustomerID = Annotated[int, Depends(get_order_customer_id)]
