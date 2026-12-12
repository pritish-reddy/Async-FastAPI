import pytest
from sqlalchemy import text

from tests.factories.shop import create_product

pytestmark = pytest.mark.anyio
CSRF = {"X-CSRF-Protection": "1"}


async def test_shopper_registers_checks_out_refreshes_and_signs_out(
    api, browser
) -> None:
    shopper, sessions, _reads = api
    admin_credentials = {
        "email": "operator@example.com",
        "password": "test-operator-passphrase",
    }
    shopper_credentials = {
        "email": "buyer@example.com",
        "password": "test-buyer-passphrase",
    }
    async with browser() as operator:
        signup = await operator.post("/auth/register", json=admin_credentials)
        assert signup.status_code == 201, signup.text
        async with sessions.begin() as session:
            await session.execute(
                text("UPDATE users SET is_admin = true WHERE id = :id"),
                {"id": signup.json()["id"]},
            )
        login = await operator.post("/auth/login", json=admin_credentials, headers=CSRF)
        assert login.status_code == 200, login.text
        admin = {"Authorization": f"Bearer {login.json()['access_token']}"}
        lamp = await create_product(operator, admin, "E2E-LAMP", stock=2, price="19.95")
        cable = await create_product(
            operator, admin, "E2E-CABLE", stock=1, price="5.10"
        )

    catalog = await shopper.get("/products", params={"in_stock": True})
    assert catalog.status_code == 200
    assert {item["id"] for item in catalog.json()["items"]} == {lamp, cable}

    signup = await shopper.post("/auth/register", json=shopper_credentials)
    assert signup.status_code == 201, signup.text
    buyer_id = signup.json()["id"]
    login = await shopper.post("/auth/login", json=shopper_credentials, headers=CSRF)
    assert login.status_code == 200, login.text
    assert "httponly" in login.headers["set-cookie"].lower()
    assert "secure" in login.headers["set-cookie"].lower()
    assert "samesite=strict" in login.headers["set-cookie"].lower()
    bearer = {"Authorization": f"Bearer {login.json()['access_token']}"}

    order = await shopper.post(
        f"/orders/{buyer_id}",
        headers=bearer,
        json={
            "items": [
                {"product_id": cable, "quantity": 1},
                {"product_id": lamp, "quantity": 2},
            ]
        },
    )
    assert order.status_code == 201, order.text
    assert order.json()["total_amount"] == "45.00"
    order_id = order.json()["id"]
    assert (await shopper.get(f"/products/{lamp}")).json()["inventory"] == {"stock": 0}

    refreshed = await shopper.post("/auth/refresh", headers=CSRF)
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.cookies["refresh_session"] != login.cookies["refresh_session"]
    bearer = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    detail = await shopper.get(f"/orders/{order_id}", headers=bearer)
    assert detail.status_code == 200
    assert [
        (item["product_id"], item["unit_price"]) for item in detail.json()["items"]
    ] == [
        (lamp, "19.95"),
        (cable, "5.10"),
    ]
    history = await shopper.get("/orders", params={"product_id": cable}, headers=bearer)
    assert [entry["id"] for entry in history.json()["items"]] == [order_id]

    async with browser() as other:
        credentials = {
            "email": "other@example.com",
            "password": "test-other-passphrase",
        }
        assert (await other.post("/auth/register", json=credentials)).status_code == 201
        signed_in = await other.post("/auth/login", json=credentials, headers=CSRF)
        assert signed_in.status_code == 200
        other_bearer = {"Authorization": f"Bearer {signed_in.json()['access_token']}"}
        assert (
            await other.get(f"/orders/{order_id}", headers=other_bearer)
        ).status_code == 404
        assert (await other.get("/orders", headers=other_bearer)).json()["items"] == []

    assert (await shopper.post("/auth/logout", headers=CSRF)).status_code == 204
    assert "refresh_session" not in shopper.cookies
    assert (await shopper.post("/auth/refresh", headers=CSRF)).status_code == 401
