from decimal import Decimal

import pytest

pytestmark = pytest.mark.anyio


async def test_catalog_filters_and_numbered_pages(api) -> None:
    from api_course.inventory.models import Inventory
    from api_course.products.models import Product

    client, sessions, reads = api
    async with sessions.begin() as session:
        percent = Product(name="Desk 100% Lamp", sku="PERCENT", price=Decimal(12))
        underscore = Product(name="Desk_Lamp", sku="UNDERSCORE", price=Decimal(18))
        missing = Product(name="Desk spare", sku="MISSING", price=Decimal(18))
        expensive = Product(name="DeskXLamp", sku="EXPENSIVE", price=Decimal(30))
        inactive = Product(
            name="Desk hidden 100%",
            sku="HIDDEN",
            price=Decimal(20),
            is_active=False,
        )
        session.add_all([percent, underscore, missing, expensive, inactive])
        await session.flush()
        session.add_all(
            [
                Inventory(product_id=percent.id, available_quantity=3),
                Inventory(product_id=underscore.id, available_quantity=0),
                Inventory(product_id=expensive.id, available_quantity=5),
                Inventory(product_id=inactive.id, available_quantity=7),
            ]
        )

    async def catalog(**params):
        reads.clear()
        response = await client.get("/products", params=params)
        assert response.status_code == 200, response.text
        body = response.json()
        assert len(reads) == (2 if body["items"] else 1), reads
        return body

    for params in (
        {"min_price": "20", "max_price": "10"},
        {"min_price": "-1"},
        {"limit": 101},
        {"page": 0},
        {"sort": "bad-sort"},
    ):
        assert (await client.get("/products", params=params)).status_code == 422

    assert [item["id"] for item in (await catalog(search="%"))["items"]] == [percent.id]
    assert [item["id"] for item in (await catalog(search="_"))["items"]] == [
        underscore.id
    ]
    filtered = await catalog(
        search="dEsK", in_stock="true", min_price="12", max_price="18"
    )
    assert filtered["total"] == 1
    assert filtered["items"][0]["id"] == percent.id
    assert filtered["items"][0]["inventory"] == {"stock": 3}
    out = await catalog(
        in_stock="false", min_price="18", max_price="18", sort="price_asc"
    )
    assert out["total"] == 2
    assert [(item["id"], item["inventory"]) for item in out["items"]] == [
        (underscore.id, {"stock": 0}),
        (missing.id, None),
    ]

    page = await catalog(sort="price_asc", limit=2, page=2)
    assert {key: page[key] for key in ("total", "page", "limit", "total_pages")} == {
        "total": 4,
        "page": 2,
        "limit": 2,
        "total_pages": 2,
    }
    assert [item["id"] for item in page["items"]] == [missing.id, expensive.id]
    assert [item["id"] for item in (await catalog(sort="price_desc"))["items"]] == [
        expensive.id,
        missing.id,
        underscore.id,
        percent.id,
    ]
    assert [item["id"] for item in (await catalog())["items"]] == [
        expensive.id,
        missing.id,
        underscore.id,
        percent.id,
    ]
    assert await catalog(search="absent") == {
        "items": [],
        "total": 0,
        "page": 1,
        "limit": 20,
        "total_pages": 0,
    }
    assert (await catalog(page=3, limit=2))["total"] == 4
