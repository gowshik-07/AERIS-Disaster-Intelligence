"""GeoJSON and CSV export builders ensuring strict geospatial and provenance integrity."""

import csv
import io
import math
from datetime import datetime, timezone
from typing import Any, Dict, List

from app.database.models import (
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    Resource,
    RoadBlockage,
)


def _valid_coord(lat: Any, lon: Any) -> bool:
    if lat is None or lon is None:
        return False
    try:
        flat, flon = float(lat), float(lon)
    except (TypeError, ValueError):
        return False
    return math.isfinite(flat) and math.isfinite(flon) and (-90.0 <= flat <= 90.0) and (-180.0 <= flon <= 180.0)


def build_geojson_export(
    disaster: Disaster,
    detections: List[Detection],
    damages: List[DamageAssessment],
    zones: List[PriorityZone],
    facilities: List[CriticalFacility],
    blockages: List[RoadBlockage],
) -> Dict[str, Any]:
    """Build a valid RFC 7946 GeoJSON FeatureCollection excluding ungeoreferenced records."""
    features: List[Dict[str, Any]] = []
    omitted_ungeoreferenced = 0

    for d in detections:
        if not d.georeferenced or not _valid_coord(d.latitude, d.longitude):
            omitted_ungeoreferenced += 1
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(d.longitude), float(d.latitude)]},
            "properties": {
                "record_category": "detection",
                "id": d.id,
                "object_class": d.label,
                "confidence": d.confidence,
                "model_name": d.model_name,
                "model_mode": d.model_mode,
                "crs": d.crs or "EPSG:4326",
                "coordinate_uncertainty_m": d.coordinate_uncertainty_m,
                "verification_status": d.verification_status,
                "source": d.provenance,
                "is_demo": d.is_demo,
                "timestamp": d.created_at.isoformat() if d.created_at else None,
            },
        })

    for dmg in damages:
        if not dmg.georeferenced or not _valid_coord(dmg.latitude, dmg.longitude):
            omitted_ungeoreferenced += 1
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(dmg.longitude), float(dmg.latitude)]},
            "properties": {
                "record_category": "damage_assessment",
                "id": dmg.id,
                "asset_type": dmg.asset_type,
                "asset_name": dmg.asset_name,
                "damage_class": dmg.reviewed_damage_level or dmg.damage_level,
                "original_damage_class": dmg.damage_level,
                "confidence": dmg.confidence,
                "uncertainty": dmg.uncertainty,
                "model_used": dmg.model_used,
                "verification_status": dmg.verification_status,
                "source": dmg.provenance,
                "is_demo": dmg.is_demo,
                "timestamp": dmg.created_at.isoformat() if dmg.created_at else None,
            },
        })

    for z in zones:
        if not _valid_coord(z.latitude, z.longitude):
            continue
        eff_score = z.manual_override_score if z.manual_override_score is not None else z.priority_score
        eff_level = z.manual_override_level or z.priority_level
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(z.longitude), float(z.latitude)]},
            "properties": {
                "record_category": "priority_zone",
                "id": z.id,
                "zone_code": z.zone_code,
                "name": z.name,
                "priority_score": eff_score,
                "priority_level": eff_level,
                "confidence": z.confidence,
                "uncertainty": z.uncertainty,
                "requires_verification": z.requires_verification,
                "verification_status": z.verification_status,
                "source": z.provenance,
                "is_demo": z.is_demo,
                "timestamp": z.updated_at.isoformat() if z.updated_at else None,
            },
        })

    for fac in facilities:
        if not _valid_coord(fac.latitude, fac.longitude):
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(fac.longitude), float(fac.latitude)]},
            "properties": {
                "record_category": "critical_facility",
                "id": fac.id,
                "name": fac.name,
                "facility_type": fac.facility_type,
                "operational_status": fac.operational_status,
                "verification_status": fac.verification_status,
                "source": fac.provenance,
                "is_demo": fac.is_demo,
                "timestamp": fac.updated_at.isoformat() if fac.updated_at else None,
            },
        })

    for blk in blockages:
        if not _valid_coord(blk.latitude, blk.longitude):
            continue
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [float(blk.longitude), float(blk.latitude)]},
            "properties": {
                "record_category": "road_blockage",
                "id": blk.id,
                "road_name": blk.road_name,
                "blockage_type": blk.blockage_type,
                "severity": blk.severity,
                "confidence": blk.confidence,
                "verification_status": blk.verification_status,
                "source": blk.provenance,
                "is_demo": blk.is_demo,
                "timestamp": blk.observed_at.isoformat() if blk.observed_at else None,
            },
        })

    return {
        "type": "FeatureCollection",
        "metadata": {
            "system": "AERIS",
            "disaster_id": disaster.id,
            "disaster_name": disaster.name,
            "is_demo": disaster.is_demo,
            "data_disclaimer": (
                "SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS."
                if disaster.is_demo
                else "Operational/uploaded analysis records; verify unverified items before action."
            ),
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "feature_count": len(features),
            "omitted_ungeoreferenced_count": omitted_ungeoreferenced,
        },
        "features": features,
    }


