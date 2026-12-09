"""Pydantic request and response schemas with strict validation."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


VALID_CATEGORIES = [
    "Road damage",
    "Drainage",
    "Waterlogging",
    "Waste",
    "Streetlight",
    "Water supply",
    "Other",
]


class AuthLoginIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class AuthTokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    username: str
    role: str
    scope: str = "live"


class ReportCreateResponse(BaseModel):
    tracking_id: str
    report_id: int
    incident_code: str
    incident_id: int
    correlation_outcome: str
    predicted_category: str
    classification_confidence: float
    is_low_confidence: bool
    department: str
    priority_score: float
    severity_level: str
    status: str
    message: str


class ReportOut(BaseModel):
    id: int
    tracking_id: str
    incident_id: Optional[int]
    description: str
    citizen_category: Optional[str]
    predicted_category: str
    classification_confidence: float
    is_low_confidence: bool
    classification_details: Dict[str, Any]
    location_label: str
    latitude: float
    longitude: float
    image_path: Optional[str]
    correlation_outcome: str
    is_demo_data: bool
    demo_disclaimer: Optional[str]
    submitted_at: datetime

    model_config = {"from_attributes": True}


class TaskOut(BaseModel):
    id: int
    incident_id: int
    title: str
    description: str
    assigned_department: str
    status: str
    requires_approval: bool
    plan_version: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalOut(BaseModel):
    id: int
    incident_id: int
    incident_code: Optional[str] = None
    incident_title: Optional[str] = None
    plan_version: int
    proposed_action: str
    action_details: Dict[str, Any]
    risk_level: str
    status: str
    reviewer_notes: Optional[str]
    created_at: datetime
    reviewed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ApprovalDecisionIn(BaseModel):
    decision: Literal["APPROVED", "REJECTED"]
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, v: Optional[str]) -> Optional[str]:
        return v.strip() if v else None


class RelationshipOut(BaseModel):
    id: int
    source_report_id: int
    target_report_id: int
    incident_id: Optional[int]
    relationship_type: str
    combined_score: float
    semantic_score: float
    geographic_score: float
    temporal_score: float
    distance_meters: float
    time_delta_hours: float
    category_match: bool
    explanation: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AgentActionOut(BaseModel):
    id: int
    incident_id: Optional[int]
    report_id: Optional[int]
    phase: str
    action_name: str
    summary: str
    payload: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class IncidentOut(BaseModel):
    id: int
    incident_code: str
    title: str
    summary: str
    category: str
    department: str
    status: str
    severity_level: str
    priority_score: float
    priority_breakdown: Dict[str, Any]
    decision_explanation: str
    centroid_lat: float
    centroid_lng: float
    area_name: str
    report_count: int
    plan_version: int
    response_plan: Dict[str, Any]
    plan_history: List[Dict[str, Any]]
    is_demo_data: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class IncidentDetailOut(IncidentOut):
    reports: List[ReportOut] = []
    tasks: List[TaskOut] = []
    approvals: List[ApprovalOut] = []
    relationships: List[RelationshipOut] = []
    agent_actions: List[AgentActionOut] = []


class PublicPlanStepOut(BaseModel):
    step: int
    title: str


class PublicTrackOut(BaseModel):
    """Minimal citizen-facing tracking response without internal agent logs or raw coordinates."""

    tracking_id: str
    status: str
    category: str
    location_area: str
    submitted_at: datetime
    incident_code: Optional[str] = None
    department: Optional[str] = None
    severity_level: Optional[str] = None
    plan_version: Optional[int] = None
    plan_steps: List[PublicPlanStepOut] = []
    status_note: str


class PaginationMeta(BaseModel):
    page: int
    page_size: int
    total: int
    total_pages: int


class PaginatedIncidentsOut(BaseModel):
    items: List[IncidentOut]
    pagination: PaginationMeta


class PaginatedApprovalsOut(BaseModel):
    items: List[ApprovalOut]
    pagination: PaginationMeta


class PaginatedActivityOut(BaseModel):
    items: List[AgentActionOut]
    pagination: PaginationMeta


class AdminReportSummaryOut(BaseModel):
    id: int
    tracking_id: str
    description: str
    predicted_category: str
    classification_confidence: float
    location_label: str
    correlation_outcome: str
    submitted_at: datetime
    incident_id: Optional[int] = None
    incident_code: Optional[str] = None
    incident_title: Optional[str] = None
    severity_level: Optional[str] = None
    priority_score: Optional[float] = None
    department: Optional[str] = None
    incident_status: Optional[str] = None


class PaginatedReportsOut(BaseModel):
    items: List[AdminReportSummaryOut]
    pagination: PaginationMeta


class DashboardStatsOut(BaseModel):
    total_reports: int
    total_incidents: int
    open_incidents: int
    pending_approvals: int
    critical_incidents: int
    high_incidents: int
    average_priority: float
    category_breakdown: Dict[str, int]
    department_breakdown: Dict[str, int]
    status_breakdown: Dict[str, int]
    hotspots: List[Dict[str, Any]]


class InsightsOut(BaseModel):
    source: str  # "gemini" or "local_fallback"
    generated_at: datetime
    cached: bool
    situation_overview: str
    key_observations: List[str]
    suggested_focus_areas: List[str]
    notice: Optional[str] = None
