"""Geospatial command map payload and 10m GCP validation routes."""

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import (
    ActiveVerificationTarget,
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    GeoRecord,
    PriorityZone,
    Resource,
    RoadBlockage,
    RoadSegment,
    RouteRecommendation,
)
from app.database.schemas import (
    CriticalFacilityRead,
    DamageAssessmentRead,
    DetectionRead,
    DisasterRead,
    GeorefValidationRequest,
    PriorityZoneRead,
    ResourceRead,
    RoadBlockageRead,
    RoadSegmentRead,
    RouteRecommendationRead,
)
from app.services.georeferencing import validate_georeferencing_gcp
from app.utils.error_handling import ensure_found

router = APIRouter(prefix="/api", tags=["Geospatial & Map"])


@router.get("/map-data")
def get_map_data(
    disaster_id: Optional[int] = Query(default=None),
    detection_type: Optional[str] = Query(default=None),
    damage_severity: Optional[str] = Query(default=None),
    priority_level: Optional[str] = Query(default=None),
    min_confidence: float = Query(default=0.0, ge=0.0, le=1.0),
    verification_status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    if disaster_id is not None:
        disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    else:
        disaster = db.query(Disaster).order_by(Disaster.is_demo.asc(), Disaster.updated_at.desc()).first()

    if disaster is None:
        return {"has_active_scenario": False}

    det_q = db.query(Detection).filter(Detection.disaster_id == disaster.id, Detection.georeferenced.is_(True))
    if detection_type:
        det_q = det_q.filter(Detection.label.ilike(f"%{detection_type}%"))
    if min_confidence > 0:
        det_q = det_q.filter(Detection.confidence >= min_confidence)
    if verification_status:
        det_q = det_q.filter(Detection.verification_status == verification_status)
    detections = det_q.all()

    dmg_q = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id, DamageAssessment.georeferenced.is_(True))
    if damage_severity:
        dmg_q = dmg_q.filter(DamageAssessment.damage_level == damage_severity)
    if min_confidence > 0:
        dmg_q = dmg_q.filter(DamageAssessment.confidence >= min_confidence)
    if verification_status:
        dmg_q = dmg_q.filter(DamageAssessment.verification_status == verification_status)
    damages = dmg_q.all()

    pz_q = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id)
    if priority_level:
        pz_q = pz_q.filter(PriorityZone.priority_level == priority_level)
    if verification_status:
        pz_q = pz_q.filter(PriorityZone.verification_status == verification_status)
    zones = pz_q.all()

    segments = db.query(RoadSegment).filter(RoadSegment.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()
    routes = db.query(RouteRecommendation).filter(RouteRecommendation.disaster_id == disaster.id).all()
    targets = db.query(ActiveVerificationTarget).filter(ActiveVerificationTarget.disaster_id == disaster.id).all()

    return {
        "has_active_scenario": True,
        "disaster": DisasterRead.model_validate(disaster).model_dump(),
        "is_demo": disaster.is_demo,
        "detections": [DetectionRead.model_validate(d).model_dump() for d in detections],
        "damage_assessments": [DamageAssessmentRead.model_validate(d).model_dump() for d in damages],
        "priority_zones": [PriorityZoneRead.model_validate(z).model_dump() for z in zones],
        "road_segments": [RoadSegmentRead.model_validate(s).model_dump() for s in segments],
        "road_blockages": [RoadBlockageRead.model_validate(b).model_dump() for b in blockages],
        "facilities": [CriticalFacilityRead.model_validate(f).model_dump() for f in facilities],
        "resources": [ResourceRead.model_validate(r).model_dump() for r in resources],
        "routes": [RouteRecommendationRead.model_validate(r).model_dump() for r in routes],
        "verification_targets": [
            {
                "id": t.id,
                "target_name": t.target_name,
                "latitude": t.latitude,
                "longitude": t.longitude,
                "verification_priority_score": t.verification_priority_score,
                "task_status": t.task_status,
                "assigned_method": t.assigned_method,
            }
            for t in targets
        ],
    }


@router.get("/georeferencing/records")
def list_geo_records(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(GeoRecord)
    if disaster_id is not None:
        q = q.filter(GeoRecord.disaster_id == disaster_id)
    rows = q.order_by(GeoRecord.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "disaster_id": r.disaster_id,
            "file_id": r.file_id,
            "record_type": r.record_type,
            "label": r.label,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "crs": r.crs,
            "uncertainty_m": r.uncertainty_m,
            "positional_error_m": r.positional_error_m,
            "provenance": r.provenance,
            "is_demo": r.is_demo,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/georeferencing/validate")
def validate_georeferencing(payload: GeorefValidationRequest, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    report = validate_georeferencing_gcp(
        [s.model_dump() for s in payload.samples],
        methodology=payload.methodology,
    )
    for item in report["samples"]:
        db.add(GeoRecord(
            disaster_id=disaster.id,
            record_type="gcp_validation",
            label=item["label"],
            latitude=item["predicted_lat"],
            longitude=item["predicted_lon"],
            crs="EPSG:4326",
            ground_truth_lat=item["ground_truth_lat"],
            ground_truth_lon=item["ground_truth_lon"],
            positional_error_m=item["positional_error_m"],
            is_demo=disaster.is_demo,
            provenance="CALCULATED_GEO",
        ))
    db.commit()
    return report
