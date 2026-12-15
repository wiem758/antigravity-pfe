import os
import httpx
from typing import Any


class DwexoClient:

    def __init__(self):
        self.base_url = os.getenv(
            "DWEXO_API_URL",
            ""
        ).rstrip("/")

        self.token = os.getenv(
            "DWEXO_API_KEY",
            ""
        )

        self.timeout = 30.0

    # =========================================================
    # HEADERS
    # =========================================================

    def _headers(self, has_files: bool = False) -> dict:

        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }

        # Avec multipart/form-data, httpx doit créer
        # automatiquement le Content-Type
        if not has_files:
            headers["Content-Type"] = "application/json"

        return headers

    # =========================================================
    # VERIFICATION
    # =========================================================

    def is_configured(self) -> bool:

        return bool(
            self.base_url
            and self.token
        )

    # =========================================================
    # REQUEST
    # =========================================================

    async def request(
        self,
        method: str,
        endpoint: str,
        json_data: dict | None = None,
        params: dict | None = None,
        files: Any = None,
    ):

        if not self.is_configured():

            raise RuntimeError(
                "DWEXO_API_URL et DWEXO_API_KEY "
                "doivent être configurés."
            )

        url = (
            f"{self.base_url}/"
            f"{endpoint.lstrip('/')}"
        )

        headers = self._headers(
            has_files=files is not None
        )

        async with httpx.AsyncClient(
            timeout=self.timeout
        ) as client:

            response = await client.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=json_data,
                files=files,
            )

        try:
            data = response.json()

        except Exception:
            data = response.text

        return response, data

    # =========================================================
    # GET
    # =========================================================

    async def get(
        self,
        endpoint: str,
        params: dict | None = None,
    ):

        return await self.request(
            method="GET",
            endpoint=endpoint,
            params=params,
        )

    # =========================================================
    # POST
    # =========================================================

    async def post(
        self,
        endpoint: str,
        json_data: dict | None = None,
        params: dict | None = None,
        files: Any = None,
    ):

        return await self.request(
            method="POST",
            endpoint=endpoint,
            json_data=json_data,
            params=params,
            files=files,
        )

    # =========================================================
    # PUT
    # =========================================================

    async def put(
        self,
        endpoint: str,
        json_data: dict | None = None,
        params: dict | None = None,
    ):

        return await self.request(
            method="PUT",
            endpoint=endpoint,
            json_data=json_data,
            params=params,
        )

    # =========================================================
    # PATCH
    # =========================================================

    async def patch(
        self,
        endpoint: str,
        json_data: dict | None = None,
        params: dict | None = None,
    ):

        return await self.request(
            method="PATCH",
            endpoint=endpoint,
            json_data=json_data,
            params=params,
        )

    # =========================================================
    # DELETE
    # =========================================================

    async def delete(
        self,
        endpoint: str,
        params: dict | None = None,
    ):

        return await self.request(
            method="DELETE",
            endpoint=endpoint,
            params=params,
        )


# =============================================================
# INSTANCE UNIQUE
# =============================================================

dwexo_client = DwexoClient()