def build_csv_export(
    disaster: Disaster,
    detections: List[Detection],
    damages: List[DamageAssessment],
    zones: List[PriorityZone],
    facilities: List[CriticalFacility],
    resources: List[Resource],
) -> str:
    """Build a unified, cleanly typed CSV export of disaster intelligence records."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "disaster_id",
        "is_demo",
        "record_type",
        "record_id",
        "name_or_label",
        "category_or_level",
        "confidence",
        "priority_score",
        "georeferenced",
        "latitude",
        "longitude",
        "crs",
        "verification_status",
        "provenance",
        "timestamp",
        "notes",
    ])

    for d in detections:
        writer.writerow([
            disaster.id,
            disaster.is_demo,
            "detection",
            d.id,
            d.label,
            d.model_mode,
            d.confidence,
            "",
            d.georeferenced,
            d.latitude if d.georeferenced else "",
            d.longitude if d.georeferenced else "",
            d.crs or "",
            d.verification_status,
            d.provenance,
            d.created_at.isoformat() if d.created_at else "",
            f"model={d.model_name}",
        ])

    for dmg in damages:
        writer.writerow([
            disaster.id,
            disaster.is_demo,
            "damage_assessment",
            dmg.id,
            dmg.asset_name,
            dmg.reviewed_damage_level or dmg.damage_level,
            dmg.confidence,
            "",
            dmg.georeferenced,
            dmg.latitude if dmg.georeferenced else "",
            dmg.longitude if dmg.georeferenced else "",
            dmg.crs or "",
            dmg.verification_status,
            dmg.provenance,
            dmg.created_at.isoformat() if dmg.created_at else "",
            dmg.evidence_summary,
        ])

    for z in zones:
        eff_score = z.manual_override_score if z.manual_override_score is not None else z.priority_score
        eff_level = z.manual_override_level or z.priority_level
        writer.writerow([
            disaster.id,
            disaster.is_demo,
            "priority_zone",
            z.id,
            z.name,
            eff_level,
            z.confidence,
            eff_score,
            True,
            z.latitude,
            z.longitude,
            "EPSG:4326",
            z.verification_status,
            z.provenance,
            z.updated_at.isoformat() if z.updated_at else "",
            z.recommended_action,
        ])

    for fac in facilities:
        writer.writerow([
            disaster.id,
            disaster.is_demo,
            "critical_facility",
            fac.id,
            fac.name,
            f"{fac.facility_type}:{fac.operational_status}",
            "",
            "",
            True,
            fac.latitude,
            fac.longitude,
            "EPSG:4326",
            fac.verification_status,
            fac.provenance,
            fac.updated_at.isoformat() if fac.updated_at else "",
            fac.notes,
        ])

    for res in resources:
        writer.writerow([
            disaster.id,
            disaster.is_demo,
            "resource",
            res.id,
            res.name,
            f"{res.resource_type}:{res.availability_status}",
            "",
            "",
            True,
            res.latitude,
            res.longitude,
            "EPSG:4326",
            "n/a",
            res.provenance,
            res.updated_at.isoformat() if res.updated_at else "",
            f"avail={res.available_quantity}/{res.quantity} {res.unit}",
        ])

    return buf.getvalue()
