import pytest

pytestmark = pytest.mark.anyio


async def test_schema_documents_bearer_auth_and_password_examples(api) -> None:
    client, _sessions, _reads = api
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()

    bearer = schema["components"]["securitySchemes"]["HTTPBearer"]
    assert bearer["type"] == "http"
    assert bearer["scheme"] == "bearer"
    assert bearer["bearerFormat"] == "JWT"

    schemas = schema["components"]["schemas"]
    assert schemas["RegisterRequest"]["properties"]["password"]["writeOnly"] is True
    assert schemas["RegisterRequest"]["properties"]["password"]["examples"]
    assert schemas["LoginRequest"]["properties"]["password"]["examples"]
    assert "password" not in schemas["UserResponse"]["properties"]

    paths = schema["paths"]
    assert not paths["/products"]["get"].get("security")
    for path, method in (
        ("/auth/me", "get"),
        ("/products", "post"),
        ("/products/{product_id}", "patch"),
        ("/products/{product_id}", "delete"),
        ("/orders", "get"),
        ("/orders/{id}", "get"),
        ("/orders/{id}", "post"),
        ("/inventory", "post"),
        ("/admin/analytics/sales", "get"),
    ):
        assert paths[path][method]["security"] == [{"HTTPBearer": []}]
