"""Active verification ranking service (transparent Verification Priority Score)."""

from typing import Any, Dict, List

from app.database.models import CriticalFacility, DamageAssessment, PriorityZone, RoadBlockage
from app.services.georeferencing import geodesic_distance_km


def compute_verification_targets(
    zones: List[PriorityZone],
    damages: List[DamageAssessment],
    facilities: List[CriticalFacility],
    blockages: List[RoadBlockage],
) -> List[Dict[str, Any]]:
    """Rank candidate locations for next observation using a transparent Verification Priority Score.

    Explicitly NOT claimed to be Bayesian information gain; computes an interpretable weighted
    ranking of uncertainty, impact potential, and decision relevance.
    """
    targets: List[Dict[str, Any]] = []

    for z in zones:
        reasons: List[str] = []
        uncertainty = float(z.uncertainty)

        nearby_uncertain_dmg = [
            d for d in damages
            if d.georeferenced and d.latitude is not None and d.longitude is not None
            and geodesic_distance_km(z.latitude, z.longitude, d.latitude, d.longitude) <= 1.0
            and (d.verification_status == "unverified" or d.damage_level == "unknown_unverified")
        ]
        if nearby_uncertain_dmg:
            reasons.append(f"Uncertain/unverified damage assessments ({len(nearby_uncertain_dmg)} nearby)")

        nearby_unconfirmed_blk = [
            b for b in blockages
            if geodesic_distance_km(z.latitude, z.longitude, b.latitude, b.longitude) <= 1.5
            and (b.verification_status == "unverified" or b.severity == "uncertain")
        ]
        if nearby_unconfirmed_blk:
            reasons.append(f"Road access unconfirmed ({len(nearby_unconfirmed_blk)} unverified blockage report(s))")

        nearby_fac = [
            f for f in facilities
            if geodesic_distance_km(z.latitude, z.longitude, f.latitude, f.longitude) <= 1.5
        ]
        if nearby_fac:
            reasons.append(f"Nearby critical facility ({nearby_fac[0].name})")

        if z.missing_factors:
            reasons.append(f"Missing observation factors: {', '.join(z.missing_factors)}")

        if z.priority_level in ("CRITICAL", "HIGH"):
            reasons.append(f"High-priority response decision depends on confirmation ({z.priority_level})")

        if not reasons:
            reasons.append("Routine validation check for situational completeness")

        impact_score = min(1.0, (z.priority_score / 100.0) * 0.7 + (0.3 if nearby_fac else 0.0))
        decision_relevance = min(
            1.0,
            0.30 * (1 if nearby_unconfirmed_blk else 0)
            + 0.35 * (1 if nearby_uncertain_dmg else 0)
            + 0.35 * (1 if z.priority_level in ("CRITICAL", "HIGH") else 0.3),
        )

        # Transparent Verification Priority Score (0-100)
        vps = round(
            min(100.0, (0.40 * uncertainty + 0.35 * impact_score + 0.25 * decision_relevance) * 100.0),
            2,
        )

        explanation = (
            f"Verify next (VPS {vps}/100): " + "; ".join(reasons) + ". "
            "Operator must manually task UAV or field team (no autonomous flight)."
        )

        targets.append({
            "priority_zone_id": z.id,
            "target_name": z.name,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "verification_priority_score": vps,
            "uncertainty_score": round(uncertainty, 3),
            "impact_score": round(impact_score, 3),
            "decision_relevance_score": round(decision_relevance, 3),
            "reasons": reasons,
            "explanation": explanation,
        })

    targets.sort(key=lambda t: t["verification_priority_score"], reverse=True)
    return targets
