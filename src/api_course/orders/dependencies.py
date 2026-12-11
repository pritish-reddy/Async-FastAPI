from typing import Annotated

from fastapi import Depends, HTTPException, status


async def get_order_customer_id() -> int:
    """Require a verified identity; local integration tests override this dependency."""
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication is required to read orders.",
        headers={"WWW-Authenticate": "Bearer"},
    )


OrderCustomerID = Annotated[int, Depends(get_order_customer_id)]
