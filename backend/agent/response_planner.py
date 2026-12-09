"""Rule-based municipal response plan generation and plan validation checks."""

from typing import Any, Dict, List


SLA_HOURS_BY_SEVERITY: Dict[str, int] = {
    "CRITICAL": 4,
    "HIGH": 12,
    "MEDIUM": 36,
    "LOW": 72,
}


def _build_category_actions(
    category: str, department: str, area_name: str
) -> List[Dict[str, Any]]:
    templates: Dict[str, List[Dict[str, Any]]] = {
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

    return templates.get(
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
    sla_hours = SLA_HOURS_BY_SEVERITY.get(severity_level, 36)
    steps = _build_category_actions(category, department, area_name)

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


def validate_response_plan(
    plan: Dict[str, Any], latitude: float, longitude: float
) -> Dict[str, Any]:
    """Validate proposed actions against schema, coordinate sanity, and human-in-the-loop policy."""
    checks = {
        "valid_coordinates": -90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0,
        "has_department": bool(plan.get("recommended_department")),
        "has_steps": len(plan.get("actions", [])) > 0,
        "human_approval_enforced": any(
            a.get("requires_approval") for a in plan.get("actions", [])
        ),
    }
    return {"passed": all(checks.values()), "checks": checks}
