import pytest

from tests.factories.shop import create_product, seed_user

pytestmark = pytest.mark.anyio


async def test_product_crud_and_stock_permissions(api) -> None:
    client, sessions, _reads = api
    _, admin = await seed_user(sessions, "admin", admin=True)
    _, customer = await seed_user(sessions, "shopper")
    payload = {
        "name": "Desk lamp",
        "sku": "LAMP-001",
        "price": "29.95",
        "description": "Adjustable lamp",
    }

    assert (await client.get("/health/db")).json() == {"database": True}
    assert (await client.post("/products", json=payload)).status_code == 401
    assert (
        await client.post("/products", headers=customer, json=payload)
    ).status_code == 403

    created = await client.post("/products", headers=admin, json=payload)
    assert created.status_code == 201, created.text
    path = f"/products/{created.json()['id']}"
    product_id = created.json()["id"]
    assert (await client.get(path)).json()["inventory"] == {"stock": 0}

    repeated = await client.post("/products", headers=admin, json=payload)
    assert repeated.status_code == 409
    assert repeated.json()["error_code"] == "DUPLICATE_SKU"

    other_id = await create_product(client, admin, "OTHER")
    duplicate_patch = await client.patch(path, headers=admin, json={"sku": "OTHER"})
    assert duplicate_patch.status_code == 409
    assert duplicate_patch.json()["error_code"] == "DUPLICATE_SKU"

    assert (
        await client.patch(path, headers=customer, json={"description": None})
    ).status_code == 403
    assert (
        await client.patch(path, headers=admin, json={"is_active": None})
    ).status_code == 422
    changed = await client.patch(
        path, headers=admin, json={"description": None, "price": "30.10"}
    )
    assert changed.status_code == 200, changed.text
    assert changed.json()["description"] is None
    assert changed.json()["price"] == "30.10"
    assert changed.json()["sku"] == payload["sku"]
    assert changed.json()["name"] == payload["name"]

    restock = {"product_id": product_id, "available_quantity": 4}
    assert (await client.post("/inventory", json=restock)).status_code == 401
    assert (
        await client.post("/inventory", headers=customer, json=restock)
    ).status_code == 403
    assert (
        await client.post(
            "/inventory", headers=admin, json=restock | {"available_quantity": -1}
        )
    ).status_code == 422
    for expected in (4, 8):
        added = await client.post("/inventory", headers=admin, json=restock)
        assert added.status_code == 201, added.text
        assert added.json()["available_quantity"] == expected

    assert (
        await client.get("/inventory", params={"limit": 1, "offset": 1})
    ).json() == [{"product_id": other_id, "available_quantity": 0}]
    assert (await client.get("/inventory", params={"limit": 101})).status_code == 422

    assert (await client.delete(path, headers=customer)).status_code == 403
    assert (await client.delete(path, headers=admin)).status_code == 200
    assert (await client.get(path)).status_code == 404
    assert (await client.get(f"/inventory/{product_id}")).status_code == 404
    assert (
        await client.post("/inventory", headers=admin, json=restock)
    ).status_code == 404
    assert [item["id"] for item in (await client.get("/products")).json()["items"]] == [
        other_id
    ]
    assert (
        await client.post("/products", headers=admin, json=payload)
    ).status_code == 409
