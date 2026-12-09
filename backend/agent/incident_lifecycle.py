"""Persistence helpers for incident consolidation, creation, task/approval updates, and audit logs."""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.models.tables import (
    AgentAction,
    Approval,
    Incident,
    Relationship,
    Report,
    Task,
)
from backend.services.classification_service import map_department
from backend.services.incident_engine import (
    CorrelationCandidate,
    build_incident_relationship_graph,
)
from backend.services.priority_engine import calculate_priority


KNOWN_BHILAI_AREAS = [
    "Civic Centre",
    "Sector 6",
    "Supela",
    "Power House",
    "Nehru Nagar",
    "Risali",
    "Junwani",
]


def derive_area_name(location_label: str) -> str:
    """Resolve a canonical Bhilai area name from a location string."""
    lower = location_label.lower()
    for area in KNOWN_BHILAI_AREAS:
        if area.lower() in lower:
            return area
    return location_label.split(",")[0].strip()[:80] or "Bhilai"


def generate_incident_code(db: Session) -> str:
    """Generate the next sequential unique incident code."""
    max_id = int(db.query(func.max(Incident.id)).scalar() or 0)
    seq = max_id + 1
    code = f"INC-{1000 + seq}"
    while db.query(Incident.id).filter(Incident.incident_code == code).first() is not None:
        seq += 1
        code = f"INC-{1000 + seq}"
    return code


def record_agent_action(
    db: Session,
    *,
    phase: str,
    action_name: str,
    summary: str,
    payload: Dict[str, Any],
    incident_id: Optional[int] = None,
    report_id: Optional[int] = None,
) -> AgentAction:
    """Persist an immutable autonomous agent audit event."""
    action = AgentAction(
        incident_id=incident_id,
        report_id=report_id,
        phase=phase,
        action_name=action_name,
        summary=summary,
        payload=payload,
    )
    db.add(action)
    return action


def consolidate_existing_incident(
    db: Session,
    report: Report,
    best_match: CorrelationCandidate,
) -> Tuple[Incident, Dict[str, Any], str]:
    """Attach a correlated report to an existing incident and recalculate centroid & priority."""
    incident = best_match.incident
    previous_snapshot = {
        "plan_version": incident.plan_version,
        "priority_score": incident.priority_score,
        "severity_level": incident.severity_level,
        "report_count": incident.report_count,
        "response_plan": incident.response_plan,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }
    report.incident_id = incident.id
    db.flush()

    db.add(
        Relationship(
            source_report_id=report.id,
            target_report_id=best_match.target_report.id,
            incident_id=incident.id,
            relationship_type=best_match.relationship_type,
            combined_score=best_match.combined_score,
            semantic_score=best_match.semantic_score,
            geographic_score=best_match.geographic_score,
            temporal_score=best_match.temporal_score,
            distance_meters=best_match.distance_meters,
            time_delta_hours=best_match.time_delta_hours,
            category_match=best_match.category_match,
            explanation=best_match.explanation,
        )
    )
    db.flush()

    incident_reports = db.query(Report).filter(Report.incident_id == incident.id).all()
    incident_rels = (
        db.query(Relationship).filter(Relationship.incident_id == incident.id).all()
    )
    graph_stats = build_incident_relationship_graph(incident_reports, incident_rels)

    incident.centroid_lat = round(
        sum(r.latitude for r in incident_reports) / len(incident_reports), 6
    )
    incident.centroid_lng = round(
        sum(r.longitude for r in incident_reports) / len(incident_reports), 6
    )
    incident.report_count = len(incident_reports)

    avg_conf = sum(r.classification_confidence for r in incident_reports) / len(
        incident_reports
    )
    priority_breakdown = calculate_priority(
        category=incident.category,
        descriptions=[r.description for r in incident_reports],
        location_labels=[r.location_label for r in incident_reports],
        has_images=[bool(r.image_path) for r in incident_reports],
        avg_classification_confidence=avg_conf,
    )
    priority_breakdown["relationship_graph"] = graph_stats

    incident.priority_score = priority_breakdown["total_score"]
    incident.severity_level = priority_breakdown["severity_level"]
    incident.priority_breakdown = priority_breakdown
    incident.updated_at = datetime.now(timezone.utc)
    incident.summary = (
        f"Consolidated {incident.category} incident in {incident.area_name} across "
        f"{incident.report_count} citizen report(s). Latest report: {report.description[:140]}"
    )
    incident.decision_explanation = (
        f"{best_match.explanation} NetworkX graph: {graph_stats['node_count']} nodes, "
        f"{graph_stats['edge_count']} edges. Priority recalculated to {incident.priority_score}/100 ({incident.severity_level})."
    )
    reason_summary = (
        f"Consolidated {report.tracking_id} into {incident.incident_code} via {best_match.relationship_type} "
        f"(S={best_match.combined_score:.2f}); priority updated {previous_snapshot['priority_score']} -> {incident.priority_score}."
    )
    return incident, previous_snapshot, reason_summary


