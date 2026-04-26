from fastapi.testclient import TestClient

from app.mcp_main import app as mcp_app


def test_mcp_app_root_not_server_error() -> None:
    with TestClient(mcp_app) as client:
        r = client.get("/")
        assert r.status_code != 500
