import httpx
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def seed_user(
    sessions: async_sessionmaker[AsyncSession], name: str, *, admin: bool = False
) -> tuple[int, dict[str, str]]:
    from api_course.auth.security import create_access_token
    from api_course.auth.settings import get_auth_settings
    from api_course.users.models import User

    async with sessions.begin() as session:
        user = User(email=f"{name}@example.com", is_admin=admin)
        session.add(user)
        await session.flush()
        user_id = user.id
    return user_id, {
        "Authorization": f"Bearer {create_access_token(user_id, get_auth_settings())}"
    }


async def create_product(
    client: httpx.AsyncClient,
    admin_headers: dict[str, str],
    sku: str,
    *,
    stock: int = 0,
    price: str = "19.95",
) -> int:
    response = await client.post(
        "/products",
        headers=admin_headers,
        json={
            "name": f"Product {sku}",
            "sku": sku,
            "price": price,
            "description": None,
        },
    )
    assert response.status_code == 201, response.text
    product_id: int = response.json()["id"]
    if stock:
        response = await client.post(
            "/inventory",
            json={"product_id": product_id, "available_quantity": stock},
            headers=admin_headers,
        )
        assert response.status_code == 201, response.text
    return product_id
