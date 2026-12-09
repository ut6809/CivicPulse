"""Public citizen API endpoints: submit complaint, demo intake, minimal tracking, overview."""

import io
from pathlib import Path
from typing import Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from PIL import Image
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.agent.orchestrator import get_autonomous_agent
from backend.config import UPLOADS_DIR, get_settings
from backend.data.seed_bhilai import BHILAI_AREAS, seed_bhilai_demo_data
from backend.database import get_db, get_demo_db, init_demo_db, transaction_scope
from backend.models.tables import Approval, Incident, Report
from backend.schemas.api_schemas import (
    PublicPlanStepOut,
    PublicTrackOut,
    ReportCreateResponse,
    VALID_CATEGORIES,
)
from backend.services.classification_service import normalize_category
from backend.services.rate_limiter import extract_client_ip, get_rate_limiter


router = APIRouter(prefix="/api", tags=["citizen"])

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
FORMAT_MAP = {
    ".png": ("PNG", "RGBA"),
    ".jpg": ("JPEG", "RGB"),
    ".jpeg": ("JPEG", "RGB"),
    ".webp": ("WEBP", "RGBA"),
}


def _save_validated_image(upload: UploadFile) -> str:
    """Validate and re-encode uploaded image via Pillow to strip EXIF/metadata before disk write."""
    settings = get_settings()
    filename = upload.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed: PNG, JPG, JPEG, WEBP.",
        )

    raw = upload.file.read(settings.max_upload_bytes + 1)
    if len(raw) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Uploaded image exceeds 5 MB limit.",
        )
    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded image file is empty.",
        )

    pil_format, target_mode = FORMAT_MAP[ext]
    try:
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
        with Image.open(io.BytesIO(raw)) as img_clean:
            converted = img_clean.convert(target_mode)
            clean_buf = io.BytesIO()
            converted.save(clean_buf, format=pil_format)
            clean_bytes = clean_buf.getvalue()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or corrupted image file.",
        ) from exc

    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOADS_DIR / safe_name
    dest.write_bytes(clean_bytes)
    return f"/uploads/{safe_name}"


def _status_note_for_citizen(status_code: str) -> str:
    notes = {
        "PENDING_APPROVAL": "Complaint logged and grouped; response plan is awaiting municipal review.",
        "APPROVED": "Response plan has been reviewed and approved for departmental scheduling.",
        "SIMULATED_DISPATCH": "Response plan approved and simulated in sandbox dispatch mode (no real field crew dispatched).",
        "IN_PROGRESS": "Assigned department has an active response workflow underway.",
        "RESOLVED": "Incident has been marked resolved.",
        "OPEN": "Complaint logged and under assessment.",
    }
    return notes.get(status_code, "Complaint logged and queued for assessment.")


def _ingest_complaint(
    *,
    request: Request,
    rate_scope: str,
    description: str,
    location_label: str,
    latitude: float,
    longitude: float,
    citizen_category: Optional[str],
    image: Optional[UploadFile],
    db: Session,
    is_demo_data: bool,
) -> ReportCreateResponse:
    settings = get_settings()
    get_rate_limiter().check(
        scope=rate_scope,
        key=extract_client_ip(request),
        max_requests=settings.rate_limit_report_max,
        window_seconds=settings.rate_limit_window_seconds,
    )

    cleaned_desc = description.strip()
    if len(cleaned_desc) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Complaint description must contain at least 10 non-whitespace characters.",
        )

    normalized_cat: Optional[str] = None
    if citizen_category and citizen_category.strip():
        normalized_cat = normalize_category(citizen_category)
        if normalized_cat is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid category. Choose one of: {', '.join(VALID_CATEGORIES)}",
            )

    saved_image_path: Optional[str] = None
    if image is not None and image.filename:
        saved_image_path = _save_validated_image(image)

    agent = get_autonomous_agent()
    with transaction_scope(db):
        result = agent.process_report(
            db=db,
            description=cleaned_desc,
            location_label=location_label.strip(),
            latitude=latitude,
            longitude=longitude,
            citizen_category=normalized_cat,
            image_path=saved_image_path,
            is_demo_data=is_demo_data,
        )

    return ReportCreateResponse(**result)


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "CivicPulse Autonomous Civic Intelligence API"}


