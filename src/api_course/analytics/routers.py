from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api_course.analytics.schemas import SalesAnalyticsResponse, SalesQuery
from api_course.analytics.services import get_sales_analytics
from api_course.db import DBSession

router = APIRouter(prefix="/admin/analytics", tags=["Analytics"])


async def require_analytics_admin() -> None:
    """Require verified admin authorization before serving sales data."""
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Admin authentication is required to read sales analytics.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.get("/sales", dependencies=[Depends(require_analytics_admin)])
async def sales_analytics(
    session: DBSession, query: Annotated[SalesQuery, Query()]
) -> SalesAnalyticsResponse:
    return await get_sales_analytics(session, query)
