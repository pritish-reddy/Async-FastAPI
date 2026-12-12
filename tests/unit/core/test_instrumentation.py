from unittest.mock import Mock

import pytest

from api_course.db_instrumentation import register_query_timing


@pytest.mark.parametrize("threshold", [-1, float("nan"), float("inf"), -float("inf")])
def test_query_timing_rejects_invalid_threshold_before_registering_events(
    threshold: float,
) -> None:
    engine = Mock()
    with pytest.raises(ValueError, match="finite, non-negative"):
        register_query_timing(engine, slow_query_ms=threshold)
    assert not engine.mock_calls
