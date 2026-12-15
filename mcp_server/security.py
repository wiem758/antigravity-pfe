"""Security dependencies used by the MCP API routers."""

from mcp_server.middleware.auth import verify_api_key

__all__ = ["verify_api_key"]
