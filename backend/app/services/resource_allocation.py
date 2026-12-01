"""Resource allocation recommendation engine (no double-booking, no auto-dispatch)."""

from typing import Any, Dict, List

from app.database.models import PriorityZone, Resource, RoadBlockage, RoadSegment
from app.services.georeferencing import geodesic_distance_km
from app.services.routing import calculate_route_with_fallback


HAZARD_RESOURCE_PREFERENCE = {
    "flood": ["boat", "rescue_team", "ambulance", "medical_supplies", "drone", "emergency_vehicle", "shelter_capacity"],
    "cyclone": ["rescue_team", "emergency_vehicle", "medical_supplies", "ambulance", "drone", "shelter_capacity"],
    "earthquake": ["rescue_team", "rescue_equipment", "ambulance", "medical_supplies", "drone", "shelter_capacity"],
}


def recommend_resource_allocations(
    disaster_type: str,
    zones: List[PriorityZone],
    resources: List[Resource],
    segments: List[RoadSegment],
    blockages: List[RoadBlockage],
) -> Dict[str, Any]:
    """Recommend non-overlapping resource allocations for top priority zones.

    Prevents allocating unavailable resources or double-allocating the same unit.
    Flags shortages when demand exceeds available resources.
    """
    sorted_zones = sorted(
        zones,
        key=lambda z: (z.manual_override_score if z.manual_override_score is not None else z.priority_score),
        reverse=True,
    )

    # Track remaining available quantity per resource id
    remaining: Dict[int, int] = {
        r.id: r.available_quantity
        for r in resources
        if r.availability_status == "available" and r.available_quantity > 0
    }
    resource_by_id = {r.id: r for r in resources}
    preferred_types = HAZARD_RESOURCE_PREFERENCE.get(
        disaster_type,
        ["rescue_team", "ambulance", "medical_supplies", "rescue_equipment", "emergency_vehicle"],
    )

    recommendations: List[Dict[str, Any]] = []
    shortages: List[Dict[str, Any]] = []

    for zone in sorted_zones:
        effective_score = zone.manual_override_score if zone.manual_override_score is not None else zone.priority_score
        effective_level = zone.manual_override_level or zone.priority_level
        desired_count = 2 if effective_level in ("CRITICAL", "HIGH") else 1

        assigned_for_zone = 0
        # Rank candidate available resources
        candidates: List[Dict[str, Any]] = []
        for rid, qty in remaining.items():
            if qty <= 0:
                continue
            res = resource_by_id[rid]
            dist_km = geodesic_distance_km(res.latitude, res.longitude, zone.latitude, zone.longitude)
            type_bonus = 1.0 if res.resource_type in preferred_types[:3] else 0.75
            score = round((effective_score / 100.0) * 50.0 + type_bonus * 30.0 - min(25.0, dist_km * 3.0), 2)
            candidates.append({"resource": res, "dist_km": round(dist_km, 2), "score": score})

        candidates.sort(key=lambda c: c["score"], reverse=True)

        for cand in candidates:
            if assigned_for_zone >= desired_count:
                break
            res = cand["resource"]
            if remaining.get(res.id, 0) <= 0:
                continue

            route_info = calculate_route_with_fallback(
                segments=segments,
                blockages=blockages,
                origin_lat=res.latitude,
                origin_lon=res.longitude,
                dest_lat=zone.latitude,
                dest_lon=zone.longitude,
            )
            access_status = "uncertain" if route_info["warnings"] else "accessible"
            if route_info["routing_engine"] == "STRAIGHT_LINE_FALLBACK":
                access_status = "unknown"

            remaining[res.id] -= 1
            assigned_for_zone += 1

            recommendations.append({
                "resource_id": res.id,
                "priority_zone_id": zone.id,
                "allocated_quantity": 1,
                "distance_km": cand["dist_km"],
                "accessibility_status": access_status,
                "recommendation_score": cand["score"],
                "rationale": (
                    f"Assigned {res.name} ({res.resource_type}) from {res.location_name} "
                    f"({cand['dist_km']} km) to {zone.name} ({effective_level}, score {effective_score}). "
                    "Requires operator approval before dispatch."
                ),
                "shortage_flag": False,
                "alternative_note": (
                    "Alternative route available if primary route blocked."
                    if route_info["alternative_route_geojson"]
                    else "No secondary road alternative mapped."
                ),
                "route_info": route_info,
            })

        if assigned_for_zone < desired_count:
            shortages.append({
                "priority_zone_id": zone.id,
                "zone_name": zone.name,
                "priority_level": effective_level,
                "requested_units": desired_count,
                "allocated_units": assigned_for_zone,
                "deficit": desired_count - assigned_for_zone,
                "note": f"Resource shortage for {zone.name}: {desired_count - assigned_for_zone} additional unit(s) needed.",
            })

    return {
        "recommendations": recommendations,
        "shortages": shortages,
        "total_allocated": len(recommendations),
        "total_shortage_zones": len(shortages),
    }
