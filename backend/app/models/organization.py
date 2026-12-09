from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from app.core.database import Base


class PlanTier(str, enum.Enum):
    TRIAL = "TRIAL"
    STARTER = "STARTER"
    PRO = "PRO"
    ENTERPRISE = "ENTERPRISE"


class OrgStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"


PLAN_LIMITS = {
    PlanTier.TRIAL:      {"max_sites": 1,   "max_routers": 10},
    PlanTier.STARTER:    {"max_sites": 2,   "max_routers": 50},
    PlanTier.PRO:        {"max_sites": 10,  "max_routers": 250},
    PlanTier.ENTERPRISE: {"max_sites": 999, "max_routers": 10000},
}


class Organization(Base):
    __tablename__ = "organizations"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, index=True)
    slug = Column(String(64), unique=True, nullable=False, index=True)
    owner_email = Column(String(160), nullable=True, index=True)
    owner_phone = Column(String(40), nullable=True)

    plan = Column(SAEnum(PlanTier), default=PlanTier.TRIAL, nullable=False)
    status = Column(SAEnum(OrgStatus), default=OrgStatus.ACTIVE, nullable=False)
    max_sites = Column(Integer, default=1, nullable=False)
    max_routers = Column(Integer, default=10, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())

    users = relationship("User", back_populates="organization", cascade="all, delete-orphan")
    sites = relationship("Site", back_populates="organization", cascade="all, delete-orphan")
    payments = relationship("SubscriptionPayment", back_populates="organization", cascade="all, delete-orphan")


class SubscriptionPayment(Base):
    __tablename__ = "subscription_payments"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)
    organization = relationship("Organization", back_populates="payments")

    plan = Column(SAEnum(PlanTier), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    currency = Column(String(10), nullable=False, default="KES")
    payment_method = Column(String(40), nullable=False, default="M-Pesa")
    reference = Column(String(100), nullable=True)
    days_added = Column(Integer, nullable=False, default=30)
    recorded_by = Column(String(64), nullable=False, default="admin")
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

