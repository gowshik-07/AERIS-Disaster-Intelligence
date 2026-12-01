"""Synthetic flood demonstration scenario seeder & isolated reset utility."""

import hashlib
from pathlib import Path
from typing import Dict, Tuple

import cv2
import numpy as np
from sqlalchemy.orm import Session

from app.agents.orchestrator import create_or_reuse_analysis_job, execute_analysis_pipeline
from app.config import get_settings
from app.database.models import (
    CriticalFacility,
    Disaster,
    GeoRecord,
    PriorityZone,
    Resource,
    RoadBlockage,
    RoadSegment,
    UploadedFile,
)


DEMO_DISASTER_NAME = "SIMULATED: Kaveri Delta Monsoon Flood Scenario"
DEMO_DISCLAIMER = "SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS."


def _generate_synthetic_aerial_png(path: Path, variant: int) -> Tuple[int, str]:
    """Generate a deterministic synthetic aerial flood PNG (640x420) for demo CV & heuristic analysis."""
    w, h = 640, 420
    img = np.zeros((h, w, 3), dtype=np.uint8)

    # Terrain & vegetation base (dark olive/earth)
    img[:, :] = (46, 68, 52)

    # Floodwater inundation band (murky teal/brown) — varies by sector
    if variant == 1:
        cv2.rectangle(img, (0, 140), (w, h), (138, 108, 62), -1)  # broad standing water
        cv2.rectangle(img, (60, 190), (540, 380), (150, 120, 72), -1)
    elif variant == 2:
        cv2.rectangle(img, (180, 0), (w, h), (130, 102, 58), -1)  # eastern channel overflow
    else:
        cv2.rectangle(img, (0, 260), (w, h), (125, 98, 55), -1)  # partial shoreline flooding

    # Road corridor (asphalt grey)
    cv2.line(img, (40, 210), (600, 210), (75, 78, 84), 24)
    cv2.line(img, (320, 20), (320, 400), (75, 78, 84), 20)

    # Synthetic rooftops / structures (high-contrast rectangles)
    rooftops = [
        (70, 60, 165, 130, (195, 202, 212)),
        (200, 55, 285, 125, (180, 165, 150)),
        (370, 75, 480, 150, (205, 210, 218)),
        (110, 270, 215, 345, (165, 155, 145)),
        (410, 265, 535, 355, (190, 195, 202)),
    ]
    for x1, y1, x2, y2, col in rooftops:
        cv2.rectangle(img, (x1, y1), (x2, y2), col, -1)
        cv2.rectangle(img, (x1, y1), (x2, y2), (30, 35, 42), 2)

    # Synthetic small vehicle / boat shapes along road/water
    cv2.rectangle(img, (245, 202), (282, 220), (220, 225, 235), -1)
    cv2.rectangle(img, (450, 202), (488, 220), (45, 145, 235), -1)

    # Subtle label in corner indicating synthetic demo imagery
    cv2.putText(
        img,
        f"SIMULATED AERIAL SECTOR {variant}",
        (14, 24),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (240, 248, 255),
        1,
        cv2.LINE_AA,
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img)
    raw = path.read_bytes()
    return len(raw), hashlib.sha256(raw).hexdigest()


