"""Human-in-the-loop (HITL) verification audit trail and Active Verification target ranking routes."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import (
    ActiveVerificationTarget,
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    ResourceAssignment,
    RoadBlockage,
    RouteRecommendation,
    VerificationRecord,
)
from app.database.schemas import (
    ActiveTargetTaskUpdate,
    ActiveVerificationTargetRead,
    VerificationActionRequest,
    VerificationRecordRead,
)
from app.services.active_verification import compute_verification_targets
from app.utils.error_handling import ensure_found

router = APIRouter(prefix="/api", tags=["Verification & Active Learning"])

ACTION_TO_STATUS = {
    "CONFIRM": "confirmed",
    "REJECT": "rejected",
    "MODIFY": "modified",
    "FLAG_INVESTIGATION": "flagged",
}


@router.get("/verification", response_model=List[VerificationRecordRead])
def list_verifications(
    disaster_id: Optional[int] = Query(default=None),
    entity_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(VerificationRecord)
    if disaster_id is not None:
        q = q.filter(VerificationRecord.disaster_id == disaster_id)
    if entity_type:
        q = q.filter(VerificationRecord.entity_type == entity_type)
    return q.order_by(VerificationRecord.created_at.desc()).all()


@router.post("/verification", response_model=VerificationRecordRead, status_code=201)
def submit_verification(payload: VerificationActionRequest, db: Session = Depends(get_db)):
    """Confirm, Reject, Modify, or Flag an AI/system record while preserving the original AI payload."""
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    new_status = ACTION_TO_STATUS[payload.action]
    reviewed = payload.reviewed_payload or {}

    if payload.entity_type == "detection":
        ent = ensure_found(db.query(Detection).filter(Detection.id == payload.entity_id).first(), "Detection", payload.entity_id)
        original = {"label": ent.label, "confidence": ent.confidence, "verification_status": ent.verification_status}
        ent.verification_status = new_status
        if payload.action == "MODIFY" and "label" in reviewed:
            ent.label = str(reviewed["label"])
        ent.provenance = "HUMAN_VERIFIED"

    elif payload.entity_type == "damage_assessment":
        ent = ensure_found(db.query(DamageAssessment).filter(DamageAssessment.id == payload.entity_id).first(), "DamageAssessment", payload.entity_id)
        original = {"damage_level": ent.damage_level, "confidence": ent.confidence, "model_used": ent.model_used}
        ent.verification_status = new_status
        if "damage_level" in reviewed:
            ent.reviewed_damage_level = str(reviewed["damage_level"])
        ent.reviewer_notes = payload.notes

    elif payload.entity_type == "road_blockage":
        ent = ensure_found(db.query(RoadBlockage).filter(RoadBlockage.id == payload.entity_id).first(), "RoadBlockage", payload.entity_id)
        original = {"severity": ent.severity, "blockage_type": ent.blockage_type, "confidence": ent.confidence}
        ent.verification_status = new_status
        if payload.action == "MODIFY" and "severity" in reviewed:
            ent.severity = str(reviewed["severity"])

    elif payload.entity_type == "priority_zone":
        ent = ensure_found(db.query(PriorityZone).filter(PriorityZone.id == payload.entity_id).first(), "PriorityZone", payload.entity_id)
        original = {"priority_score": ent.priority_score, "priority_level": ent.priority_level}
        ent.verification_status = new_status
        if payload.action == "MODIFY":
            if "priority_score" in reviewed:
                ent.manual_override_score = float(reviewed["priority_score"])
            if "priority_level" in reviewed:
                ent.manual_override_level = str(reviewed["priority_level"])
            ent.override_reason = payload.notes

    elif payload.entity_type == "resource_assignment":
        ent = ensure_found(db.query(ResourceAssignment).filter(ResourceAssignment.id == payload.entity_id).first(), "ResourceAssignment", payload.entity_id)
        original = {"resource_id": ent.resource_id, "priority_zone_id": ent.priority_zone_id, "status": ent.status}
        ent.verification_status = new_status
        if payload.action == "CONFIRM":
            ent.status = "OPERATOR_APPROVED"
        elif payload.action == "REJECT":
            ent.status = "OPERATOR_REJECTED"

    else:  # route_recommendation
        ent = ensure_found(db.query(RouteRecommendation).filter(RouteRecommendation.id == payload.entity_id).first(), "RouteRecommendation", payload.entity_id)
        original = {"distance_km": ent.distance_km, "routing_engine": ent.routing_engine, "warnings": ent.warnings}
        ent.verification_status = new_status

    rec = VerificationRecord(
        disaster_id=disaster.id,
        entity_type=payload.entity_type,
        entity_id=payload.entity_id,
        action=payload.action,
        original_ai_payload=original,
        reviewed_payload=payload.reviewed_payload,
        reviewer_name=payload.reviewer_name,
        notes=payload.notes,
        is_demo=disaster.is_demo,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


@router.get("/active-verification", response_model=List[ActiveVerificationTargetRead])
def list_active_verification_targets(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(ActiveVerificationTarget)
    if disaster_id is not None:
        q = q.filter(ActiveVerificationTarget.disaster_id == disaster_id)
    return q.order_by(ActiveVerificationTarget.verification_priority_score.desc()).all()


@router.post("/active-verification/recompute", response_model=List[ActiveVerificationTargetRead])
def recompute_active_verification(disaster_id: int = Query(...), db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()

    targets = compute_verification_targets(zones, damages, facilities, blockages)
    db.query(ActiveVerificationTarget).filter(ActiveVerificationTarget.disaster_id == disaster.id).delete(synchronize_session=False)
    for t in targets:
        db.add(ActiveVerificationTarget(
            disaster_id=disaster.id,
            priority_zone_id=t["priority_zone_id"],
            target_name=t["target_name"],
            latitude=t["latitude"],
            longitude=t["longitude"],
            verification_priority_score=t["verification_priority_score"],
            uncertainty_score=t["uncertainty_score"],
            impact_score=t["impact_score"],
            decision_relevance_score=t["decision_relevance_score"],
            reasons=t["reasons"],
            explanation=t["explanation"],
            is_demo=disaster.is_demo,
        ))
    db.commit()
    return (
        db.query(ActiveVerificationTarget)
        .filter(ActiveVerificationTarget.disaster_id == disaster.id)
        .order_by(ActiveVerificationTarget.verification_priority_score.desc())
        .all()
    )


@router.patch("/active-verification/{target_id}", response_model=ActiveVerificationTargetRead)
def update_active_verification_target(target_id: int, payload: ActiveTargetTaskUpdate, db: Session = Depends(get_db)):
    target = ensure_found(
        db.query(ActiveVerificationTarget).filter(ActiveVerificationTarget.id == target_id).first(),
        "ActiveVerificationTarget",
        target_id,
    )
    target.assigned_method = payload.assigned_method
    target.task_status = payload.task_status
    if payload.field_findings is not None:
        target.field_findings = payload.field_findings
    db.commit()
    db.refresh(target)
    return target
