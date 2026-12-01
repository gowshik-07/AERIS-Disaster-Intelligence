"""File upload, validation, safe ZIP ingestion, image preview, and manual georeferencing routes."""

import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.database import get_db
from app.database.models import Detection, Disaster, GeoRecord, UploadedFile
from app.database.schemas import ManualGeorefAssign, UploadedFileRead
from app.services.georeferencing import extract_geotiff_georeferencing, extract_image_georeferencing
from app.utils.error_handling import AerisError, ensure_found
from app.utils.validation import (
    classify_extension,
    compute_sha256,
    safe_extract_zip,
    sanitize_filename,
    validate_magic_bytes,
    validate_mime,
    validate_upload_size,
)

router = APIRouter(prefix="/api", tags=["Upload & Files"])


def _store_single_file(
    db: Session,
    disaster: Disaster,
    orig_name: str,
    raw_bytes: bytes,
    content_type: Optional[str],
    upload_dir: Path,
) -> UploadedFile:
    settings = get_settings()
    safe_name = sanitize_filename(orig_name)
    ext, category = classify_extension(safe_name)
    validate_mime(category, content_type)
    validate_upload_size(
        category,
        len(raw_bytes),
        settings.max_image_upload_mb,
        settings.max_video_upload_mb,
        settings.max_archive_upload_mb,
    )
    validate_magic_bytes(category, ext, raw_bytes)

    sha = compute_sha256(raw_bytes)
    dup = (
        db.query(UploadedFile)
        .filter(UploadedFile.disaster_id == disaster.id, UploadedFile.sha256_hash == sha)
        .first()
    )
    if dup is not None:
        raise AerisError(
            f"Duplicate file detected: '{orig_name}' matches existing upload '{dup.original_filename}' (id={dup.id}).",
            status_code=409,
            code="DUPLICATE_FILE",
        )

    stored_name = f"d{disaster.id}_{uuid.uuid4().hex[:10]}_{safe_name}"
    target_path = (upload_dir / stored_name).resolve()
    if not str(target_path).startswith(str(upload_dir.resolve())):
        raise AerisError("Resolved path escaped upload directory.", status_code=400, code="PATH_TRAVERSAL")
    target_path.write_bytes(raw_bytes)

    georef = False
    crs = None
    lat = None
    lon = None
    unc = None
    meta = {}

    if category == "image":
        geo = extract_image_georeferencing(target_path)
        meta["exif_geo"] = geo
        if geo["georeferenced"]:
            georef, crs, lat, lon, unc = True, geo["crs"], geo["center_lat"], geo["center_lon"], geo["coordinate_uncertainty_m"]
    elif category == "geotiff":
        geo = extract_geotiff_georeferencing(target_path)
        meta["geotiff_geo"] = geo
        if geo["georeferenced"]:
            georef, crs, lat, lon, unc = True, geo["crs"], geo["center_lat"], geo["center_lon"], geo["coordinate_uncertainty_m"]

    uf = UploadedFile(
        disaster_id=disaster.id,
        original_filename=safe_name,
        stored_filename=stored_name,
        file_path=str(target_path),
        file_category=category,
        mime_type=content_type,
        file_size_bytes=len(raw_bytes),
        sha256_hash=sha,
        upload_status="UPLOADED",
        processing_status="PENDING",
        processing_progress=0,
        georeferenced=georef,
        crs=crs,
        center_lat=lat,
        center_lon=lon,
        coordinate_uncertainty_m=unc,
        metadata_json=meta,
        is_demo=disaster.is_demo,
        provenance="SIMULATED" if disaster.is_demo else "DIRECT_OBSERVATION",
    )
    db.add(uf)
    db.commit()
    db.refresh(uf)

    if georef and lat is not None and lon is not None:
        db.add(GeoRecord(
            disaster_id=disaster.id,
            file_id=uf.id,
            record_type="geotiff_bounds" if category == "geotiff" else "exif_gps",
            label=safe_name,
            latitude=lat,
            longitude=lon,
            crs=crs or "EPSG:4326",
            uncertainty_m=unc,
            is_demo=disaster.is_demo,
            provenance="SIMULATED" if disaster.is_demo else "DIRECT_OBSERVATION",
        ))
        db.commit()

    return uf


