"""Protected admin endpoints: dashboard, paginated lists, map hotspots, approvals, activity, insights."""

import math
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from backend.agent.orchestrator import get_autonomous_agent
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
    AgentActionOut,
    ApprovalDecisionIn,
    ApprovalOut,
    DashboardStatsOut,
    IncidentDetailOut,
    IncidentOut,
    InsightsOut,
    PaginatedActivityOut,
    PaginatedApprovalsOut,
    PaginatedIncidentsOut,
    PaginatedReportsOut,
    PaginationMeta,
)
from backend.services.auth_service import AuthContext, get_auth_context
from backend.services.geospatial_service import detect_hotspots_dbscan
from backend.services.insights_service import get_insights_service


router = APIRouter(prefix="/api/admin", tags=["admin"])


def _compute_hotspots_from_rows(rows):
    points = [
        {
            "id": row.id,
            "lat": row.centroid_lat,
            "lng": row.centroid_lng,
            "category": row.category,
            "priority_score": row.priority_score,
            "area_name": row.area_name,
        }
        for row in rows
    ]
    return detect_hotspots_dbscan(points, eps_meters=450.0, min_samples=2)


def _paginate_query(query, page: int, page_size: int):
    total = query.count()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
    safe_page = min(page, total_pages)
    offset = (safe_page - 1) * page_size
    rows = query.offset(offset).limit(page_size).all()
    meta = PaginationMeta(
        page=safe_page,
        page_size=page_size,
        total=total,
        total_pages=total_pages,
    )
    return rows, meta


@router.get("/dashboard", response_model=DashboardStatsOut)
def get_dashboard_stats(ctx: AuthContext = Depends(get_auth_context)):
    """Aggregate real database statistics via SQL COUNT/AVG/GROUP BY queries."""
    db = ctx.db
    total_reports = int(db.query(func.count(Report.id)).scalar() or 0)
    total_incidents = int(db.query(func.count(Incident.id)).scalar() or 0)
    open_incidents = int(
        db.query(func.count(Incident.id))
        .filter(Incident.status != "RESOLVED")
        .scalar()
        or 0
    )
    pending_approvals = int(
        db.query(func.count(Approval.id))
        .filter(Approval.status == "PENDING")
        .scalar()
        or 0
    )
    avg_raw = db.query(func.avg(Incident.priority_score)).scalar()
    avg_priority = round(float(avg_raw), 1) if avg_raw is not None else 0.0

    cat_breakdown = {
        cat: int(cnt)
        for cat, cnt in db.query(Incident.category, func.count(Incident.id))
        .group_by(Incident.category)
        .all()
    }
    dept_breakdown = {
        dept: int(cnt)
        for dept, cnt in db.query(Incident.department, func.count(Incident.id))
        .group_by(Incident.department)
        .all()
    }
    status_breakdown = {
        st: int(cnt)
        for st, cnt in db.query(Incident.status, func.count(Incident.id))
        .group_by(Incident.status)
        .all()
    }
    sev_breakdown = {
        sev: int(cnt)
        for sev, cnt in db.query(Incident.severity_level, func.count(Incident.id))
        .group_by(Incident.severity_level)
        .all()
    }

    hotspot_rows = (
        db.query(
            Incident.id,
            Incident.centroid_lat,
            Incident.centroid_lng,
            Incident.category,
            Incident.priority_score,
            Incident.area_name,
        )
        .filter(Incident.status != "RESOLVED")
        .order_by(Incident.priority_score.desc(), Incident.id.desc())
        .limit(500)
        .all()
    )

    return DashboardStatsOut(
        total_reports=total_reports,
        total_incidents=total_incidents,
        open_incidents=open_incidents,
        pending_approvals=pending_approvals,
        critical_incidents=sev_breakdown.get("CRITICAL", 0),
        high_incidents=sev_breakdown.get("HIGH", 0),
        average_priority=avg_priority,
        category_breakdown=cat_breakdown,
        department_breakdown=dept_breakdown,
        status_breakdown=status_breakdown,
        hotspots=_compute_hotspots_from_rows(hotspot_rows),
    )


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

    rows, meta = _paginate_query(query, page, page_size)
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
    rows, meta = _paginate_query(query, page, page_size)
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
    incidents, meta = _paginate_query(inc_query, page, page_size)
    inc_ids = {i.id for i in incidents}

    reports = (
        db.query(Report).filter(Report.incident_id.in_(inc_ids)).all()
        if inc_ids
        else []
    )
    hotspots = _compute_hotspots_from_rows(incidents)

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


@router.get("/approvals", response_model=PaginatedApprovalsOut)
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    ctx: AuthContext = Depends(get_auth_context),
):
    """List paginated approval requests with associated incident context."""
    db = ctx.db
    query = db.query(Approval).options(joinedload(Approval.incident))
    if status_filter and status_filter != "ALL":
        query = query.filter(Approval.status == status_filter)
    query = query.order_by(Approval.created_at.desc(), Approval.id.desc())
    approvals, meta = _paginate_query(query, page, page_size)

    result: List[ApprovalOut] = []
    for ap in approvals:
        out = ApprovalOut.model_validate(ap)
        if ap.incident is not None:
            out.incident_code = ap.incident.incident_code
            out.incident_title = ap.incident.title
        result.append(out)
    return PaginatedApprovalsOut(items=result, pagination=meta)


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


@router.post("/approvals/{approval_id}/decision", response_model=ApprovalOut)
def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionIn,
    ctx: AuthContext = Depends(get_auth_context),
):
    """Approve or reject a pending consequential response plan within the active DB scope."""
    db = ctx.db
    approval = db.query(Approval).filter(Approval.id == approval_id).first()
    if not approval:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approval request not found.",
        )
    if approval.status != "PENDING":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request is already '{approval.status}' and cannot be modified.",
        )

    agent = get_autonomous_agent()
    with transaction_scope(db):
        updated = agent.process_approval_decision(
            db=db,
            approval=approval,
            decision=payload.decision,
            notes=payload.notes,
            reviewer=ctx.user,
        )
    db.refresh(updated)
    out = ApprovalOut.model_validate(updated)
    if updated.incident is not None:
        out.incident_code = updated.incident.incident_code
        out.incident_title = updated.incident.title
    return out


@router.get("/activity", response_model=PaginatedActivityOut)
def list_agent_activity(
    phase: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=200),
    ctx: AuthContext = Depends(get_auth_context),
):
    """Return paginated chronological agent reasoning and execution log."""
    db = ctx.db
    query = db.query(AgentAction)
    if phase and phase != "ALL":
        query = query.filter(AgentAction.phase == phase)
    query = query.order_by(AgentAction.created_at.desc(), AgentAction.id.desc())
    rows, meta = _paginate_query(query, page, page_size)
    return PaginatedActivityOut(
        items=[AgentActionOut.model_validate(r) for r in rows],
        pagination=meta,
    )


@router.post("/insights/generate", response_model=InsightsOut)
def generate_ai_insights(
    force_refresh: bool = Query(default=False),
    ctx: AuthContext = Depends(get_auth_context),
):
    """On-demand CivicPulse AI Insights (demo scope uses deterministic fallback to protect external quota)."""
    service = get_insights_service()
    if ctx.is_demo:
        summary = service._build_compact_summary(ctx.db)
        result = service._local_fallback_insights(
            summary,
            notice="Demo sandbox uses deterministic local analytics insights to protect live API quota.",
        )
        return InsightsOut(**result)

    result = service.generate_insights(db=ctx.db, force_refresh=force_refresh)
    return InsightsOut(**result)
