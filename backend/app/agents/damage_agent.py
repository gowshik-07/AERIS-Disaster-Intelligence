"""C. Damage Assessment Agent — evaluates flood/infrastructure visual indicators with full limitation disclosure."""

from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import DamageAssessment, Detection, UploadedFile
from app.services.damage_assessment import assess_image_damage


def run_damage_agent(
    db: Session,
    disaster_id: int,
    files: List[UploadedFile],
) -> AgentStepResult:
    """Assess uploaded imagery using the damage integration interface without misrepresenting YOLO."""
    created: List[Dict[str, Any]] = []

    for uf in files:
        if uf.file_category not in ("image", "geotiff"):
            continue
        path = Path(uf.file_path)
        if not path.exists():
            continue

        file_dets = db.query(Detection).filter(Detection.file_id == uf.id).all()
        det_dicts = [{"label": d.label, "confidence": d.confidence} for d in file_dets]
        res = assess_image_damage(path, asset_name=f"Sector ({uf.original_filename})", detections=det_dicts)

        dmg = DamageAssessment(
            disaster_id=disaster_id,
            file_id=uf.id,
            asset_type=res["asset_type"],
            asset_name=res["asset_name"],
            damage_level=res["damage_level"],
            confidence=res["confidence"],
            uncertainty=res["uncertainty"],
            model_used=res["model_used"],
            model_capabilities=res["model_capabilities"],
            model_limitations=res["model_limitations"],
            evidence_summary=res["evidence_summary"],
            latitude=uf.center_lat if uf.georeferenced else None,
            longitude=uf.center_lon if uf.georeferenced else None,
            georeferenced=bool(uf.georeferenced and uf.center_lat is not None),
            crs=uf.crs if uf.georeferenced else None,
            is_demo=uf.is_demo,
            provenance="SIMULATED" if uf.is_demo else res["provenance"],
            verification_status="unverified",
        )
        db.add(dmg)
        db.flush()
        created.append({
            "damage_id": dmg.id,
            "asset_name": dmg.asset_name,
            "damage_level": dmg.damage_level,
            "confidence": dmg.confidence,
            "model_used": dmg.model_used,
            "georeferenced": dmg.georeferenced,
        })

    db.commit()

    return AgentStepResult(
        agent_name="DamageAssessmentAgent",
        status="COMPLETED",
        execution_mode="FALLBACK",
        output={
            "assessments_created": len(created),
            "records": created,
            "note": "Heuristic indicators require human verification before operational classification.",
        },
    )