@router.post("/upload", status_code=201)
async def upload_files(
    disaster_id: int = Form(...),
    files: List[UploadFile] = File(...),
    db: Session = Depends(get_db),
):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_records: List[UploadedFileRead] = []
    errors: List[dict] = []

    for f in files:
        try:
            raw = await f.read()
            safe_name = sanitize_filename(f.filename or "")
            _, cat = classify_extension(safe_name)

            if cat == "archive":
                validate_mime("archive", f.content_type)
                validate_upload_size(
                    "archive",
                    len(raw),
                    settings.max_image_upload_mb,
                    settings.max_video_upload_mb,
                    settings.max_archive_upload_mb,
                )
                validate_magic_bytes("archive", ".zip", raw)
                tmp_zip = upload_dir / f"tmp_{uuid.uuid4().hex[:8]}_{safe_name}"
                tmp_zip.write_bytes(raw)
                try:
                    extract_dir = upload_dir / f"extracted_{uuid.uuid4().hex[:8]}"
                    extracted_paths = safe_extract_zip(tmp_zip, extract_dir)
                    for ep in extracted_paths:
                        try:
                            rec = _store_single_file(db, disaster, ep.name, ep.read_bytes(), None, upload_dir)
                            stored_records.append(UploadedFileRead.model_validate(rec))
                        except AerisError as inner_exc:
                            errors.append({"filename": ep.name, "code": inner_exc.code, "message": inner_exc.message})
                finally:
                    if tmp_zip.exists():
                        tmp_zip.unlink()
            else:
                rec = _store_single_file(db, disaster, f.filename or "", raw, f.content_type, upload_dir)
                stored_records.append(UploadedFileRead.model_validate(rec))
        except AerisError as exc:
            errors.append({"filename": f.filename, "code": exc.code, "message": exc.message})

    if not stored_records and errors:
        # Return first validation error cleanly with 400/409/413
        first = errors[0]
        status_code = 409 if first["code"] == "DUPLICATE_FILE" else (413 if first["code"] == "FILE_TOO_LARGE" else 400)
        raise AerisError(first["message"], status_code=status_code, code=first["code"])

    return {"uploaded": [r.model_dump() for r in stored_records], "errors": errors}


@router.get("/files", response_model=List[UploadedFileRead])
def list_files(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(UploadedFile)
    if disaster_id is not None:
        q = q.filter(UploadedFile.disaster_id == disaster_id)
    return q.order_by(UploadedFile.created_at.desc()).all()


@router.get("/files/{file_id}", response_model=UploadedFileRead)
def get_file(file_id: int, db: Session = Depends(get_db)):
    uf = ensure_found(db.query(UploadedFile).filter(UploadedFile.id == file_id).first(), "UploadedFile", file_id)
    return uf


@router.get("/files/{file_id}/preview")
def preview_file(file_id: int, db: Session = Depends(get_db)):
    uf = ensure_found(db.query(UploadedFile).filter(UploadedFile.id == file_id).first(), "UploadedFile", file_id)
    path = Path(uf.file_path)
    if not path.exists():
        raise AerisError("Source file no longer exists on disk.", status_code=404, code="FILE_MISSING")
    return FileResponse(path=str(path), media_type=uf.mime_type or "application/octet-stream", filename=uf.original_filename)


@router.get("/files/{file_id}/annotated")
def get_annotated_file(file_id: int, download: bool = Query(default=False), db: Session = Depends(get_db)):
    uf = ensure_found(db.query(UploadedFile).filter(UploadedFile.id == file_id).first(), "UploadedFile", file_id)
    if not uf.annotated_path or not Path(uf.annotated_path).exists():
        raise AerisError("Annotated output has not been generated for this file yet.", status_code=404, code="ANNOTATED_MISSING")
    headers = {"Content-Disposition": f'attachment; filename="annotated_{uf.original_filename}.png"'} if download else {}
    return FileResponse(path=uf.annotated_path, media_type="image/png", headers=headers)


@router.post("/files/{file_id}/georeference", response_model=UploadedFileRead)
def assign_manual_georeference(file_id: int, payload: ManualGeorefAssign, db: Session = Depends(get_db)):
    """Manually assign WGS84 coordinates to an unreferenced file (clearly labelled MANUALLY_ASSIGNED)."""
    uf = ensure_found(db.query(UploadedFile).filter(UploadedFile.id == file_id).first(), "UploadedFile", file_id)
    uf.georeferenced = True
    uf.crs = "EPSG:4326"
    uf.center_lat = payload.latitude
    uf.center_lon = payload.longitude
    uf.coordinate_uncertainty_m = payload.uncertainty_m
    uf.provenance = "MANUALLY_ASSIGNED"
    uf.metadata_json = {**(uf.metadata_json or {}), "manual_georef_notes": payload.notes}

    # Update detections linked to this file that had no coordinates
    dets = db.query(Detection).filter(Detection.file_id == uf.id).all()
    for d in dets:
        if not d.georeferenced:
            d.georeferenced = True
            d.latitude = payload.latitude
            d.longitude = payload.longitude
            d.crs = "EPSG:4326"
            d.coordinate_uncertainty_m = payload.uncertainty_m

    db.add(GeoRecord(
        disaster_id=uf.disaster_id,
        file_id=uf.id,
        record_type="manual_assignment",
        label=f"Manual coords for {uf.original_filename}",
        latitude=payload.latitude,
        longitude=payload.longitude,
        crs="EPSG:4326",
        uncertainty_m=payload.uncertainty_m,
        metadata_json={"notes": payload.notes},
        is_demo=uf.is_demo,
        provenance="MANUALLY_ASSIGNED",
    ))
    db.commit()
    db.refresh(uf)
    return uf
