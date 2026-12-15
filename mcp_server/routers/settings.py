from fastapi import APIRouter, Security

from mcp_server.security import verify_api_key
from mcp_server.services.settings_service import SettingsService


router = APIRouter(
    prefix="/settings",
    tags=["Settings"],
    dependencies=[
        Security(verify_api_key)
    ]
)


service = SettingsService()


@router.get("/banques")
async def list_banques(
    search: str | None = None,
    page: int = 0,
    page_size: int = 20
):

    result = await service.list_banques(
        search=search,
        page=page,
        page_size=page_size
    )

    return result.to_dict()


@router.get("/caisses")
async def list_caisses(
    search: str | None = None,
    page: int = 0,
    page_size: int = 20
):

    result = await service.list_caisses(
        search=search,
        page=page,
        page_size=page_size
    )

    return result.to_dict()


@router.get("/categories-depenses")
async def list_categories(
    search: str | None = None,
    page: int = 0,
    page_size: int = 20
):

    result = await service.list_categories(
        search=search,
        page=page,
        page_size=page_size
    )

    return result.to_dict()