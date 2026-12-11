import logging
from math import isfinite
from time import perf_counter_ns

from sqlalchemy import event
from sqlalchemy.engine import Engine, ExceptionContext, ExecutionContext

logger = logging.getLogger(__name__)
_STARTED_AT = "_api_course_query_started_at_ns"


def register_query_timing(engine: Engine, *, slow_query_ms: float) -> None:
    if not isfinite(slow_query_ms) or slow_query_ms < 0:
        raise ValueError("DB_SLOW_QUERY_MS must be a finite, non-negative number.")

    def finish(context: ExecutionContext | None, outcome: str) -> None:
        started_ns = getattr(context, _STARTED_AT, None)
        if started_ns is None:
            return
        delattr(context, _STARTED_AT)
        duration_ms = (perf_counter_ns() - started_ns) / 1_000_000
        if duration_ms >= slow_query_ms:
            logger.warning(
                "Slow database query (%.2f ms)",
                duration_ms,
                extra={
                    "event": "db.slow_query",
                    "duration_ms": round(duration_ms, 3),
                    "outcome": outcome,
                },
            )

    @event.listens_for(engine, "before_cursor_execute")
    def start(_conn, _cursor, _statement, _parameters, context, _executemany):
        if context is not None:
            setattr(context, _STARTED_AT, perf_counter_ns())

    @event.listens_for(engine, "after_cursor_execute")
    def complete(_conn, _cursor, _statement, _parameters, context, _executemany):
        finish(context, "ok")

    @event.listens_for(engine, "handle_error")
    def failed(error: ExceptionContext) -> None:
        finish(error.execution_context, "error")
