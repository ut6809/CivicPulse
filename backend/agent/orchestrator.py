"""Autonomous Civic Intelligence Agent Orchestrator.

Implements: OBSERVE -> ANALYZE -> REASON -> PLAN -> VALIDATE -> ACT -> ADAPT.
"""

from datetime import datetime, timezone
import secrets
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
    User,
)
from backend.services.classification_service import get_classifier, map_department
from backend.services.incident_engine import (
    CorrelationCandidate,
    build_incident_relationship_graph,
    evaluate_report_correlations,
)
from backend.services.priority_engine import calculate_priority
from backend.services.similarity_service import get_embedding_service


DEMO_DISCLAIMER = "SYNTHETIC DEMO DATA — NOT VERIFIED REAL COMPLAINTS"


def _generate_tracking_id() -> str:
    """Generate a cryptographically random 128-bit tracking identifier."""
    return f"CP-{secrets.token_hex(16).upper()}"


def _generate_incident_code(db: Session) -> str:
    max_id = int(db.query(func.max(Incident.id)).scalar() or 0)
    seq = max_id + 1
    code = f"INC-{1000 + seq}"
    while db.query(Incident.id).filter(Incident.incident_code == code).first() is not None:
        seq += 1
        code = f"INC-{1000 + seq}"
    return code


def _derive_area_name(location_label: str) -> str:
    known_areas = [
        "Civic Centre",
        "Sector 6",
        "Supela",
        "Power House",
        "Nehru Nagar",
        "Risali",
        "Junwani",
    ]
    lower = location_label.lower()
    for area in known_areas:
        if area.lower() in lower:
            return area
    return location_label.split(",")[0].strip()[:80] or "Bhilai"


def generate_rule_based_response_plan(
    category: str,
    department: str,
    severity_level: str,
    priority_score: float,
    area_name: str,
    report_count: int,
    plan_version: int,
) -> Dict[str, Any]:
    """Deterministic rule-based municipal response planner (never uses external LLMs)."""
    sla_hours = {
        "CRITICAL": 4,
        "HIGH": 12,
        "MEDIUM": 36,
        "LOW": 72,
    }.get(severity_level, 36)

    category_actions: Dict[str, List[Dict[str, Any]]] = {
        "Drainage": [
            {
                "step": 1,
                "title": "Proposed field drain inspection & silt assessment",
                "detail": f"Queue {department} engineering team to inspect blocked drain/manhole at {area_name} (proposal pending admin sign-off).",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed jetting / desilting equipment allocation",
                "detail": "Schedule suction/jetting unit and safety barricades around open or overflowing chambers.",
                "requires_approval": True,
            },
            {
                "step": 3,
                "title": "Post-clearance hygiene & flow verification check",
                "detail": "Document flow restoration and notify Sanitation for residual silt cleanup.",
                "requires_approval": False,
            },
        ],
        "Road damage": [
            {
                "step": 1,
                "title": "Proposed structural road damage survey & hazard barriering",
                "detail": f"Recommend {department} rapid safety assessment and temporary reflective cones at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed cold-mix / asphalt patching work order",
                "detail": "Prepare material estimate and traffic diversion plan before repair crew scheduling.",
                "requires_approval": True,
            },
            {
                "step": 3,
                "title": "Surface integrity verification",
                "detail": "Verify carriageway leveling and clear safety signage upon completion.",
                "requires_approval": False,
            },
        ],
        "Waterlogging": [
            {
                "step": 1,
                "title": "Proposed stormwater pumping & outlet check",
                "detail": f"Coordinate {department} to inspect nearby storm inlets and deploy portable dewatering pump at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed traffic advisory & pedestrian safety cordon",
                "detail": "Alert local traffic coordination cell if road depth impedes vehicles.",
                "requires_approval": True,
            },
        ],
        "Waste": [
            {
                "step": 1,
                "title": "Proposed targeted waste clearance & bin audit",
                "detail": f"Recommend {department} compactor route addition and container replacement check at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Sanitization & anti-dumping follow-up",
                "detail": "Apply disinfectant wash after clearance and verify regular pickup schedule.",
                "requires_approval": False,
            },
        ],
        "Streetlight": [
            {
                "step": 1,
                "title": "Proposed electrical circuit & pole safety inspection",
                "detail": f"Queue {department} technician inspection for feeder box, timer relay, or exposed wiring at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed luminaire / cable replacement",
                "detail": "Schedule bucket-van crew for lamp/ballast replacement after safety clearance.",
                "requires_approval": True,
            },
        ],
        "Water supply": [
            {
                "step": 1,
                "title": "Proposed pipeline isolation & pressure diagnostic",
                "detail": f"Recommend {department} valve inspection, leak isolation, and water quality sampling at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed contingency water tanker & pipe repair order",
                "detail": "Draft emergency repair scope and temporary potable water supply routing if pressure loss persists.",
                "requires_approval": True,
            },
        ],
    }

    steps = category_actions.get(
        category,
        [
            {
                "step": 1,
                "title": "Proposed civic officer site verification",
                "detail": f"Route {department} field inspector to assess reported civic issue at {area_name}.",
                "requires_approval": True,
            },
            {
                "step": 2,
                "title": "Proposed corrective work order drafting",
                "detail": "Confirm jurisdiction and issue follow-up action items after site verification.",
                "requires_approval": False,
            },
        ],
    )

    if severity_level in {"CRITICAL", "HIGH"}:
        escalation = (
            f"Escalated {severity_level} response (score {priority_score:.1f}/100, {report_count} report(s)): "
            f"target initial field verification within {sla_hours} hours pending admin authorization."
        )
    else:
        escalation = (
            f"Standard {severity_level} municipal queue (score {priority_score:.1f}/100): "
            f"target inspection within {sla_hours} hours pending admin authorization."
        )

    return {
        "plan_version": plan_version,
        "recommended_department": department,
        "severity_level": severity_level,
        "target_sla_hours": sla_hours,
        "escalation_summary": escalation,
        "authorization_note": "PROPOSED PLAN ONLY — Requires human admin approval before operational execution. No real crews have been dispatched.",
        "actions": steps,
    }


