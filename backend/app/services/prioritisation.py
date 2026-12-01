"""Transparent configurable disaster prioritisation engine."""

from typing import Any, Dict, List, Optional, Tuple

from app.database.models import (
    CriticalFacility,
    DamageAssessment,
    Detection,
    Resource,
    RoadBlockage,
)
from app.services.georeferencing import geodesic_distance_km


DEFAULT_WEIGHTS: Dict[str, float] = {
    "damage_severity": 0.25,
    "population_exposure": 0.20,
    "critical_infrastructure_proximity": 0.15,
    "hazard_exposure": 0.15,
    "road_inaccessibility": 0.10,
    "resource_gap": 0.10,
    "time_sensitivity": 0.05,
}

DAMAGE_SEVERITY_SCORE = {
    "destroyed": 1.0,
    "severe": 0.85,
    "moderate": 0.60,
    "minor": 0.30,
    "no_visible_damage": 0.05,
    "unknown_unverified": None,  # Explicitly treated as missing/uncertain, NOT zero!
}


def normalize_weights(custom_weights: Optional[Dict[str, float]]) -> Dict[str, float]:
    merged = {**DEFAULT_WEIGHTS, **(custom_weights or {})}
    total = sum(max(0.0, float(v)) for v in merged.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {k: round(max(0.0, float(v)) / total, 4) for k, v in merged.items()}


def score_zone(
    zone_lat: float,
    zone_lon: float,
    radius_m: float,
    population_estimate: Optional[int],
    disaster_type: str,
    detections: List[Detection],
    damages: List[DamageAssessment],
    facilities: List[CriticalFacility],
    blockages: List[RoadBlockage],
    resources: List[Resource],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """Compute an explainable, normalized 0-100 priority score with explicit missing-data accounting."""
    norm_w = normalize_weights(weights)
    radius_km = max(0.25, radius_m / 1000.0)

    # 1. Damage severity (only from georeferenced damages near zone)
    nearby_damages = [
        d for d in damages
        if d.georeferenced and d.latitude is not None and d.longitude is not None
        and geodesic_distance_km(zone_lat, zone_lon, d.latitude, d.longitude) <= radius_km * 1.5
    ]
    dmg_vals = []
    dmg_conf_vals = []
    for d in nearby_damages:
        effective_lvl = d.reviewed_damage_level or d.damage_level
        val = DAMAGE_SEVERITY_SCORE.get(effective_lvl)
        if val is not None:
            dmg_vals.append(val)
            dmg_conf_vals.append(d.confidence)

    # 2. Population exposure
    pop_val: Optional[float] = None
    if population_estimate is not None and population_estimate >= 0:
        pop_val = min(1.0, population_estimate / 5000.0)

    # 3. Critical infrastructure proximity (within 1.5 km)
    nearby_facilities = [
        f for f in facilities
        if geodesic_distance_km(zone_lat, zone_lon, f.latitude, f.longitude) <= 1.5
    ]
    infra_val: Optional[float] = None
    if facilities:
        if nearby_facilities:
            disrupted = sum(
                1 for f in nearby_facilities
                if f.operational_status in ("disrupted", "damaged", "partially_operational")
            )
            infra_val = min(1.0, 0.45 + 0.25 * len(nearby_facilities) + 0.20 * disrupted)
        else:
            infra_val = 0.15

    # 4. Hazard & object detections near zone (explicitly NOT claiming trapped survivors!)
    nearby_dets = [
        det for det in detections
        if det.georeferenced and det.latitude is not None and det.longitude is not None
        and geodesic_distance_km(zone_lat, zone_lon, det.latitude, det.longitude) <= radius_km * 1.5
    ]
    person_dets = sum(1 for d in nearby_dets if "person" in d.label.lower())
    hazard_val: Optional[float] = None
    if nearby_dets or nearby_damages:
        base_haz = 0.55 if disaster_type in ("flood", "cyclone", "earthquake") else 0.45
        det_boost = min(0.40, 0.08 * len(nearby_dets) + 0.05 * person_dets)
        hazard_val = min(1.0, base_haz + det_boost)

    # 5. Road inaccessibility (blockages within 1.5 km)
    nearby_blockages = [
        b for b in blockages
        if b.verification_status != "rejected"
        and geodesic_distance_km(zone_lat, zone_lon, b.latitude, b.longitude) <= 1.5
    ]
    road_val: Optional[float] = None
    if blockages or nearby_blockages:
        if nearby_blockages:
            sev_map = {"impassable": 1.0, "restricted": 0.7, "uncertain": 0.55, "passable_with_caution": 0.35}
            road_val = max(sev_map.get(b.severity, 0.5) for b in nearby_blockages)
        else:
            road_val = 0.15

    # 6. Resource gap (available resources within 3 km)
    nearby_avail_resources = [
        r for r in resources
        if r.availability_status == "available" and r.available_quantity > 0
        and geodesic_distance_km(zone_lat, zone_lon, r.latitude, r.longitude) <= 3.0
    ]
    res_gap_val: Optional[float] = None
    if resources:
        res_gap_val = max(0.1, 1.0 - min(1.0, len(nearby_avail_resources) / 3.0))

    # 7. Time sensitivity (elevated for flood/earthquake + unverified critical infrastructure)
    time_val = 0.75 if disaster_type in ("flood", "earthquake", "cyclone") else 0.55

    raw_factors: Dict[str, Optional[float]] = {
        "damage_severity": max(dmg_vals) if dmg_vals else None,
        "population_exposure": pop_val,
        "critical_infrastructure_proximity": infra_val,
        "hazard_exposure": hazard_val,
        "road_inaccessibility": road_val,
        "resource_gap": res_gap_val,
        "time_sensitivity": time_val,
    }

    missing_factors = [k for k, v in raw_factors.items() if v is None]
    available_weight = sum(norm_w[k] for k, v in raw_factors.items() if v is not None)
    data_completeness = round(available_weight, 3)

    weighted_sum = 0.0
    breakdown: Dict[str, Any] = {}
    for k, weight in norm_w.items():
        val = raw_factors[k]
        if val is not None and available_weight > 0:
            effective_w = weight / available_weight
            contrib = val * effective_w * 100.0
            weighted_sum += contrib
            breakdown[k] = {
                "raw_value": round(val, 3),
                "configured_weight": weight,
                "effective_weight": round(effective_w, 4),
                "points_contributed": round(contrib, 2),
                "status": "AVAILABLE",
            }
        else:
            breakdown[k] = {
                "raw_value": None,
                "configured_weight": weight,
                "effective_weight": 0.0,
                "points_contributed": 0.0,
                "status": "MISSING",
            }

    score = round(min(100.0, max(0.0, weighted_sum)), 2)

    # Confidence & Uncertainty account explicitly for missing factors and underlying model confidence
    avg_dmg_conf = (sum(dmg_conf_vals) / len(dmg_conf_vals)) if dmg_conf_vals else 0.45
    confidence = round(max(0.15, min(0.95, data_completeness * 0.65 + avg_dmg_conf * 0.35)), 3)
    uncertainty = round(1.0 - confidence, 3)

    if score >= 75:
        level = "CRITICAL"
    elif score >= 55:
        level = "HIGH"
    elif score >= 35:
        level = "MODERATE"
    else:
        level = "LOW"

    requires_verification = bool(uncertainty >= 0.42 or len(missing_factors) >= 2)

    evidence: List[str] = []
    if nearby_damages:
        evidence.append(f"{len(nearby_damages)} damage record(s) within {radius_km * 1.5:.1f} km")
    if nearby_dets:
        evidence.append(
            f"{len(nearby_dets)} CV object detection(s) nearby ({person_dets} person detection(s) — "
            "detection count only, not confirmed trapped survivors)"
        )
    if nearby_facilities:
        evidence.append(f"{len(nearby_facilities)} critical facility/ies within 1.5 km")
    if nearby_blockages:
        evidence.append(f"{len(nearby_blockages)} reported road blockage(s) within 1.5 km")
    if population_estimate is not None:
        evidence.append(f"Estimated exposed population context: ~{population_estimate}")

    if level in ("CRITICAL", "HIGH") and requires_verification:
        action = "Dispatch field/UAV verification team and stage priority rescue/medical support pending confirmation."
    elif level in ("CRITICAL", "HIGH"):
        action = "Prioritise rescue & relief resource allocation and confirm primary access route."
    elif requires_verification:
        action = "Conduct targeted verification to resolve missing damage/access observations."
    else:
        action = "Monitor situation and maintain standby resource coverage."

    rationale = (
        f"Score {score}/100 ({level}) computed across {7 - len(missing_factors)}/7 available factors "
        f"(completeness {data_completeness:.0%}, uncertainty {uncertainty:.0%}). "
        + (f"Missing factors: {', '.join(missing_factors)}." if missing_factors else "All factor groups populated.")
    )

    return {
        "priority_score": score,
        "priority_level": level,
        "confidence": confidence,
        "uncertainty": uncertainty,
        "data_completeness": data_completeness,
        "requires_verification": requires_verification,
        "factor_breakdown": breakdown,
        "missing_factors": missing_factors,
        "evidence_summary": evidence,
        "recommended_action": action,
        "rationale": rationale,
    }
