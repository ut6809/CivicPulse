"""Autonomous Civic Intelligence Agent Orchestrator.

Implements: OBSERVE -> ANALYZE -> REASON -> PLAN -> VALIDATE -> ACT -> ADAPT.
"""

from datetime import datetime, timezone
import secrets
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.agent.incident_lifecycle import (
    consolidate_existing_incident,
    create_new_incident,
    create_plan_tasks_and_approval,
    record_agent_action,
    supersede_pending_work,
)
from backend.agent.response_planner import (
    generate_rule_based_response_plan,
    validate_response_plan,
)
from backend.models.tables import AgentAction, Approval, Incident, Report, Task, User
from backend.services.classification_service import get_classifier
from backend.services.incident_engine import (
    CorrelationCandidate,
    evaluate_report_correlations,
)
from backend.services.similarity_service import get_embedding_service


DEMO_DISCLAIMER = "SYNTHETIC DEMO DATA — NOT VERIFIED REAL COMPLAINTS"


def _generate_tracking_id() -> str:
    """Generate a cryptographically random 128-bit tracking identifier."""
    return f"CP-{secrets.token_hex(16).upper()}"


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

        observe_action = record_agent_action(
            db,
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

        analyze_action = record_agent_action(
            db,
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
        return outcome, best_match, analyze_action

    def _plan_validate_and_act(
        self,
        db: Session,
        incident: Incident,
        report: Report,
        is_adaptation: bool,
        previous_snapshot: Optional[Dict[str, Any]],
    ) -> None:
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
                incident.plan_version = incident.plan_version + 1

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

        record_agent_action(
            db,
            incident_id=incident.id,
            report_id=report.id,
            phase="PLAN",
            action_name="generate_response_plan",
            summary=f"Generated rule-based response plan v{incident.plan_version} for {incident.department}.",
            payload={"plan_version": incident.plan_version, "sla_hours": plan["target_sla_hours"]},
        )

        validation = validate_response_plan(plan, incident.centroid_lat, incident.centroid_lng)
        record_agent_action(
            db,
            incident_id=incident.id,
            report_id=report.id,
            phase="VALIDATE",
            action_name="validate_proposed_actions",
            summary=f"Plan v{incident.plan_version} validation {'PASSED' if validation['passed'] else 'FAILED'}.",
            payload=validation,
        )

        if should_replan:
            if is_adaptation:
                supersede_pending_work(db, incident)
            created_tasks = create_plan_tasks_and_approval(db, incident, plan)
            record_agent_action(
                db,
                incident_id=incident.id,
                report_id=report.id,
                phase="ACT",
                action_name="create_tasks_and_approval_request",
                summary=f"Created {len(created_tasks)} internal task(s) and queued admin approval for plan v{incident.plan_version}.",
                payload={"tasks": created_tasks, "plan_version": incident.plan_version},
            )

        if is_adaptation and previous_snapshot is not None:
            record_agent_action(
                db,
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
            incident, previous_snapshot, reason_summary = consolidate_existing_incident(
                db, report, best_match
            )
        else:
            incident, reason_summary = create_new_incident(db, report, is_demo_data)

        record_agent_action(
            db,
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
            for task in tasks:
                if task.status == "PROPOSED":
                    task.status = "APPROVED"
            summary = (
                f"Admin {reviewer.username} APPROVED plan v{approval.plan_version} for "
                f"{incident.incident_code}. Internal tasks marked APPROVED for departmental scheduling."
            )
        else:
            incident.status = "OPEN"
            for task in tasks:
                if task.status in {"PROPOSED", "READY"}:
                    task.status = "CANCELLED"
            summary = (
                f"Admin {reviewer.username} REJECTED plan v{approval.plan_version} for "
                f"{incident.incident_code}. Plan revision required."
            )

        record_agent_action(
            db,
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
        record_agent_action(
            db,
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