def seed_demo_scenario(db: Session, run_pipeline: bool = True) -> Dict:
    """Create (or return existing) isolated synthetic flood disaster scenario."""
    existing = db.query(Disaster).filter(Disaster.is_demo.is_(True)).first()
    if existing:
        return {"disaster_id": existing.id, "created": False, "message": "Demo scenario already active."}

    # Base coordinates: synthetic flood grid around Tiruchirappalli / Kaveri delta (10.805, 78.685)
    base_lat, base_lon = 10.8050, 78.6850

    disaster = Disaster(
        name=DEMO_DISASTER_NAME,
        disaster_type="flood",
        location_name="Tiruchirappalli Basin (Simulated Flood Grid)",
        description=f"{DEMO_DISCLAIMER} Synthetic multi-sector urban & riverine flood scenario for end-to-end demonstration.",
        center_lat=base_lat,
        center_lon=base_lon,
        affected_radius_km=6.5,
        status="ACTIVE",
        is_demo=True,
        provenance="SIMULATED",
    )
    db.add(disaster)
    db.commit()
    db.refresh(disaster)

    settings = get_settings()
    upload_dir = Path(settings.upload_dir)

    # 1. Synthetic UAV aerial imagery (3 sectors, 2 georeferenced via metadata, 1 intentionally ungeoreferenced to demonstrate honest handling)
    sector_specs = [
        ("sim_uav_north_ward_01.png", 1, True, 10.8185, 78.6780, 12.0),
        ("sim_uav_east_embankment_02.png", 2, True, 10.8065, 78.7045, 15.0),
        ("sim_uav_south_bridge_03_nogeo.png", 3, False, None, None, None),
    ]
    file_ids = []
    for fname, variant, georef, lat, lon, unc in sector_specs:
        fpath = upload_dir / f"demo_{disaster.id}_{fname}"
        size_b, sha = _generate_synthetic_aerial_png(fpath, variant)
        uf = UploadedFile(
            disaster_id=disaster.id,
            original_filename=fname,
            stored_filename=fpath.name,
            file_path=str(fpath),
            file_category="image",
            mime_type="image/png",
            file_size_bytes=size_b,
            sha256_hash=sha,
            upload_status="UPLOADED",
            processing_status="PENDING",
            processing_progress=0,
            georeferenced=georef,
            crs="EPSG:4326" if georef else None,
            center_lat=lat,
            center_lon=lon,
            coordinate_uncertainty_m=unc,
            metadata_json={"source": "Synthetic UAV Generator", "is_demo": True},
            is_demo=True,
            provenance="SIMULATED",
        )
        db.add(uf)
        db.flush()
        file_ids.append(uf.id)

    # 2. Road Network Graph (6 interconnected nodes around the flood basin)
    nodes = {
        "N_BASE": (10.7880, 78.6650),
        "N_WEST": (10.8040, 78.6680),
        "N_NORTH": (10.8190, 78.6790),
        "N_CENTER": (10.8050, 78.6850),
        "N_EAST": (10.8070, 78.7050),
        "N_SOUTH": (10.7900, 78.6960),
    }
    seg_defs = [
        ("SEG-01", "West Staging Arterial", "N_BASE", "N_WEST", 1.9, "primary", "open"),
        ("SEG-02", "North Ward Causeway", "N_WEST", "N_NORTH", 2.1, "secondary", "restricted"),
        ("SEG-03", "Central Bridge Approach", "N_WEST", "N_CENTER", 1.85, "primary", "blocked"),
        ("SEG-04", "Northern Bypass Link", "N_NORTH", "N_CENTER", 1.7, "secondary", "open"),
        ("SEG-05", "East Embankment Road", "N_CENTER", "N_EAST", 2.2, "secondary", "uncertain"),
        ("SEG-06", "South Relief Corridor", "N_BASE", "N_SOUTH", 3.4, "primary", "open"),
        ("SEG-07", "East-South Connector", "N_SOUTH", "N_EAST", 2.15, "secondary", "open"),
        ("SEG-08", "North-East Ring", "N_NORTH", "N_EAST", 3.1, "tertiary", "open"),
    ]
    seg_by_code = {}
    for code, name, u, v, length_km, rclass, status in seg_defs:
        ulat, ulon = nodes[u]
        vlat, vlon = nodes[v]
        seg = RoadSegment(
            disaster_id=disaster.id,
            segment_code=code,
            name=name,
            from_node=u,
            to_node=v,
            from_lat=ulat,
            from_lon=ulon,
            to_lat=vlat,
            to_lon=vlon,
            length_km=length_km,
            road_class=rclass,
            status=status,
            source="SIMULATED_ROAD_NETWORK",
            confidence=0.80 if status != "uncertain" else 0.45,
            verification_status="confirmed" if status == "blocked" else "unverified",
            is_demo=True,
            provenance="SIMULATED",
        )
        db.add(seg)
        db.flush()
        seg_by_code[code] = seg

    # 3. Road Blockages
    db.add_all([
        RoadBlockage(
            disaster_id=disaster.id,
            segment_id=seg_by_code["SEG-03"].id,
            road_name="Central Bridge Approach",
            blockage_type="floodwater",
            severity="impassable",
            latitude=10.8045,
            longitude=78.6765,
            source="SIMULATED_FIELD_REPORT",
            confidence=0.90,
            notes="Simulated 1.4m standing floodwater over bridge approach.",
            verification_status="confirmed",
            is_demo=True,
            provenance="SIMULATED",
        ),
        RoadBlockage(
            disaster_id=disaster.id,
            segment_id=seg_by_code["SEG-05"].id,
            road_name="East Embankment Road",
            blockage_type="debris",
            severity="uncertain",
            latitude=10.8060,
            longitude=78.6950,
            source="SIMULATED_UAV_FLAG",
            confidence=0.52,
            notes="Unverified debris obstruction flagged; needs field or UAV check.",
            verification_status="unverified",
            is_demo=True,
            provenance="SIMULATED",
        ),
    ])

    # 4. Critical Facilities
    db.add_all([
        CriticalFacility(
            disaster_id=disaster.id,
            name="Kaveri General Hospital (Sim)",
            facility_type="hospital",
            latitude=10.8165,
            longitude=78.6810,
            operational_status="partially_operational",
            capacity=240,
            notes="Generator backup active; ground floor access flooded.",
            verification_status="confirmed",
            is_demo=True,
            provenance="SIMULATED",
        ),
        CriticalFacility(
            disaster_id=disaster.id,
            name="East Ward Relief Shelter (Sim)",
            facility_type="shelter",
            latitude=10.8080,
            longitude=78.7030,
            operational_status="unverified",
            capacity=500,
            notes="Status unverified after embankment surge.",
            verification_status="unverified",
            is_demo=True,
            provenance="SIMULATED",
        ),
        CriticalFacility(
            disaster_id=disaster.id,
            name="West Staging Fire & Rescue HQ (Sim)",
            facility_type="fire_station",
            latitude=10.7890,
            longitude=78.6660,
            operational_status="operational",
            capacity=45,
            notes="Primary staging hub on elevated ground.",
            verification_status="confirmed",
            is_demo=True,
            provenance="SIMULATED",
        ),
        CriticalFacility(
            disaster_id=disaster.id,
            name="Substation Delta Power Grid (Sim)",
            facility_type="power",
            latitude=10.8035,
            longitude=78.6870,
            operational_status="disrupted",
            notes="Water intrusion reported near transformer yard.",
            verification_status="unverified",
            is_demo=True,
            provenance="SIMULATED",
        ),
    ])

    # 5. Priority Zones (populated with varied population/completeness so ranking & active verification shine)
    db.add_all([
        PriorityZone(
            disaster_id=disaster.id,
            zone_code="PZ-01",
            name="North Ward Low-Lying Settlement",
            latitude=10.8185,
            longitude=78.6780,
            radius_m=450.0,
            priority_score=0.0,
            priority_level="HIGH",
            confidence=0.5,
            uncertainty=0.5,
            data_completeness=0.8,
            requires_verification=True,
            population_estimate=4200,
            factor_breakdown={},
            missing_factors=[],
            evidence_summary=[],
            recommended_action="Pending analysis",
            rationale="Pending analysis",
            is_demo=True,
            provenance="SIMULATED",
        ),
        PriorityZone(
            disaster_id=disaster.id,
            zone_code="PZ-02",
            name="East Embankment Industrial & Shelter Zone",
            latitude=10.8065,
            longitude=78.7045,
            radius_m=500.0,
            priority_score=0.0,
            priority_level="HIGH",
            confidence=0.4,
            uncertainty=0.6,
            data_completeness=0.7,
            requires_verification=True,
            population_estimate=2800,
            factor_breakdown={},
            missing_factors=[],
            evidence_summary=[],
            recommended_action="Pending analysis",
            rationale="Pending analysis",
            is_demo=True,
            provenance="SIMULATED",
        ),
        PriorityZone(
            disaster_id=disaster.id,
            zone_code="PZ-03",
            name="Central Market & Substation Basin",
            latitude=10.8050,
            longitude=78.6850,
            radius_m=400.0,
            priority_score=0.0,
            priority_level="MODERATE",
            confidence=0.4,
            uncertainty=0.6,
            data_completeness=0.6,
            requires_verification=True,
            population_estimate=1900,
            factor_breakdown={},
            missing_factors=[],
            evidence_summary=[],
            recommended_action="Pending analysis",
            rationale="Pending analysis",
            is_demo=True,
            provenance="SIMULATED",
        ),
        PriorityZone(
            disaster_id=disaster.id,
            zone_code="PZ-04",
            name="South Riverbank Agricultural Cluster",
            latitude=10.7905,
            longitude=78.6960,
            radius_m=400.0,
            priority_score=0.0,
            priority_level="LOW",
            confidence=0.4,
            uncertainty=0.6,
            data_completeness=0.5,
            requires_verification=True,
            population_estimate=None,  # Intentionally missing to show missing-factor handling!
            factor_breakdown={},
            missing_factors=[],
            evidence_summary=[],
            recommended_action="Pending analysis",
            rationale="Pending analysis",
            is_demo=True,
            provenance="SIMULATED",
        ),
    ])

    # 6. Available Rescue Resources (intentionally fewer than full demand to demonstrate shortage flagging)
    db.add_all([
        Resource(
            disaster_id=disaster.id,
            resource_code="RES-BOAT-01",
            name="Swift-Water Rescue Boat Unit Alpha",
            resource_type="boat",
            quantity=2,
            available_quantity=2,
            unit="boats",
            latitude=10.7880,
            longitude=78.6650,
            location_name="West Staging Base",
            availability_status="available",
            operational_status="ready",
            capability="Shallow-draft flood evacuation (8 pax/boat)",
            is_demo=True,
            provenance="SIMULATED",
        ),
        Resource(
            disaster_id=disaster.id,
            resource_code="RES-TEAM-01",
            name="NDRF Search & Rescue Squad 1",
            resource_type="rescue_team",
            quantity=1,
            available_quantity=1,
            unit="teams",
            latitude=10.7890,
            longitude=78.6660,
            location_name="West Fire & Rescue HQ",
            availability_status="available",
            operational_status="ready",
            capability="Urban flood & structural extraction team (12 personnel)",
            is_demo=True,
            provenance="SIMULATED",
        ),
        Resource(
            disaster_id=disaster.id,
            resource_code="RES-AMB-01",
            name="Mobile Trauma Ambulance Unit",
            resource_type="ambulance",
            quantity=1,
            available_quantity=1,
            unit="vehicles",
            latitude=10.7900,
            longitude=78.6960,
            location_name="South Relief Staging",
            availability_status="available",
            operational_status="ready",
            capability="ALS trauma transport",
            is_demo=True,
            provenance="SIMULATED",
        ),
        Resource(
            disaster_id=disaster.id,
            resource_code="RES-UAV-01",
            name="Reconnaissance Quadcopter Unit",
            resource_type="drone",
            quantity=1,
            available_quantity=1,
            unit="drones",
            latitude=10.7880,
            longitude=78.6650,
            location_name="West Staging Base",
            availability_status="available",
            operational_status="ready",
            capability="4K optical aerial mapping (manual operator flight)",
            is_demo=True,
            provenance="SIMULATED",
        ),
    ])

    # 7. Sample GeoRecord showing explicit simulated GCP benchmark (demonstrates 10m check honestly)
    db.add(GeoRecord(
        disaster_id=disaster.id,
        record_type="manual_assignment",
        label="Demo Grid Origin Reference",
        latitude=base_lat,
        longitude=base_lon,
        crs="EPSG:4326",
        uncertainty_m=15.0,
        is_demo=True,
        provenance="SIMULATED",
    ))

    db.commit()

    job_id = None
    if run_pipeline:
        job, _ = create_or_reuse_analysis_job(db, disaster, file_ids, force_rerun=True)
        execute_analysis_pipeline(db, job.id, use_llm_reasoning=False)
        job_id = job.id

    return {
        "disaster_id": disaster.id,
        "job_id": job_id,
        "created": True,
        "disclaimer": DEMO_DISCLAIMER,
    }


def reset_demo_scenario(db: Session, reseed: bool = True) -> Dict:
    """Delete ONLY synthetic demo disasters (never live user incidents), then optionally reseed."""
    demo_disasters = db.query(Disaster).filter(Disaster.is_demo.is_(True)).all()
    deleted_ids = [d.id for d in demo_disasters]

    for d in demo_disasters:
        # Remove demo files on disk safely
        for uf in d.files:
            for p_str in (uf.file_path, uf.annotated_path):
                if p_str:
                    p = Path(p_str)
                    if p.exists() and p.is_file():
                        try:
                            p.unlink()
                        except Exception:
                            pass
        db.delete(d)
    db.commit()

    reseeded = None
    if reseed:
        reseeded = seed_demo_scenario(db, run_pipeline=True)

    return {
        "deleted_demo_disaster_ids": deleted_ids,
        "reseeded": reseeded,
    }
