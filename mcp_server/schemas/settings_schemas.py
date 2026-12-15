from pydantic import BaseModel, Field
from typing import Optional


class BanqueFilter(BaseModel):
    search: Optional[str] = None
    page: int = Field(default=0, ge=0)
    page_size: int = Field(default=20, ge=1, le=100)


class CaisseFilter(BaseModel):
    search: Optional[str] = None
    page: int = Field(default=0, ge=0)
    page_size: int = Field(default=20, ge=1, le=100)


class CategorieDepenseFilter(BaseModel):
    search: Optional[str] = None
    page: int = Field(default=0, ge=0)
    page_size: int = Field(default=20, ge=1, le=100)


class SettingsResponse(BaseModel):
    success: bool = True
    message: Optional[str] = None
    data: list[dict] = []
    total: int = 0
    page: int = 0
    page_size: int = 20