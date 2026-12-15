from mcp_server.clients.dwexo_client import dwexo_client
from mcp_server.schemas.common import ToolResult


class CompteBancaireService:

    async def list_comptes(
        self,
        filters
    ) -> ToolResult:

        params = {
            "page": filters.page,
            "pageSize": filters.page_size,
        }

        if filters.search:
            params["filter"] = filters.search

        try:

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
                error=f"Erreur DWEXO : {str(e)}",
            )


compte_bancaire_service = CompteBancaireService()