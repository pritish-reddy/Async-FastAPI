import pytest
from pydantic import ValidationError

from api_course.analytics.schemas import SalesQuery


@pytest.mark.parametrize(
    "params",
    [
        {"start_date": "2026-01-01", "end_date": "2026-01-01"},
        {"start_date": "2026-01-02", "end_date": "2026-01-01"},
        {"start_date": "2024-01-01", "end_date": "2025-01-02"},
        {"start_date": "2026-01-01", "end_date": "2026-01-02", "top_n": 0},
        {"start_date": "2026-01-01", "end_date": "2026-01-02", "top_n": 101},
    ],
)
def test_sales_query_rejects_invalid_periods_and_limits(params: dict) -> None:
    with pytest.raises(ValidationError):
        SalesQuery.model_validate(params)
