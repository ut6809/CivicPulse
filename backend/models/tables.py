"""SQLAlchemy ORM models for the 7 required CivicPulse tables."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Admin users table (single provisioned demo admin account)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="admin", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    approvals: Mapped[List["Approval"]] = relationship("Approval", back_populates="reviewer")


class Incident(Base):
    """Consolidated civic incident formed from one or more citizen reports."""

    __tablename__ = "incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    department: Mapped[str] = mapped_column(String(96), nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(40), default="OPEN", nullable=False, index=True
    )  # OPEN, PENDING_APPROVAL, APPROVED, IN_PROGRESS, RESOLVED, REJECTED
    severity_level: Mapped[str] = mapped_column(
        String(24), default="MEDIUM", nullable=False, index=True
    )  # CRITICAL, HIGH, MEDIUM, LOW
    priority_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False, index=True)
    priority_breakdown: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    decision_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    centroid_lng: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    area_name: Mapped[str] = mapped_column(String(120), default="Bhilai", nullable=False)
    report_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    response_plan: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    plan_history: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    reports: Mapped[List["Report"]] = relationship(
        "Report", back_populates="incident", cascade="all, delete-orphan"
    )
    tasks: Mapped[List["Task"]] = relationship(
        "Task", back_populates="incident", cascade="all, delete-orphan"
    )
    approvals: Mapped[List["Approval"]] = relationship(
        "Approval", back_populates="incident", cascade="all, delete-orphan"
    )
    agent_actions: Mapped[List["AgentAction"]] = relationship(
        "AgentAction", back_populates="incident", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_incidents_geo", "centroid_lat", "centroid_lng"),
        Index("ix_incidents_cat_status", "category", "status"),
        Index("ix_incidents_status_updated", "status", "updated_at"),
        Index("ix_incidents_severity_priority", "severity_level", "priority_score"),
    )


class Report(Base):
    """Original preserved citizen complaint submission."""

    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tracking_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    incident_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True, index=True
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
    citizen_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    predicted_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    is_low_confidence: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    classification_details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    location_label: Mapped[str] = mapped_column(String(160), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    longitude: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    image_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    embedding_vector: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    embedding_model: Mapped[str] = mapped_column(String(120), default="all-MiniLM-L6-v2")
    correlation_outcome: Mapped[str] = mapped_column(
        String(32), default="NEW_INCIDENT", nullable=False
    )  # DUPLICATE_OF, RELATED_TO, NEW_INCIDENT
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    demo_disclaimer: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    incident: Mapped[Optional["Incident"]] = relationship("Incident", back_populates="reports")
    agent_actions: Mapped[List["AgentAction"]] = relationship(
        "AgentAction", back_populates="report"
    )

    __table_args__ = (
        Index("ix_reports_geo", "latitude", "longitude"),
        Index("ix_reports_cat_submitted", "predicted_category", "submitted_at"),
        Index("ix_reports_incident_submitted", "incident_id", "submitted_at"),
    )


class Relationship(Base):
    """Directed/undirected correlation edge between two citizen reports (NetworkX persisted)."""

    __tablename__ = "relationships"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_report_id: Mapped[int] = mapped_column(
        ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    relationship_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # DUPLICATE_OF, RELATED_TO
    combined_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    geographic_score: Mapped[float] = mapped_column(Float, nullable=False)
    temporal_score: Mapped[float] = mapped_column(Float, nullable=False)
    distance_meters: Mapped[float] = mapped_column(Float, nullable=False)
    time_delta_hours: Mapped[float] = mapped_column(Float, nullable=False)
    category_match: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Task(Base):
    """Internal operational tasks generated by the autonomous agent."""

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_department: Mapped[str] = mapped_column(String(96), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="PROPOSED", nullable=False, index=True
    )  # PROPOSED, APPROVED, READY, CANCELLED, COMPLETED
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    incident: Mapped["Incident"] = relationship("Incident", back_populates="tasks")


class Approval(Base):
    """Admin approval requests for consequential autonomous response plans."""

    __tablename__ = "approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[int] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    proposed_action: Mapped[str] = mapped_column(String(240), nullable=False)
    action_details: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="PENDING", nullable=False, index=True
    )  # PENDING, APPROVED, REJECTED, SUPERSEDED
    reviewer_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    incident: Mapped["Incident"] = relationship("Incident", back_populates="approvals")
    reviewer: Mapped[Optional["User"]] = relationship("User", back_populates="approvals")

    __table_args__ = (Index("ix_approvals_status_created", "status", "created_at"),)


class AgentAction(Base):
    """Immutable audit trail of OBSERVE -> ANALYZE -> REASON -> PLAN -> VALIDATE -> ACT -> ADAPT."""

    __tablename__ = "agent_actions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    report_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("reports.id", ondelete="SET NULL"), nullable=True, index=True
    )
    phase: Mapped[str] = mapped_column(
        String(24), nullable=False, index=True
    )  # OBSERVE, ANALYZE, REASON, PLAN, VALIDATE, ACT, ADAPT
    action_name: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

    incident: Mapped[Optional["Incident"]] = relationship(
        "Incident", back_populates="agent_actions"
    )
    report: Mapped[Optional["Report"]] = relationship("Report", back_populates="agent_actions")

    __table_args__ = (Index("ix_agent_actions_phase_created", "phase", "created_at"),)
