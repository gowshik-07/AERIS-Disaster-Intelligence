"""D. Geospatial Agent — analyzes coordinates, facility proximity to hazards, and georeferencing gaps."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import CriticalFacility, DamageAssessment, Detection, GeoRecord, UploadedFile
from app.services.georeferencing import geodesic_distance_km


def run_geo_agent(db: Session, disaster_id: int) -> AgentStepResult:
    """Compute spatial relationships between georeferenced hazards and critical facilities."""
    files = db.query(UploadedFile).filter(UploadedFile.disaster_id == disaster_id).all()
    detections = db.query(Detection).filter(Detection.disaster_id == disaster_id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster_id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster_id).all()
    geo_records = db.query(GeoRecord).filter(GeoRecord.disaster_id == disaster_id).all()

    hazard_points = []
    for dmg in damages:
        if dmg.georeferenced and dmg.latitude is not None and dmg.longitude is not None:
            hazard_points.append((dmg.latitude, dmg.longitude))
    for det in detections:
        if det.georeferenced and det.latitude is not None and det.longitude is not None:
            hazard_points.append((det.latitude, det.longitude))

    facility_updates: List[Dict[str, Any]] = []
    for fac in facilities:
        if hazard_points:
            nearest = min(geodesic_distance_km(fac.latitude, fac.longitude, hlat, hlon) for hlat, hlon in hazard_points)
            fac.distance_to_nearest_hazard_km = round(nearest, 3)
            facility_updates.append({"facility_id": fac.id, "name": fac.name, "nearest_hazard_km": fac.distance_to_nearest_hazard_km})

    db.commit()

    ungeoref_files = [f.original_filename for f in files if not f.georeferenced and f.file_category in ("image", "geotiff", "video")]
    validated_gcps = [g for g in geo_records if g.record_type == "gcp_validation" and g.positional_error_m is not None]

    return AgentStepResult(
        agent_name="GeospatialAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output={
            "georeferenced_detections": sum(1 for d in detections if d.georeferenced),
            "ungeoreferenced_detections": sum(1 for d in detections if not d.georeferenced),
            "ungeoreferenced_media_files": ungeoref_files,
            "facilities_evaluated": len(facilities),
            "facility_hazard_proximities": facility_updates,
            "gcp_validation_samples": len(validated_gcps),
            "ten_meter_target_note": (
                "GCP validation samples available."
                if validated_gcps
                else "No GCP ground-truth validation samples supplied; 10m accuracy NOT claimed."
            ),
        },
    )
