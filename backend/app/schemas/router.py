from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, Dict
from datetime import datetime
from enum import Enum


class RouterStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class RouterBase(BaseModel):
    site_id: int
    tag_id: str = Field(..., json_schema_extra={"example": "SITE-001"})
    router_name: str = Field(..., json_schema_extra={"example": "BlockA-3F-02"})
    bssid_2ghz: Optional[str] = None
    bssid_5ghz: Optional[str] = None
    management_ip: Optional[str] = None
    building: Optional[str] = None
    floor_or_pole: Optional[str] = None
    mount_location: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    location_notes: Optional[str] = None
    power_source: str = "Unknown"
    power_chain_order: Optional[int] = None
    upstream_router_id: Optional[int] = None
    hardware_model: Optional[str] = None
    ssid: Optional[str] = None
    purchase_cost: Optional[float] = None
    installed_at: Optional[str] = None
    notes: Optional[str] = None


class RouterCreate(RouterBase):
    pass


class RouterUpdate(BaseModel):
    """All fields optional for PATCH."""
    site_id: Optional[int] = None
    tag_id: Optional[str] = None
    router_name: Optional[str] = None
    bssid_2ghz: Optional[str] = None
    bssid_5ghz: Optional[str] = None
    management_ip: Optional[str] = None
    building: Optional[str] = None
    floor_or_pole: Optional[str] = None
    mount_location: Optional[str] = None
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    location_notes: Optional[str] = None
    power_source: Optional[str] = None
    power_chain_order: Optional[int] = None
    upstream_router_id: Optional[int] = None
    hardware_model: Optional[str] = None
    ssid: Optional[str] = None
    purchase_cost: Optional[float] = None
    installed_at: Optional[str] = None
    notes: Optional[str] = None


class RouterOut(RouterBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    site_name: Optional[str] = None
    site_code: Optional[str] = None
    photo_url: Optional[str] = None
    status: RouterStatus = RouterStatus.UNKNOWN
    last_seen_online: Optional[datetime] = None
    last_ping_at: Optional[datetime] = None
    uptime_pct_30d: Optional[float] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    upstream_router_name: Optional[str] = None
    downstream_count: Optional[int] = 0

class UptimeEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    router_id: int
    status: RouterStatus
    recorded_at: datetime
    response_ms: Optional[float] = None

class StatsOut(BaseModel):
    total: int
    online: int
    offline: int
    unknown: int
    coverage_pct: float
    power_breakdown: Dict[str, int]
