"""Road accessibility, blockage reporting, and critical facility management routes."""

import csv
import io
import json
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.database.database import get_db
from app.database.models import CriticalFacility, Disaster, RoadBlockage, RoadSegment
from app.database.schemas import (
    CriticalFacilityCreate,
    CriticalFacilityRead,
    CriticalFacilityStatusUpdate,
    RoadBlockageCreate,
    RoadBlockageRead,
    RoadSegmentRead,
)
from app.utils.error_handling import AerisError, ensure_found
from app.utils.validation import validate_lat_lon

router = APIRouter(prefix="/api", tags=["Roads & Facilities"])


@router.get("/roads/segments", response_model=List[RoadSegmentRead])
def list_road_segments(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(RoadSegment)
    if disaster_id is not None:
        q = q.filter(RoadSegment.disaster_id == disaster_id)
    return q.order_by(RoadSegment.id.asc()).all()


@router.get("/roads/blockages", response_model=List[RoadBlockageRead])
def list_road_blockages(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(RoadBlockage)
    if disaster_id is not None:
        q = q.filter(RoadBlockage.disaster_id == disaster_id)
    return q.order_by(RoadBlockage.observed_at.desc()).all()


@router.post("/roads/blockages", response_model=RoadBlockageRead, status_code=201)
def report_road_blockage(payload: RoadBlockageCreate, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    validate_lat_lon(payload.latitude, payload.longitude)
    blk = RoadBlockage(
        disaster_id=disaster.id,
        segment_id=payload.segment_id,
        road_name=payload.road_name,
        blockage_type=payload.blockage_type,
        severity=payload.severity,
        latitude=payload.latitude,
        longitude=payload.longitude,
        source="MANUAL_REPORT",
        confidence=payload.confidence,
        notes=payload.notes,
        verification_status="unverified",
        is_demo=disaster.is_demo,
        provenance="MANUALLY_ASSIGNED",
    )
    db.add(blk)
    db.commit()
    db.refresh(blk)
    return blk


@router.get("/facilities", response_model=List[CriticalFacilityRead])
def list_facilities(
    disaster_id: Optional[int] = Query(default=None),
    facility_type: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(CriticalFacility)
    if disaster_id is not None:
        q = q.filter(CriticalFacility.disaster_id == disaster_id)
    if facility_type:
        q = q.filter(CriticalFacility.facility_type == facility_type)
    if search:
        q = q.filter(CriticalFacility.name.ilike(f"%{search}%"))
    return q.order_by(CriticalFacility.id.asc()).all()


@router.post("/facilities", response_model=CriticalFacilityRead, status_code=201)
def create_facility(payload: CriticalFacilityCreate, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    validate_lat_lon(payload.latitude, payload.longitude)
    fac = CriticalFacility(
        disaster_id=disaster.id,
        name=payload.name,
        facility_type=payload.facility_type.lower(),
        latitude=payload.latitude,
        longitude=payload.longitude,
        operational_status=payload.operational_status,
        capacity=payload.capacity,
        contact_info=payload.contact_info,
        notes=payload.notes,
        verification_status="unverified",
        is_demo=disaster.is_demo,
        provenance="MANUALLY_ASSIGNED",
    )
    db.add(fac)
    db.commit()
    db.refresh(fac)
    return fac


@router.patch("/facilities/{facility_id}", response_model=CriticalFacilityRead)
def update_facility_status(facility_id: int, payload: CriticalFacilityStatusUpdate, db: Session = Depends(get_db)):
    fac = ensure_found(db.query(CriticalFacility).filter(CriticalFacility.id == facility_id).first(), "CriticalFacility", facility_id)
    fac.operational_status = payload.operational_status
    fac.verification_status = payload.verification_status
    if payload.notes is not None:
        fac.notes = payload.notes
    fac.provenance = "HUMAN_VERIFIED"
    db.commit()
    db.refresh(fac)
    return fac


@router.post("/facilities/import", status_code=201)
async def import_facilities(
    disaster_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Import critical facilities from a CSV or GeoJSON file. Imported records default to unverified."""
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    raw = await file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AerisError(f"Facility import file must be UTF-8 encoded: {exc}", status_code=400, code="INVALID_ENCODING")

    fname = (file.filename or "").lower()
    created: List[CriticalFacilityRead] = []

    if fname.endswith(".geojson") or fname.endswith(".json"):
        try:
            data = json.loads(text)
            features = data.get("features") if isinstance(data, dict) else None
            if not isinstance(features, list):
                raise ValueError("GeoJSON must contain a 'features' list.")
        except Exception as exc:
            raise AerisError(f"Invalid GeoJSON facility file: {exc}", status_code=400, code="INVALID_GEOJSON")

        for feat in features:
            geom = feat.get("geometry") or {}
            props = feat.get("properties") or {}
            coords = geom.get("coordinates") or []
            if geom.get("type") != "Point" or len(coords) < 2:
                continue
            lon, lat = float(coords[0]), float(coords[1])
            validate_lat_lon(lat, lon)
            fac = CriticalFacility(
                disaster_id=disaster.id,
                name=str(props.get("name") or "Imported Facility")[:200],
                facility_type=str(props.get("facility_type") or props.get("type") or "other").lower()[:64],
                latitude=lat,
                longitude=lon,
                operational_status="unverified",
                capacity=int(props["capacity"]) if props.get("capacity") is not None else None,
                notes=str(props.get("notes") or "Imported via GeoJSON"),
                verification_status="unverified",
                is_demo=disaster.is_demo,
                provenance="DIRECT_OBSERVATION",
            )
            db.add(fac)
            db.flush()
            created.append(CriticalFacilityRead.model_validate(fac))
    elif fname.endswith(".csv"):
        reader = csv.DictReader(io.StringIO(text))
        for row in reader:
            try:
                lat = float(row.get("latitude") or row.get("lat") or "")
                lon = float(row.get("longitude") or row.get("lon") or "")
                validate_lat_lon(lat, lon)
            except Exception:
                continue
            fac = CriticalFacility(
                disaster_id=disaster.id,
                name=str(row.get("name") or "Imported Facility")[:200],
                facility_type=str(row.get("facility_type") or row.get("type") or "other").lower()[:64],
                latitude=lat,
                longitude=lon,
                operational_status="unverified",
                capacity=int(row["capacity"]) if row.get("capacity") else None,
                notes=str(row.get("notes") or "Imported via CSV"),
                verification_status="unverified",
                is_demo=disaster.is_demo,
                provenance="DIRECT_OBSERVATION",
            )
            db.add(fac)
            db.flush()
            created.append(CriticalFacilityRead.model_validate(fac))
    else:
        raise AerisError("Only .csv, .geojson, or .json files are supported for facility import.", status_code=400, code="UNSUPPORTED_FORMAT")

    db.commit()
    return {"imported_count": len(created), "facilities": [c.model_dump() for c in created]}