def create_new_incident(
    db: Session,
    report: Report,
    is_demo_data: bool,
) -> Tuple[Incident, str]:
    """Create a new consolidated incident from an uncorrelated citizen report."""
    area_name = derive_area_name(report.location_label)
    department = map_department(report.predicted_category)
    priority_breakdown = calculate_priority(
        category=report.predicted_category,
        descriptions=[report.description],
        location_labels=[report.location_label],
        has_images=[bool(report.image_path)],
        avg_classification_confidence=report.classification_confidence,
    )
    priority_breakdown["relationship_graph"] = {
        "node_count": 1,
        "edge_count": 0,
        "connected_components": 1,
        "average_edge_score": 1.0,
        "hub_report_id": report.id,
    }

    incident = Incident(
        incident_code=generate_incident_code(db),
        title=f"{report.predicted_category} — {area_name}",
        summary=report.description[:280],
        category=report.predicted_category,
        department=department,
        status="PENDING_APPROVAL",
        severity_level=priority_breakdown["severity_level"],
        priority_score=priority_breakdown["total_score"],
        priority_breakdown=priority_breakdown,
        decision_explanation=(
            f"Created new incident from {report.tracking_id}: classified as '{report.predicted_category}' "
            f"(conf={report.classification_confidence:.2f}), mapped to '{department}', "
            f"scored {priority_breakdown['total_score']}/100 ({priority_breakdown['severity_level']})."
        ),
        centroid_lat=report.latitude,
        centroid_lng=report.longitude,
        area_name=area_name,
        report_count=1,
        plan_version=1,
        response_plan={},
        plan_history=[],
        is_demo_data=is_demo_data,
    )
    db.add(incident)
    db.flush()
    report.incident_id = incident.id
    reason_summary = (
        f"Created new incident {incident.incident_code} in {area_name}; "
        f"assigned to {department} with priority {incident.priority_score}/100 ({incident.severity_level})."
    )
    return incident, reason_summary


def supersede_pending_work(db: Session, incident: Incident) -> None:
    """Mark stale pending approvals and proposed tasks as superseded/cancelled on replan."""
    stale_approvals = (
        db.query(Approval)
        .filter(Approval.incident_id == incident.id, Approval.status == "PENDING")
        .all()
    )
    for ap in stale_approvals:
        ap.status = "SUPERSEDED"
        ap.reviewer_notes = f"Superseded by adaptive replan v{incident.plan_version}."

    stale_tasks = (
        db.query(Task)
        .filter(Task.incident_id == incident.id, Task.status == "PROPOSED")
        .all()
    )
    for task in stale_tasks:
        task.status = "CANCELLED"


def create_plan_tasks_and_approval(
    db: Session, incident: Incident, plan: Dict[str, Any]
) -> List[str]:
    """Create internal tasks and queue a pending approval for the active plan version."""
    created_tasks: List[str] = []
    for step in plan["actions"]:
        db.add(
            Task(
                incident_id=incident.id,
                title=step["title"],
                description=step["detail"],
                assigned_department=incident.department,
                status="PROPOSED" if step["requires_approval"] else "READY",
                requires_approval=bool(step["requires_approval"]),
                plan_version=incident.plan_version,
            )
        )
        created_tasks.append(step["title"])

    db.add(
        Approval(
            incident_id=incident.id,
            plan_version=incident.plan_version,
            proposed_action=(
                f"Authorize {incident.department} response plan v{incident.plan_version} "
                f"for {incident.incident_code} ({incident.area_name})"
            ),
            action_details={
                "department": incident.department,
                "target_sla_hours": plan["target_sla_hours"],
                "steps": [s["title"] for s in plan["actions"] if s["requires_approval"]],
                "priority_score": incident.priority_score,
            },
            risk_level=incident.severity_level,
            status="PENDING",
        )
    )
    incident.status = "PENDING_APPROVAL"
    return created_tasks
