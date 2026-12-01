"""B. Vision Analysis Agent — runs YOLO or OpenCV fallback on images and sampled video frames."""

from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.config import get_settings
from app.database.models import Detection, UploadedFile
from app.services.georeferencing import pixel_to_geotiff_wgs84
from app.services.image_processing import get_vision_runtime_status, run_object_detection_on_image
from app.services.video_processing import analyze_video_frames


def run_vision_agent(
    db: Session,
    disaster_id: int,
    job_id: int,
    files: List[UploadedFile],
) -> AgentStepResult:
    """Analyze uploaded images, GeoTIFFs, and videos; store Detection rows honestly."""
    settings = get_settings()
    processed_dir = Path(settings.processed_dir)
    processed_dir.mkdir(parents=True, exist_ok=True)

    runtime = get_vision_runtime_status()
    created_detections: List[Detection] = []
    processed_files: List[Dict[str, Any]] = []
    modes_used = set()

    for uf in files:
        if uf.file_category not in ("image", "geotiff", "video"):
            continue
        src_path = Path(uf.file_path)
        if not src_path.exists():
            continue

        uf.processing_status = "PROCESSING"
        uf.processing_progress = 30
        db.commit()

        try:
            if uf.file_category in ("image", "geotiff"):
                res = run_object_detection_on_image(src_path, processed_dir)
                uf.annotated_path = res["annotated_image_path"]
                modes_used.add(res["model_mode"])

                for d in res["detections"]:
                    det_lat = None
                    det_lon = None
                    det_georef = False
                    det_crs = None
                    det_unc = None

                    if uf.file_category == "geotiff" and uf.georeferenced:
                        cx = (d["bbox"][0] + d["bbox"][2]) / 2.0
                        cy = (d["bbox"][1] + d["bbox"][3]) / 2.0
                        pt = pixel_to_geotiff_wgs84(src_path, cx, cy)
                        if pt is not None:
                            det_lat, det_lon = pt
                            det_georef = True
                            det_crs = "EPSG:4326"
                            det_unc = uf.coordinate_uncertainty_m
                    elif uf.georeferenced and uf.center_lat is not None and uf.center_lon is not None:
                        # Image has EXIF GPS / manual center assignment, NOT pixel-level orthorectification
                        det_lat = uf.center_lat
                        det_lon = uf.center_lon
                        det_georef = True
                        det_crs = uf.crs or "EPSG:4326"
                        det_unc = max(uf.coordinate_uncertainty_m or 25.0, 25.0)

                    det_row = Detection(
                        disaster_id=disaster_id,
                        file_id=uf.id,
                        job_id=job_id,
                        label=d["label"],
                        confidence=d["confidence"],
                        bbox_x1=d["bbox"][0],
                        bbox_y1=d["bbox"][1],
                        bbox_x2=d["bbox"][2],
                        bbox_y2=d["bbox"][3],
                        annotated_image_path=res["annotated_image_path"],
                        model_name=res["model_name"],
                        model_mode=res["model_mode"],
                        georeferenced=det_georef,
                        latitude=det_lat,
                        longitude=det_lon,
                        crs=det_crs,
                        coordinate_uncertainty_m=det_unc,
                        is_demo=uf.is_demo,
                        provenance="SIMULATED" if uf.is_demo else "MODEL_PREDICTION",
                    )
                    db.add(det_row)
                    created_detections.append(det_row)

                uf.processing_status = "COMPLETED"
                uf.processing_progress = 100
                processed_files.append({
                    "file_id": uf.id,
                    "filename": uf.original_filename,
                    "detection_count": len(res["detections"]),
                    "model_mode": res["model_mode"],
                })

            elif uf.file_category == "video":
                vres = analyze_video_frames(src_path, processed_dir)
                modes_used.add(vres["model_mode"])
                if vres["sampled_frames"]:
                    uf.annotated_path = vres["sampled_frames"][0]["annotated_image_path"]
                uf.metadata_json = {**(uf.metadata_json or {}), "video_analysis": vres}

                for d in vres["detections"]:
                    det_row = Detection(
                        disaster_id=disaster_id,
                        file_id=uf.id,
                        job_id=job_id,
                        label=d["label"],
                        confidence=d["confidence"],
                        bbox_x1=d["bbox"][0],
                        bbox_y1=d["bbox"][1],
                        bbox_x2=d["bbox"][2],
                        bbox_y2=d["bbox"][3],
                        frame_index=d["frame_index"],
                        frame_timestamp_sec=d["frame_timestamp_sec"],
                        annotated_image_path=d["annotated_image_path"],
                        model_name=vres["model_name"],
                        model_mode=vres["model_mode"],
                        georeferenced=bool(uf.georeferenced and uf.center_lat is not None),
                        latitude=uf.center_lat if uf.georeferenced else None,
                        longitude=uf.center_lon if uf.georeferenced else None,
                        crs=uf.crs if uf.georeferenced else None,
                        coordinate_uncertainty_m=uf.coordinate_uncertainty_m if uf.georeferenced else None,
                        is_demo=uf.is_demo,
                        provenance="SIMULATED" if uf.is_demo else "MODEL_PREDICTION",
                    )
                    db.add(det_row)
                    created_detections.append(det_row)

                uf.processing_status = "COMPLETED"
                uf.processing_progress = 100
                processed_files.append({
                    "file_id": uf.id,
                    "filename": uf.original_filename,
                    "sampled_frames": vres["sampled_frame_count"],
                    "detection_count": len(vres["detections"]),
                    "model_mode": vres["model_mode"],
                })
        except Exception as exc:
            uf.processing_status = "FAILED"
            uf.error_message = str(exc)

    db.commit()

    exec_mode = "FALLBACK" if runtime["fallback_active"] else "MODEL_INFERENCE"
    return AgentStepResult(
        agent_name="VisionAnalysisAgent",
        status="COMPLETED",
        execution_mode=exec_mode,
        output={
            "runtime": runtime,
            "files_analyzed": processed_files,
            "detections_created": len(created_detections),
            "modes_used": sorted(modes_used),
        },
    )
