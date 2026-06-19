"""/health 端点测试。"""


def test_health_returns_ok(client):
    """健康检查返回 200 + status ok。"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["env"] in ("development", "test")
    assert "version" in data


def test_openapi_docs_available(client):
    """/docs 端点可访问。"""
    response = client.get("/docs")
    assert response.status_code == 200


def test_openapi_json_available(client):
    """/openapi.json 返回 OpenAPI schema。"""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "paths" in schema
    assert "/health" in schema["paths"]
