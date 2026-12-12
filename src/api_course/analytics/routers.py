from typing import Annotated

from fastapi import APIRouter, Depends, Query

from api_course.analytics.schemas import SalesAnalyticsResponse, SalesQuery
from api_course.analytics.services import get_sales_analytics
from api_course.auth.dependencies import require_admin
from api_course.db import DBSession

router = APIRouter(prefix="/admin/analytics", tags=["Analytics"])


@router.get("/sales", dependencies=[Depends(require_admin)])
async def sales_analytics(
    session: DBSession, query: Annotated[SalesQuery, Query()]
) -> SalesAnalyticsResponse:
    return await get_sales_analytics(session, query)
