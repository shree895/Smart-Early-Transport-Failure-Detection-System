from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AssetCreate(BaseModel):
    asset_code: str = Field(min_length=1, max_length=100)
    asset_type: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=200)
    status: str = "active"
    criticality: int = Field(default=3, ge=1, le=5)
    description: str | None = None


class AssetRead(AssetCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime

