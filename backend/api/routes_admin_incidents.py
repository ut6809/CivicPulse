"""Admin endpoints for incidents, citizen reports, geospatial map, and dispatch simulation."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import joinedload

from backend.agent.orchestrator import get_autonomous_agent
from backend.api.admin_helpers import compute_hotspots_from_rows, paginate_query
from backend.database import transaction_scope
from backend.models.tables import (
    AgentAction,
    Approval,
    Incident,
    Relationship,
    Report,
    Task,
)
from backend.schemas.api_schemas import (
    AdminReportSummaryOut,
    IncidentDetailOut,
    IncidentOut,
    PaginatedIncidentsOut,
    PaginatedReportsOut,
)
from backend.services.auth_service import AuthContext, get_auth_context


router = APIRouter()


@router.get("/incidents", response_model=PaginatedIncidentsOut)
def list_incidents(
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    sort_by: str = Query(default="recent"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
):
    """List paginated consolidated incidents with category, severity, status filters, and sort."""
    db = ctx.db
    query = db.query(Incident)
    if category and category != "ALL":
        query = query.filter(Incident.category == category)
    if severity and severity != "ALL":
        query = query.filter(Incident.severity_level == severity)
    if status_filter and status_filter != "ALL":
        query = query.filter(Incident.status == status_filter)
    if sort_by == "priority":
        query = query.order_by(Incident.priority_score.desc(), Incident.updated_at.desc())
    else:
        query = query.order_by(Incident.updated_at.desc(), Incident.id.desc())

    rows, meta = paginate_query(query, page, page_size)
    return PaginatedIncidentsOut(
        items=[IncidentOut.model_validate(r) for r in rows],
        pagination=meta,
    )


@router.get("/reports", response_model=PaginatedReportsOut)
def list_recent_reports(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
):
    """List paginated citizen submissions newest-first with linked incident summary."""
    db = ctx.db
    query = (
        db.query(Report)
        .options(joinedload(Report.incident))
        .order_by(Report.submitted_at.desc(), Report.id.desc())
    )
    rows, meta = paginate_query(query, page, page_size)
    items = []
    for rep in rows:
        inc = rep.incident
        items.append(
            AdminReportSummaryOut(
                id=rep.id,
                tracking_id=rep.tracking_id,
                description=rep.description,
                predicted_category=rep.predicted_category,
                classification_confidence=rep.classification_confidence,
                location_label=rep.location_label,
                correlation_outcome=rep.correlation_outcome,
                submitted_at=rep.submitted_at,
                incident_id=inc.id if inc else None,
                incident_code=inc.incident_code if inc else None,
                incident_title=inc.title if inc else None,
                severity_level=inc.severity_level if inc else None,
                priority_score=inc.priority_score if inc else None,
                department=inc.department if inc else None,
                incident_status=inc.status if inc else None,
            )
        )
    return PaginatedReportsOut(items=items, pagination=meta)


@router.get("/incidents/{incident_id}", response_model=IncidentDetailOut)
def get_incident_detail(
    incident_id: int,
    ctx: AuthContext = Depends(get_auth_context),
):
    """Get full explainable incident detail including reports, relationships, tasks, approvals, and agent actions."""
    db = ctx.db
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found.",
        )

    reports = (
        db.query(Report)
        .filter(Report.incident_id == incident.id)
        .order_by(Report.submitted_at.asc())
        .all()
    )
    tasks = (
        db.query(Task)
        .filter(Task.incident_id == incident.id)
        .order_by(Task.plan_version.desc(), Task.id.asc())
        .all()
    )
    approvals = (
        db.query(Approval)
        .filter(Approval.incident_id == incident.id)
        .order_by(Approval.created_at.desc())
        .all()
    )
    relationships = (
        db.query(Relationship)
        .filter(Relationship.incident_id == incident.id)
        .order_by(Relationship.created_at.asc())
        .all()
    )
    actions = (
        db.query(AgentAction)
        .filter(AgentAction.incident_id == incident.id)
        .order_by(AgentAction.created_at.asc())
        .all()
    )

    return IncidentDetailOut(
        **IncidentOut.model_validate(incident).model_dump(),
        reports=reports,
        tasks=tasks,
        approvals=approvals,
        relationships=relationships,
        agent_actions=actions,
    )


@router.get("/map")
def get_map_data(
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    ctx: AuthContext = Depends(get_auth_context),
):
    """Return paginated geospatial incidents, linked reports, and DBSCAN hotspots."""
    db = ctx.db
    inc_query = db.query(Incident)
    if category and category != "ALL":
        inc_query = inc_query.filter(Incident.category == category)
    if severity and severity != "ALL":
        inc_query = inc_query.filter(Incident.severity_level == severity)
    if status_filter and status_filter != "ALL":
        inc_query = inc_query.filter(Incident.status == status_filter)

    inc_query = inc_query.order_by(Incident.priority_score.desc(), Incident.id.desc())
    incidents, meta = paginate_query(inc_query, page, page_size)
    inc_ids = {i.id for i in incidents}

    reports = (
        db.query(Report).filter(Report.incident_id.in_(inc_ids)).all()
        if inc_ids
        else []
    )
    hotspots = compute_hotspots_from_rows(incidents)

    return {
        "center": {"lat": 21.198, "lng": 81.345},
        "pagination": meta.model_dump(),
        "incidents": [
            {
                "id": i.id,
                "incident_code": i.incident_code,
                "title": i.title,
                "category": i.category,
                "department": i.department,
                "status": i.status,
                "severity_level": i.severity_level,
                "priority_score": i.priority_score,
                "centroid_lat": i.centroid_lat,
                "centroid_lng": i.centroid_lng,
                "area_name": i.area_name,
                "report_count": i.report_count,
                "is_demo_data": i.is_demo_data,
                "decision_explanation": i.decision_explanation,
            }
            for i in incidents
        ],
        "reports": [
            {
                "id": r.id,
                "tracking_id": r.tracking_id,
                "incident_id": r.incident_id,
                "predicted_category": r.predicted_category,
                "location_label": r.location_label,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "correlation_outcome": r.correlation_outcome,
                "description": r.description,
                "is_demo_data": r.is_demo_data,
            }
            for r in reports
        ],
        "hotspots": hotspots,
    }


@router.post("/incidents/{incident_id}/simulate-dispatch")
def simulate_incident_dispatch(
    incident_id: int,
    ctx: AuthContext = Depends(get_auth_context),
):
    """Simulate municipal crew dispatch in an isolated sandbox ONLY after human approval."""
    db = ctx.db
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Incident not found.",
        )

    agent = get_autonomous_agent()
    try:
        with transaction_scope(db):
            result = agent.simulate_municipal_dispatch(
                db=db,
                incident=incident,
                actor=ctx.user,
            )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    return result
