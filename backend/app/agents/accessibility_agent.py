"""E. Accessibility Agent — analyzes road network, blockages, and route availability."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import RoadBlockage, RoadSegment
from app.services.georeferencing import geodesic_distance_km


def run_accessibility_agent(db: Session, disaster_id: int) -> AgentStepResult:
    """Evaluate road network segments against verified/unverified blockage reports."""
    segments = db.query(RoadSegment).filter(RoadSegment.disaster_id == disaster_id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster_id).all()

    open_count = 0
    restricted_count = 0
    blocked_count = 0
    uncertain_count = 0
    unverified_blockages: List[str] = []

    for seg in segments:
        mid_lat = (seg.from_lat + seg.to_lat) / 2.0
        mid_lon = (seg.from_lon + seg.to_lon) / 2.0

        # Check blockages linked or within 250m of segment midpoint
        related = [
            b for b in blockages
            if b.verification_status != "rejected"
            and (b.segment_id == seg.id or geodesic_distance_km(mid_lat, mid_lon, b.latitude, b.longitude) <= 0.25)
        ]

        if any(b.severity == "impassable" and b.verification_status == "confirmed" for b in related):
            seg.status = "blocked"
            blocked_count += 1
        elif any(b.severity in ("impassable", "uncertain") and b.verification_status != "confirmed" for b in related):
            # Never assume unconfirmed AI/manual obstacle makes road definitively impassable
            seg.status = "uncertain"
            uncertain_count += 1
        elif any(b.severity in ("restricted", "passable_with_caution") for b in related):
            seg.status = "restricted"
            restricted_count += 1
        else:
            if seg.status == "blocked":
                blocked_count += 1
            elif seg.status == "restricted":
                restricted_count += 1
            elif seg.status == "uncertain":
                uncertain_count += 1
            else:
                open_count += 1

    for b in blockages:
        if b.verification_status == "unverified":
            unverified_blockages.append(f"{b.road_name} ({b.blockage_type}, {b.severity})")

    db.commit()

    return AgentStepResult(
        agent_name="AccessibilityAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output={
            "total_segments": len(segments),
            "open_segments": open_count,
            "restricted_segments": restricted_count,
            "blocked_segments": blocked_count,
            "uncertain_segments": uncertain_count,
            "total_blockages": len(blockages),
            "unverified_blockages": unverified_blockages,
            "routing_note": "Local NetworkX road-graph fallback active when OSRM_BASE_URL is unset.",
        },
    )
