from pydantic import BaseModel, ConfigDict, Field
from typing import Optional
from datetime import datetime


class SiteBase(BaseModel):
    name: str = Field(..., json_schema_extra={"example": "North Campus Network"})
    code: str = Field(..., max_length=16, json_schema_extra={"example": "NCN"})
    location: Optional[str] = None
    uplink_provider: Optional[str] = None
    uplink_mbps: Optional[int] = None
    default_lat: Optional[float] = None
    default_lon: Optional[float] = None
    mikrotik_host: Optional[str] = None
    mikrotik_port: Optional[int] = 8728
    mikrotik_user: Optional[str] = None
    notes: Optional[str] = None


class SiteCreate(SiteBase):
    mikrotik_password: Optional[str] = None


class SiteUpdate(BaseModel):
    name: Optional[str] = None
    code: Optional[str] = None
    location: Optional[str] = None
    uplink_provider: Optional[str] = None
    uplink_mbps: Optional[int] = None
    default_lat: Optional[float] = None
    default_lon: Optional[float] = None
    mikrotik_host: Optional[str] = None
    mikrotik_port: Optional[int] = None
    mikrotik_user: Optional[str] = None
    mikrotik_password: Optional[str] = None
    notes: Optional[str] = None


class SiteOut(SiteBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    router_count: int = 0
    online_count: int = 0
    has_mikrotik_creds: bool = False
    has_agent_token: bool = False
    created_at: Optional[datetime] = None
