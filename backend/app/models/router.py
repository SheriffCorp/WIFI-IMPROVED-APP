from sqlalchemy import (
    Column, Integer, String, Float,
    DateTime, ForeignKey, Text, Enum as SAEnum, UniqueConstraint
)
from sqlalchemy.orm import backref, relationship
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class RouterStatus(str, enum.Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class Router(Base):
    __tablename__ = "routers"
    __table_args__ = (
        UniqueConstraint("site_id", "tag_id", name="uq_site_tag"),
        UniqueConstraint("site_id", "router_name", name="uq_site_router_name"),
    )

    id = Column(Integer, primary_key=True, index=True)
    site_id = Column(Integer, ForeignKey("sites.id"), nullable=False, index=True)
    site = relationship("Site", back_populates="routers")

    # --- Physical Identity ---
    tag_id = Column(String(32), nullable=False, index=True)
    router_name = Column(String(100), nullable=False, index=True)

    # --- Radio / Network ---
    bssid_2ghz = Column(String(17), nullable=True, index=True)
    bssid_5ghz = Column(String(17), nullable=True)
    management_ip = Column(String(15), nullable=True, index=True)

    # --- Physical Location ---
    building = Column(String(100), nullable=True)
    floor_or_pole = Column(String(50), nullable=True)
    mount_location = Column(String(100), nullable=True)
    gps_lat = Column(Float, nullable=True)
    gps_lon = Column(Float, nullable=True)
    location_notes = Column(Text, nullable=True)

    # --- Power Chain (site-agnostic label) ---
    power_source = Column(String(50), nullable=False, default="Unknown")
    power_chain_order = Column(Integer, nullable=True)

    # --- Data / Topology Chain ---
    upstream_router_id = Column(Integer, ForeignKey("routers.id", ondelete="SET NULL"), nullable=True)
    upstream_router = relationship("Router", remote_side=[id], backref="downstream_routers")

    # --- Hardware & Valuation ---
    hardware_model = Column(String(100), nullable=True)
    ssid = Column(String(100), nullable=True)
    photo_url = Column(String(255), nullable=True)
    purchase_cost = Column(Float, nullable=True)
    installed_at = Column(String(20), nullable=True)

    # --- Live Status ---
    status = Column(SAEnum(RouterStatus), default=RouterStatus.UNKNOWN)
    last_seen_online = Column(DateTime(timezone=True), nullable=True)
    last_ping_at = Column(DateTime(timezone=True), nullable=True)
    uptime_pct_30d = Column(Float, nullable=True)

    # --- Meta ---
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    def __repr__(self):
        return f"<Router {self.tag_id} | {self.router_name}>"


class UptimeEvent(Base):
    """Log of every status-change event (online ↔ offline)."""
    __tablename__ = "uptime_events"

    id = Column(Integer, primary_key=True, index=True)
    router_id = Column(Integer, ForeignKey("routers.id", ondelete="CASCADE"), nullable=False, index=True)
    router = relationship("Router", backref=backref("uptime_events", cascade="all, delete-orphan"))
    status = Column(SAEnum(RouterStatus), nullable=False)
    recorded_at = Column(DateTime(timezone=True), server_default=func.now())
    response_ms = Column(Float, nullable=True)
