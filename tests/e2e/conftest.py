from collections.abc import Callable

import httpx
import pytest


@pytest.fixture
def browser(api) -> Callable[[], httpx.AsyncClient]:
    from api_course.main import app

    client, _sessions, _reads = api

    def open_browser() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url=client.base_url
        )

    return open_browser
