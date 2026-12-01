"""A. Data Intake Agent — validates files, extracts metadata, checks georeferencing."""

from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import Disaster, UploadedFile
from app.services.georeferencing import extract_geotiff_georeferencing, extract_image_georeferencing


def run_intake_agent(db: Session, disaster: Disaster, files: List[UploadedFile]) -> AgentStepResult:
    """Inspect uploaded files, refresh geospatial metadata if needed, and flag missing info."""
    validated_ids: List[int] = []
    missing_info: List[str] = []
    georef_count = 0
    media_files = 0
    tabular_files = 0

    for uf in files:
        path = Path(uf.file_path)
        if not path.exists():
            uf.processing_status = "FAILED"
            uf.error_message = "Source file missing from storage."
            missing_info.append(f"File '{uf.original_filename}' missing on disk.")
            continue

        if uf.file_category in ("image", "geotiff", "video"):
            media_files += 1
        else:
            tabular_files += 1

        if uf.file_category == "image" and not uf.georeferenced:
            geo = extract_image_georeferencing(path)
            uf.metadata_json = {**(uf.metadata_json or {}), "exif_geo": geo}
            if geo["georeferenced"]:
                uf.georeferenced = True
                uf.crs = geo["crs"]
                uf.center_lat = geo["center_lat"]
                uf.center_lon = geo["center_lon"]
                uf.coordinate_uncertainty_m = geo["coordinate_uncertainty_m"]
            else:
                missing_info.append(f"Image '{uf.original_filename}' lacks EXIF GPS coordinates.")

        elif uf.file_category == "geotiff" and not uf.georeferenced:
            geo = extract_geotiff_georeferencing(path)
            uf.metadata_json = {**(uf.metadata_json or {}), "geotiff_geo": geo}
            if geo["georeferenced"]:
                uf.georeferenced = True
                uf.crs = geo["crs"]
                uf.center_lat = geo["center_lat"]
                uf.center_lon = geo["center_lon"]
                uf.coordinate_uncertainty_m = geo["coordinate_uncertainty_m"]
            else:
                missing_info.append(f"GeoTIFF '{uf.original_filename}': {geo['reason']}")

        if uf.georeferenced:
            georef_count += 1
        validated_ids.append(uf.id)

    db.commit()

    output: Dict[str, Any] = {
        "total_files": len(files),
        "validated_file_ids": validated_ids,
        "media_files": media_files,
        "tabular_files": tabular_files,
        "georeferenced_files": georef_count,
        "missing_information": missing_info,
        "disaster_has_coordinates": disaster.center_lat is not None and disaster.center_lon is not None,
    }
    return AgentStepResult(
        agent_name="DataIntakeAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output=output,
    )
