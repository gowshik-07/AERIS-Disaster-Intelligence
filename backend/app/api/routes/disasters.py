"""Disaster incident CRUD, dashboard summary, prioritisation weights, and demo lifecycle routes."""

from collections import Counter
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import (
    AnalysisJob,
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    Resource,
    ResourceAssignment,
    RoadBlockage,
    UploadedFile,
)
from app.database.schemas import DisasterCreate, DisasterRead, PrioritisationWeightsUpdate
from app.services.demo_seed import reset_demo_scenario, seed_demo_scenario
from app.services.image_processing import get_vision_runtime_status
from app.services.prioritisation import DEFAULT_WEIGHTS, normalize_weights
from app.utils.error_handling import ensure_found

router = APIRouter(prefix="/api", tags=["Disasters & Dashboard"])


@router.get("/disasters", response_model=List[DisasterRead])
def list_disasters(is_demo: Optional[bool] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(Disaster)
    if is_demo is not None:
        q = q.filter(Disaster.is_demo == is_demo)
    return q.order_by(Disaster.is_demo.asc(), Disaster.created_at.desc()).all()


@router.post("/disasters", response_model=DisasterRead, status_code=201)
def create_disaster(payload: DisasterCreate, db: Session = Depends(get_db)):
    disaster = Disaster(
        name=payload.name.strip(),
        disaster_type=payload.disaster_type.strip().lower(),
        location_name=payload.location_name.strip(),
        description=payload.description.strip(),
        center_lat=payload.center_lat,
        center_lon=payload.center_lon,
        affected_radius_km=payload.affected_radius_km,
        status="ACTIVE",
        is_demo=False,
        provenance="MANUALLY_ASSIGNED",
        prioritisation_weights=dict(DEFAULT_WEIGHTS),
    )
    db.add(disaster)
    db.commit()
    db.refresh(disaster)
    return disaster


@router.get("/disasters/{disaster_id}", response_model=DisasterRead)
def get_disaster(disaster_id: int, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    return disaster


@router.put("/disasters/{disaster_id}/weights", response_model=DisasterRead)
def update_weights(disaster_id: int, payload: PrioritisationWeightsUpdate, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    disaster.prioritisation_weights = normalize_weights(payload.model_dump())
    db.commit()
    db.refresh(disaster)
    return disaster


@router.post("/demo/seed")
def seed_demo(db: Session = Depends(get_db)):
    return seed_demo_scenario(db, run_pipeline=True)


@router.post("/demo/reset")
def reset_demo(reseed: bool = Query(default=True), db: Session = Depends(get_db)):
    return reset_demo_scenario(db, reseed=reseed)


@router.get("/dashboard/summary")
def dashboard_summary(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    if disaster_id is not None:
        disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    else:
        disaster = db.query(Disaster).order_by(Disaster.is_demo.asc(), Disaster.updated_at.desc()).first()

    if disaster is None:
        return {
            "has_active_scenario": False,
            "vision_runtime": get_vision_runtime_status(),
        }

    files = db.query(UploadedFile).filter(UploadedFile.disaster_id == disaster.id).all()
    jobs = db.query(AnalysisJob).filter(AnalysisJob.disaster_id == disaster.id).order_by(AnalysisJob.id.desc()).all()
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()
    assignments = db.query(ResourceAssignment).filter(ResourceAssignment.disaster_id == disaster.id).all()

    dmg_counts = Counter((d.reviewed_damage_level or d.damage_level) for d in damages)
    priority_counts = Counter((z.manual_override_level or z.priority_level) for z in zones)
    res_status = Counter(r.availability_status for r in resources)
    det_labels = Counter(d.label for d in detections)

    conf_buckets = {"0.0-0.4": 0, "0.4-0.7": 0, "0.7-1.0": 0}
    for d in detections:
        if d.confidence < 0.4:
            conf_buckets["0.0-0.4"] += 1
        elif d.confidence < 0.7:
            conf_buckets["0.4-0.7"] += 1
        else:
            conf_buckets["0.7-1.0"] += 1

    latest_job = jobs[0] if jobs else None
    person_detections = sum(1 for d in detections if "person" in d.label.lower())
    building_detections = sum(1 for d in detections if any(k in d.label.lower() for k in ("building", "structure", "house")))
    avg_zone_conf = round(sum(z.confidence for z in zones) / len(zones), 3) if zones else 0.0
    avg_zone_unc = round(sum(z.uncertainty for z in zones) / len(zones), 3) if zones else 1.0

    timeline = [
        {
            "job_id": j.id,
            "state": j.state,
            "progress": j.progress,
            "created_at": j.created_at.isoformat() if j.created_at else None,
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in jobs[:8]
    ]

    return {
        "has_active_scenario": True,
        "disaster": DisasterRead.model_validate(disaster).model_dump(),
        "is_demo": disaster.is_demo,
        "simulation_banner": "SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS." if disaster.is_demo else None,
        "kpis": {
            "total_files": len(files),
            "georeferenced_files": sum(1 for f in files if f.georeferenced),
            "total_affected_zones": len(zones),
            "critical_high_zones": sum(1 for z in zones if (z.manual_override_level or z.priority_level) in ("CRITICAL", "HIGH")),
            "total_detections": len(detections),
            "detected_people": person_detections,
            "detected_structures_or_buildings": building_detections,
            "total_damage_assessments": len(damages),
            "road_blockages": len(blockages),
            "critical_facilities": len(facilities),
            "affected_facilities": sum(1 for f in facilities if f.operational_status in ("disrupted", "damaged", "partially_operational")),
            "available_resources": sum(r.available_quantity for r in resources if r.availability_status == "available"),
            "recommended_deployments": len(assignments),
            "avg_confidence": avg_zone_conf,
            "avg_uncertainty": avg_zone_unc,
        },
        "latest_job": {
            "id": latest_job.id,
            "state": latest_job.state,
            "current_step": latest_job.current_step,
            "progress": latest_job.progress,
            "completed_at": latest_job.completed_at.isoformat() if latest_job and latest_job.completed_at else None,
        } if latest_job else None,
        "charts": {
            "damage_distribution": [{"name": k, "value": v} for k, v in dmg_counts.items()],
            "priority_distribution": [{"name": k, "value": v} for k, v in priority_counts.items()],
            "resource_allocation": [
                {"name": "Available Units", "value": sum(r.available_quantity for r in resources if r.availability_status == "available")},
                {"name": "Recommended Allocations", "value": len(assignments)},
                {"name": "Unavailable/Maint", "value": res_status.get("unavailable", 0) + res_status.get("maintenance", 0)},
            ],
            "detection_confidence": [{"band": k, "count": v} for k, v in conf_buckets.items()],
            "detection_labels": [{"name": k, "value": v} for k, v in det_labels.items()],
            "analysis_timeline": timeline,
        },
        "vision_runtime": get_vision_runtime_status(),
    }
