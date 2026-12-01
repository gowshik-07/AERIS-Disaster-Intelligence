"""Object detection and infrastructure damage assessment routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import DamageAssessment, Detection, Disaster
from app.database.schemas import DamageAssessmentCreate, DamageAssessmentRead, DetectionRead
from app.utils.error_handling import ensure_found

router = APIRouter(prefix="/api", tags=["Detections & Damage"])


@router.get("/detections", response_model=List[DetectionRead])
def list_detections(
    disaster_id: Optional[int] = Query(default=None),
    file_id: Optional[int] = Query(default=None),
    label: Optional[str] = Query(default=None),
    min_confidence: float = Query(default=0.0, ge=0.0, le=1.0),
    verification_status: Optional[str] = Query(default=None),
    georeferenced: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Detection)
    if disaster_id is not None:
        q = q.filter(Detection.disaster_id == disaster_id)
    if file_id is not None:
        q = q.filter(Detection.file_id == file_id)
    if label:
        q = q.filter(Detection.label.ilike(f"%{label}%"))
    if min_confidence > 0:
        q = q.filter(Detection.confidence >= min_confidence)
    if verification_status:
        q = q.filter(Detection.verification_status == verification_status)
    if georeferenced is not None:
        q = q.filter(Detection.georeferenced == georeferenced)
    return q.order_by(Detection.confidence.desc(), Detection.id.desc()).all()


@router.get("/detections/{detection_id}", response_model=DetectionRead)
def get_detection(detection_id: int, db: Session = Depends(get_db)):
    det = ensure_found(db.query(Detection).filter(Detection.id == detection_id).first(), "Detection", detection_id)
    return det


@router.get("/damage-assessments", response_model=List[DamageAssessmentRead])
def list_damage_assessments(
    disaster_id: Optional[int] = Query(default=None),
    damage_level: Optional[str] = Query(default=None),
    verification_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(DamageAssessment)
    if disaster_id is not None:
        q = q.filter(DamageAssessment.disaster_id == disaster_id)
    if damage_level:
        q = q.filter(DamageAssessment.damage_level == damage_level)
    if verification_status:
        q = q.filter(DamageAssessment.verification_status == verification_status)
    return q.order_by(DamageAssessment.id.desc()).all()


@router.post("/damage-assessments", response_model=DamageAssessmentRead, status_code=201)
def create_manual_damage_assessment(payload: DamageAssessmentCreate, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    georef = payload.latitude is not None and payload.longitude is not None
    dmg = DamageAssessment(
        disaster_id=disaster.id,
        file_id=payload.file_id,
        asset_type=payload.asset_type,
        asset_name=payload.asset_name,
        damage_level=payload.damage_level,
        confidence=payload.confidence,
        uncertainty=round(1.0 - payload.confidence, 3),
        model_used="Operator-Manual-Assessment",
        model_capabilities="Human operator field or visual damage classification.",
        model_limitations="Manual entry subject to operator observation scope.",
        evidence_summary=payload.evidence_summary or "Entered manually by operator.",
        latitude=payload.latitude,
        longitude=payload.longitude,
        georeferenced=georef,
        crs="EPSG:4326" if georef else None,
        is_demo=disaster.is_demo,
        provenance="MANUALLY_ASSIGNED",
        verification_status="confirmed",
    )
    db.add(dmg)
    db.commit()
    db.refresh(dmg)
    return dmg