def _validate_response_plan(plan: Dict[str, Any], latitude: float, longitude: float) -> Dict[str, Any]:
    """Validate proposed actions against schema, coordinate sanity, and human-in-the-loop policy."""
    checks = {
        "valid_coordinates": -90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0,
        "has_department": bool(plan.get("recommended_department")),
        "has_steps": len(plan.get("actions", [])) > 0,
        "human_approval_enforced": any(a.get("requires_approval") for a in plan.get("actions", [])),
    }
    passed = all(checks.values())
    return {"passed": passed, "checks": checks}


class AutonomousAgent:
    """Single Python orchestrator coordinating ML classification, correlation, priority, planning, and adaptation."""

    def _observe_report(
        self,
        db: Session,
        description: str,
        location_label: str,
        latitude: float,
        longitude: float,
        citizen_category: Optional[str],
        image_path: Optional[str],
        ts: datetime,
        is_demo_data: bool,
    ) -> Tuple[Report, AgentAction]:
        tracking_id = _generate_tracking_id()
        report = Report(
            tracking_id=tracking_id,
            description=description.strip(),
            citizen_category=citizen_category,
            predicted_category="Other",
            classification_confidence=0.0,
            is_low_confidence=False,
            classification_details={},
            location_label=location_label.strip(),
            latitude=latitude,
            longitude=longitude,
            image_path=image_path,
            is_demo_data=is_demo_data,
            demo_disclaimer=DEMO_DISCLAIMER if is_demo_data else None,
            submitted_at=ts,
        )
        db.add(report)
        db.flush()

        observe_action = AgentAction(
            report_id=report.id,
            phase="OBSERVE",
            action_name="ingest_citizen_report",
            summary=f"Observed complaint {tracking_id} at '{location_label}' ({latitude:.5f}, {longitude:.5f}).",
            payload={
                "tracking_id": tracking_id,
                "has_image": bool(image_path),
                "citizen_category": citizen_category,
                "is_demo_data": is_demo_data,
            },
        )
        db.add(observe_action)
        return report, observe_action

    def _analyze_report(
        self,
        db: Session,
        report: Report,
        citizen_category: Optional[str],
    ) -> Tuple[str, Optional[CorrelationCandidate], AgentAction]:
        clf_result = get_classifier().classify(
            report.description, citizen_category=citizen_category
        )
        predicted_category = clf_result["predicted_category"]
        embedding_vec, embedding_mode = get_embedding_service().embed(report.description)

        report.predicted_category = predicted_category
        report.classification_confidence = clf_result["confidence"]
        report.is_low_confidence = clf_result["is_low_confidence"]
        report.classification_details = clf_result
        report.embedding_vector = embedding_vec
        report.embedding_model = embedding_mode

        outcome, best_match, rejected_diagnostics = evaluate_report_correlations(
            db=db,
            description=report.description,
            embedding=embedding_vec,
            predicted_category=predicted_category,
            latitude=report.latitude,
            longitude=report.longitude,
            submitted_at=report.submitted_at,
            exclude_report_id=report.id,
        )
        report.correlation_outcome = outcome

        analyze_action = AgentAction(
            report_id=report.id,
            phase="ANALYZE",
            action_name="ml_classify_and_correlate",
            summary=(
                f"Classified as '{predicted_category}' (conf={clf_result['confidence']:.2f}, "
                f"low_conf={clf_result['is_low_confidence']}); correlation outcome={outcome}."
            ),
            payload={
                "classification": clf_result,
                "embedding_model": embedding_mode,
                "correlation_outcome": outcome,
                "rejected_candidates": rejected_diagnostics[:5],
            },
        )
        db.add(analyze_action)
        return outcome, best_match, analyze_action

    def _consolidate_existing_incident(
        self,
        db: Session,
        report: Report,
        best_match: CorrelationCandidate,
    ) -> Tuple[Incident, Dict[str, Any], str]:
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

        rel = Relationship(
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
        db.add(rel)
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

    def _create_new_incident(
        self,
        db: Session,
        report: Report,
        is_demo_data: bool,
    ) -> Tuple[Incident, str]:
        area_name = _derive_area_name(report.location_label)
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
            incident_code=_generate_incident_code(db),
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

    def _plan_validate_and_act(
        self,
        db: Session,
        incident: Incident,
        report: Report,
        is_adaptation: bool,
        previous_snapshot: Optional[Dict[str, Any]],
    ) -> None:
        next_version = (incident.plan_version + 1) if is_adaptation else 1
        should_replan = (not is_adaptation) or (
            previous_snapshot is not None
            and (
                incident.severity_level != previous_snapshot["severity_level"]
                or abs(incident.priority_score - previous_snapshot["priority_score"]) >= 4.0
                or incident.report_count > previous_snapshot["report_count"]
            )
        )

        if should_replan:
            if is_adaptation and previous_snapshot is not None:
                history = list(incident.plan_history or [])
                history.append(previous_snapshot)
                incident.plan_history = history
                incident.plan_version = next_version

            plan = generate_rule_based_response_plan(
                category=incident.category,
                department=incident.department,
                severity_level=incident.severity_level,
                priority_score=incident.priority_score,
                area_name=incident.area_name,
                report_count=incident.report_count,
                plan_version=incident.plan_version,
            )
            incident.response_plan = plan
        else:
            plan = incident.response_plan

        db.add(
            AgentAction(
                incident_id=incident.id,
                report_id=report.id,
                phase="PLAN",
                action_name="generate_response_plan",
                summary=f"Generated rule-based response plan v{incident.plan_version} for {incident.department}.",
                payload={"plan_version": incident.plan_version, "sla_hours": plan["target_sla_hours"]},
            )
        )

        validation = _validate_response_plan(plan, incident.centroid_lat, incident.centroid_lng)
        db.add(
            AgentAction(
                incident_id=incident.id,
                report_id=report.id,
                phase="VALIDATE",
                action_name="validate_proposed_actions",
                summary=f"Plan v{incident.plan_version} validation {'PASSED' if validation['passed'] else 'FAILED'}.",
                payload=validation,
            )
        )

        if should_replan:
            if is_adaptation:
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

            created_tasks = []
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

            db.add(
                AgentAction(
                    incident_id=incident.id,
                    report_id=report.id,
                    phase="ACT",
                    action_name="create_tasks_and_approval_request",
                    summary=f"Created {len(created_tasks)} internal task(s) and queued admin approval for plan v{incident.plan_version}.",
                    payload={"tasks": created_tasks, "plan_version": incident.plan_version},
                )
            )

        if is_adaptation and previous_snapshot is not None:
            db.add(
                AgentAction(
                    incident_id=incident.id,
                    report_id=report.id,
                    phase="ADAPT",
                    action_name="reassess_and_replan_incident",
                    summary=(
                        f"Adaptive reassessment triggered by {report.tracking_id}: report count "
                        f"{previous_snapshot['report_count']} -> {incident.report_count}, "
                        f"priority {previous_snapshot['priority_score']} ({previous_snapshot['severity_level']}) "
                        f"-> {incident.priority_score} ({incident.severity_level}), plan v{incident.plan_version}."
                    ),
                    payload={
                        "previous": {
                            "priority_score": previous_snapshot["priority_score"],
                            "severity_level": previous_snapshot["severity_level"],
                            "report_count": previous_snapshot["report_count"],
                            "plan_version": previous_snapshot["plan_version"],
                        },
                        "updated": {
                            "priority_score": incident.priority_score,
                            "severity_level": incident.severity_level,
                            "report_count": incident.report_count,
                            "plan_version": incident.plan_version,
                        },
                    },
                )
            )

    def process_report(
        self,
        db: Session,
        description: str,
        location_label: str,
        latitude: float,
        longitude: float,
        citizen_category: Optional[str] = None,
        image_path: Optional[str] = None,
        submitted_at: Optional[datetime] = None,
        is_demo_data: bool = False,
    ) -> Dict[str, Any]:
        """Execute full OBSERVE -> ANALYZE -> REASON -> PLAN -> VALIDATE -> ACT -> ADAPT workflow."""
        ts = submitted_at or datetime.now(timezone.utc)
        report, observe_action = self._observe_report(
            db, description, location_label, latitude, longitude, citizen_category, image_path, ts, is_demo_data
        )
        outcome, best_match, analyze_action = self._analyze_report(db, report, citizen_category)

        is_adaptation = False
        previous_snapshot: Optional[Dict[str, Any]] = None
        if outcome in {"DUPLICATE_OF", "RELATED_TO"} and best_match is not None:
            is_adaptation = True
            incident, previous_snapshot, reason_summary = self._consolidate_existing_incident(
                db, report, best_match
            )
        else:
            incident, reason_summary = self._create_new_incident(db, report, is_demo_data)

        db.add(
            AgentAction(
                incident_id=incident.id,
                report_id=report.id,
                phase="REASON",
                action_name="incident_reasoning_and_priority",
                summary=reason_summary,
                payload={
                    "incident_code": incident.incident_code,
                    "priority_score": incident.priority_score,
                    "severity_level": incident.severity_level,
                    "department": incident.department,
                },
            )
        )

        self._plan_validate_and_act(db, incident, report, is_adaptation, previous_snapshot)
        observe_action.incident_id = incident.id
        analyze_action.incident_id = incident.id
        db.flush()

        return {
            "tracking_id": report.tracking_id,
            "report_id": report.id,
            "incident_code": incident.incident_code,
            "incident_id": incident.id,
            "correlation_outcome": outcome,
            "predicted_category": report.predicted_category,
            "classification_confidence": report.classification_confidence,
            "is_low_confidence": report.is_low_confidence,
            "department": incident.department,
            "priority_score": incident.priority_score,
            "severity_level": incident.severity_level,
            "status": incident.status,
            "message": (
                f"Report {report.tracking_id} processed and linked to {incident.incident_code} ({outcome})."
            ),
        }

    def process_approval_decision(
        self,
        db: Session,
        approval: Approval,
        decision: str,
        notes: Optional[str],
        reviewer: User,
    ) -> Approval:
        """Apply validated admin approval or rejection to an incident response plan."""
        now = datetime.now(timezone.utc)
        approval.status = decision
        approval.reviewer_id = reviewer.id
        approval.reviewer_notes = notes
        approval.reviewed_at = now

        incident = approval.incident
        tasks = (
            db.query(Task)
            .filter(
                Task.incident_id == incident.id,
                Task.plan_version == approval.plan_version,
            )
            .all()
        )

        if decision == "APPROVED":
            incident.status = "APPROVED"
            for t in tasks:
                if t.status == "PROPOSED":
                    t.status = "APPROVED"
            summary = (
                f"Admin {reviewer.username} APPROVED plan v{approval.plan_version} for "
                f"{incident.incident_code}. Internal tasks marked APPROVED for departmental scheduling."
            )
        else:
            incident.status = "OPEN"
            for t in tasks:
                if t.status in {"PROPOSED", "READY"}:
                    t.status = "CANCELLED"
            summary = (
                f"Admin {reviewer.username} REJECTED plan v{approval.plan_version} for "
                f"{incident.incident_code}. Plan revision required."
            )

        db.add(
            AgentAction(
                incident_id=incident.id,
                phase="ACT",
                action_name="admin_approval_decision",
                summary=summary,
                payload={
                    "approval_id": approval.id,
                    "decision": decision,
                    "plan_version": approval.plan_version,
                    "reviewer": reviewer.username,
                    "notes": notes,
                },
            )
        )
        db.flush()
        return approval

    def simulate_municipal_dispatch(
        self,
        db: Session,
        incident: Incident,
        actor: User,
    ) -> Dict[str, Any]:
        """Run an isolated, clearly labeled dispatch simulation only after human approval."""
        if incident.status != "APPROVED":
            raise ValueError(
                f"Cannot simulate dispatch while incident status is '{incident.status}'. Human approval is required first."
            )

        now = datetime.now(timezone.utc)
        tasks = (
            db.query(Task)
            .filter(
                Task.incident_id == incident.id,
                Task.plan_version == incident.plan_version,
            )
            .all()
        )
        simulated_titles: List[str] = []
        for task in tasks:
            if task.status in {"APPROVED", "READY"}:
                task.status = "SIMULATED_DISPATCHED"
                simulated_titles.append(task.title)

        incident.status = "SIMULATED_DISPATCH"
        incident.updated_at = now

        summary = (
            f"SIMULATION ONLY — Simulated {incident.department} dispatch for {incident.incident_code} "
            f"(plan v{incident.plan_version}, {len(simulated_titles)} task(s)) triggered by {actor.username}. "
            f"No real municipal workers were dispatched."
        )
        db.add(
            AgentAction(
                incident_id=incident.id,
                phase="ACT",
                action_name="simulate_municipal_dispatch",
                summary=summary,
                payload={
                    "simulation_only": True,
                    "plan_version": incident.plan_version,
                    "department": incident.department,
                    "simulated_tasks": simulated_titles,
                    "triggered_by": actor.username,
                },
            )
        )
        db.flush()
        return {
            "incident_id": incident.id,
            "incident_code": incident.incident_code,
            "status": incident.status,
            "simulation_only": True,
            "simulated_tasks": simulated_titles,
            "message": summary,
        }


_agent_instance = AutonomousAgent()


def get_autonomous_agent() -> AutonomousAgent:
    return _agent_instance
