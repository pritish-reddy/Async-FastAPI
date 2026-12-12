import pytest

pytestmark = pytest.mark.anyio
CSRF = {"X-CSRF-Protection": "1"}


async def test_logging_out_on_one_device_keeps_the_other_device_signed_in(
    browser,
) -> None:
    payload = {
        "email": "devices@example.com",
        "password": "test-several-device-passphrase",
    }
    async with browser() as laptop, browser() as phone:
        signup = await laptop.post("/auth/register", json=payload)
        assert signup.status_code == 201, signup.text
        first = await laptop.post("/auth/login", json=payload, headers=CSRF)
        second = await phone.post("/auth/login", json=payload, headers=CSRF)
        assert first.status_code == second.status_code == 200
        assert first.cookies["refresh_session"] != second.cookies["refresh_session"]

        assert (await laptop.post("/auth/logout", headers=CSRF)).status_code == 204
        assert (await laptop.post("/auth/refresh", headers=CSRF)).status_code == 401
        refreshed = await phone.post("/auth/refresh", headers=CSRF)
        assert refreshed.status_code == 200, refreshed.text
        profile = await phone.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {refreshed.json()['access_token']}"},
        )
        assert profile.status_code == 200
        assert profile.json()["id"] == signup.json()["id"]
