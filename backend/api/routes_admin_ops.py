"""Admin endpoints for dashboard aggregations, approvals, agent activity, and AI insights."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import joinedload

from backend.agent.orchestrator import get_autonomous_agent
from backend.api.admin_helpers import compute_hotspots_from_rows, paginate_query
from backend.database import transaction_scope
from backend.models.tables import AgentAction, Approval, Incident, Report
from backend.schemas.api_schemas import (
    AgentActionOut,
    ApprovalDecisionIn,
    ApprovalOut,
    DashboardStatsOut,
    InsightsOut,
    PaginatedActivityOut,
    PaginatedApprovalsOut,
)
from backend.services.auth_service import AuthContext, get_auth_context
from backend.services.insights_service import get_insights_service


router = APIRouter()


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
        hotspots=compute_hotspots_from_rows(hotspot_rows),
    )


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
    approvals, meta = paginate_query(query, page, page_size)

    result: List[ApprovalOut] = []
    for ap in approvals:
        out = ApprovalOut.model_validate(ap)
        if ap.incident is not None:
            out.incident_code = ap.incident.incident_code
            out.incident_title = ap.incident.title
        result.append(out)
    return PaginatedApprovalsOut(items=result, pagination=meta)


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
    rows, meta = paginate_query(query, page, page_size)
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
