from sqlalchemy import Column, Integer, String, Float, Text, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.core.database import Base


class Site(Base):
    __tablename__ = "sites"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    code = Column(String(16), unique=True, nullable=False, index=True)
    location = Column(String(200), nullable=True)
    uplink_provider = Column(String(100), nullable=True)
    uplink_mbps = Column(Integer, nullable=True)
    default_lat = Column(Float, nullable=True)
    default_lon = Column(Float, nullable=True)

    # Optional MikroTik RouterOS API credentials per site
    mikrotik_host = Column(String(100), nullable=True)
    mikrotik_port = Column(Integer, nullable=True, default=8728)
    mikrotik_user = Column(String(64), nullable=True)
    mikrotik_password = Column(String(128), nullable=True)

    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    routers = relationship("Router", back_populates="site", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Site {self.code} | {self.name}>"
