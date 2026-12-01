"""H. Verification Agent — consistency checks, uncertainty audit, and unsupported-claim prevention."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import (
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    ResourceAssignment,
    RoadBlockage,
    UploadedFile,
)


def run_verification_agent(db: Session, disaster: Disaster) -> AgentStepResult:
    """Audit all outputs for missing geospatial info, unverified predictions, and inconsistencies."""
    files = db.query(UploadedFile).filter(UploadedFile.disaster_id == disaster.id).all()
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    assignments = db.query(ResourceAssignment).filter(ResourceAssignment.disaster_id == disaster.id).all()

    warnings: List[str] = []
    blockers: List[str] = []

    ungeoref_files = [f.original_filename for f in files if not f.georeferenced and f.file_category in ("image", "geotiff", "video")]
    if ungeoref_files:
        warnings.append(
            f"{len(ungeoref_files)} media file(s) lack geographic coordinates; detections remain non-georeferenced."
        )

    unverified_damages = sum(1 for d in damages if d.verification_status == "unverified")
    if unverified_damages > 0:
        warnings.append(
            f"{unverified_damages} damage assessment(s) are unverified heuristic/model outputs requiring operator review."
        )

    unconfirmed_blockages = sum(1 for b in blockages if b.verification_status == "unverified")
    if unconfirmed_blockages > 0:
        warnings.append(
            f"{unconfirmed_blockages} road blockage report(s) are unconfirmed; routes treat them as uncertain."
        )

    high_uncertainty_zones = [z.name for z in zones if z.requires_verification]
    if high_uncertainty_zones:
        warnings.append(
            f"{len(high_uncertainty_zones)} priority zone(s) flagged for active verification due to missing factors or high uncertainty."
        )

    if disaster.is_demo:
        warnings.append("SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.")

    if not files and not detections and not zones:
        blockers.append("No data files, detections, or priority zones present for assessment.")

    # Consistency check: ensure no assignment uses invalid/negative quantity
    for a in assignments:
        if a.allocated_quantity <= 0:
            blockers.append(f"Invalid assignment quantity on assignment id={a.id}.")

    output: Dict[str, Any] = {
        "consistent": len(blockers) == 0,
        "blockers": blockers,
        "warnings": warnings,
        "human_review_required": True,
        "counts": {
            "files": len(files),
            "detections": len(detections),
            "damages": len(damages),
            "zones": len(zones),
            "assignments": len(assignments),
        },
    }
    return AgentStepResult(
        agent_name="VerificationAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output=output,
    )
