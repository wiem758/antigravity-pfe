from mcp_server.schemas.common import ToolResult
from mcp_server.clients.dwexo_client import dwexo_client


class SettingsService:

    # =========================================================
    # BANQUES
    # =========================================================

    async def list_banques(
        self,
        search: str | None = None,
        page: int = 0,
        page_size: int = 20,
    ) -> ToolResult:

        try:

            params = {
                "page": page,
                "pageSize": page_size,
            }

            if search:
                params["filter"] = search

            response, data = await dwexo_client.request(
                method="GET",
                endpoint="/bank-account/all",
                params=params,
            )

            if 200 <= response.status_code < 300:

                return ToolResult(
                    success=True,
                    data=data,
                    total=(
                        len(data)
                        if isinstance(data, list)
                        else 1
                    ),
                )

            return ToolResult(
                success=False,
                error=(
                    f"DWEXO API ({response.status_code}): "
                    f"{data}"
                ),
            )

        except Exception as e:

            return ToolResult(
                success=False,
                error=(
                    f"Erreur de communication avec DWEXO : "
                    f"{str(e)}"
                ),
            )

    # =========================================================
    # CAISSES
    # =========================================================

    async def list_caisses(
        self,
        search: str | None = None,
        page: int = 0,
        page_size: int = 20,
    ) -> ToolResult:

        try:

            params = {
                "page": page,
                "pageSize": page_size,
            }

            if search:
                params["filter"] = search

            response, data = await dwexo_client.request(
                method="GET",

                # Correction : /funds/all
                endpoint="/funds/all",

                params=params,
            )

            if 200 <= response.status_code < 300:

                return ToolResult(
                    success=True,
                    data=data,
                    total=(
                        len(data)
                        if isinstance(data, list)
                        else 1
                    ),
                )

            return ToolResult(
                success=False,
                error=(
                    f"DWEXO API ({response.status_code}): "
                    f"{data}"
                ),
            )

        except Exception as e:

            return ToolResult(
                success=False,
                error=(
                    f"Erreur de communication avec DWEXO : "
                    f"{str(e)}"
                ),
            )

    # =========================================================
    # CATEGORIES DEPENSE
    # =========================================================

    async def list_categories(
        self,
        search: str | None = None,
        page: int = 0,
        page_size: int = 20,
    ) -> ToolResult:

        try:

            params = {
                "page": page,
                "pageSize": page_size,
            }

            if search:
                params["filter"] = search

            response, data = await dwexo_client.request(
                method="GET",
                endpoint="/expense-categories/all",
                params=params,
            )

            if 200 <= response.status_code < 300:

                return ToolResult(
                    success=True,
                    data=data,
                    total=(
                        len(data)
                        if isinstance(data, list)
                        else 1
                    ),
                )

            return ToolResult(
                success=False,
                error=(
                    f"DWEXO API ({response.status_code}): "
                    f"{data}"
                ),
            )

        except Exception as e:

            return ToolResult(
                success=False,
                error=(
                    f"Erreur de communication avec DWEXO : "
                    f"{str(e)}"
                ),
            )


# =========================================================
# INSTANCE GLOBALE
# =========================================================

settings_service = SettingsService()