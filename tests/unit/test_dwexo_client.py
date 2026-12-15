from mcp_server.clients.dwexo_client import DwexoClient
from mcp_server.config import settings


def test_agent_and_server_share_mcp_auth_configuration():
    from agent.graph.nodes.executor import MCP_API_KEY, MCP_URL
    from mcp_server.middleware.auth import VALID_KEY

    assert MCP_API_KEY == settings.MCP_API_KEY
    assert VALID_KEY == settings.MCP_API_KEY
    assert MCP_URL == settings.MCP_SERVER_URL


def test_dwexo_client_uses_application_settings(monkeypatch):
    monkeypatch.setattr(settings, "DWEXO_API_URL", "https://dwexo.example/api/")
    monkeypatch.setattr(settings, "DWEXO_TOKEN", "test-token")
    monkeypatch.setattr(settings, "HTTP_TIMEOUT", 12.5)

    client = DwexoClient()

    assert client.base_url == "https://dwexo.example/api"
    assert client.token == "test-token"
    assert client.timeout == 12.5
    assert client.is_configured()
    assert client._headers()["Authorization"].endswith("test-token")