@router.get("/public/overview")
def public_overview(db: Session = Depends(get_db)):
    """Public anonymized platform overview using SQL COUNT aggregations."""
    total_reports = int(db.query(func.count(Report.id)).scalar() or 0)
    total_incidents = int(db.query(func.count(Incident.id)).scalar() or 0)
    approved_or_active = int(
        db.query(func.count(Incident.id))
        .filter(
            Incident.status.in_(
                ["APPROVED", "SIMULATED_DISPATCH", "IN_PROGRESS", "RESOLVED"]
            )
        )
        .scalar()
        or 0
    )
    pending_approvals = int(
        db.query(func.count(Approval.id))
        .filter(Approval.status == "PENDING")
        .scalar()
        or 0
    )
    return {
        "total_reports": total_reports,
        "total_incidents": total_incidents,
        "approved_incidents": approved_or_active,
        "pending_approvals": pending_approvals,
        "areas": BHILAI_AREAS,
        "categories": VALID_CATEGORIES,
    }


@router.post(
    "/reports",
    response_model=ReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_complaint(
    request: Request,
    description: str = Form(..., min_length=10, max_length=2000),
    location_label: str = Form(..., min_length=2, max_length=160),
    latitude: float = Form(..., ge=-90.0, le=90.0),
    longitude: float = Form(..., ge=-180.0, le=180.0),
    citizen_category: Optional[str] = Form(default=None),
    image: Optional[UploadFile] = File(default=None),
    db: Session = Depends(get_db),
):
    """Submit a live citizen complaint and execute the autonomous processing pipeline."""
    return _ingest_complaint(
        request=request,
        rate_scope="submit_report",
        description=description,
        location_label=location_label,
        latitude=latitude,
        longitude=longitude,
        citizen_category=citizen_category,
        image=image,
        db=db,
        is_demo_data=False,
    )


@router.post(
    "/demo/reports",
    response_model=ReportCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_demo_complaint(
    request: Request,
    description: str = Form(..., min_length=10, max_length=2000),
    location_label: str = Form(..., min_length=2, max_length=160),
    latitude: float = Form(..., ge=-90.0, le=90.0),
    longitude: float = Form(..., ge=-180.0, le=180.0),
    citizen_category: Optional[str] = Form(default=None),
    image: Optional[UploadFile] = File(default=None),
    demo_db: Session = Depends(get_demo_db),
):
    """Submit a complaint strictly into the isolated demo database for live walkthroughs."""
    settings = get_settings()
    if not settings.enable_demo_sandbox:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo sandbox is disabled.",
        )
    init_demo_db()
    seed_bhilai_demo_data(demo_db)
    return _ingest_complaint(
        request=request,
        rate_scope="submit_demo_report",
        description=description,
        location_label=location_label,
        latitude=latitude,
        longitude=longitude,
        citizen_category=citizen_category,
        image=image,
        db=demo_db,
        is_demo_data=True,
    )


@router.get("/reports/{tracking_id}", response_model=PublicTrackOut)
def track_complaint(
    tracking_id: str,
    request: Request,
    db: Session = Depends(get_db),
):
    """Return minimal citizen-facing tracking details without internal logs or raw coordinates."""
    settings = get_settings()
    get_rate_limiter().check(
        scope="track_report",
        key=extract_client_ip(request),
        max_requests=settings.rate_limit_track_max,
        window_seconds=settings.rate_limit_window_seconds,
    )

    report = (
        db.query(Report)
        .filter(Report.tracking_id == tracking_id.strip().upper())
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No complaint found for the provided tracking ID.",
        )

    incident = report.incident
    status_code = incident.status if incident else "SUBMITTED"
    raw_steps = (incident.response_plan or {}).get("actions", []) if incident else []
    public_steps = [
        PublicPlanStepOut(step=int(s["step"]), title=str(s["title"]))
        for s in raw_steps
        if isinstance(s, dict) and "step" in s and "title" in s
    ]

    return PublicTrackOut(
        tracking_id=report.tracking_id,
        status=status_code,
        category=report.predicted_category,
        location_area=incident.area_name if incident else report.location_label,
        submitted_at=report.submitted_at,
        incident_code=incident.incident_code if incident else None,
        department=incident.department if incident else None,
        severity_level=incident.severity_level if incident else None,
        plan_version=incident.plan_version if incident else None,
        plan_steps=public_steps,
        status_note=_status_note_for_citizen(status_code),
    )
