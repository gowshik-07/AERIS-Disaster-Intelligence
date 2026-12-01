"""F. Prioritisation Agent — scores affected zones and ranks active verification targets."""

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import (
    ActiveVerificationTarget,
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    Resource,
    RoadBlockage,
)
from app.services.active_verification import compute_verification_targets
from app.services.prioritisation import score_zone


def run_prioritisation_agent(db: Session, disaster: Disaster) -> AgentStepResult:
    """Recalculate transparent priority scores and active verification targets."""
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()

    # If no priority zones exist yet for a live incident, create zones from georeferenced detections/damages
    if not zones:
        seed_points = []
        for idx, dmg in enumerate(damages):
            if dmg.georeferenced and dmg.latitude is not None and dmg.longitude is not None:
                seed_points.append((f"Sector {idx + 1} ({dmg.asset_name[:30]})", dmg.latitude, dmg.longitude))
        if not seed_points:
            for idx, det in enumerate(detections):
                if det.georeferenced and det.latitude is not None and det.longitude is not None:
                    seed_points.append((f"Detection Cluster {idx + 1}", det.latitude, det.longitude))
                    break
        if not seed_points and disaster.center_lat is not None and disaster.center_lon is not None:
            seed_points.append((f"{disaster.location_name} Primary Sector", disaster.center_lat, disaster.center_lon))

        for i, (zname, zlat, zlon) in enumerate(seed_points[:5], start=1):
            z = PriorityZone(
                disaster_id=disaster.id,
                zone_code=f"PZ-{i:02d}",
                name=zname,
                latitude=zlat,
                longitude=zlon,
                radius_m=350.0,
                priority_score=0.0,
                priority_level="MODERATE",
                confidence=0.4,
                uncertainty=0.6,
                data_completeness=0.5,
                requires_verification=True,
                factor_breakdown={},
                missing_factors=[],
                evidence_summary=[],
                recommended_action="Pending scoring",
                rationale="Initialised from georeferenced observations",
                is_demo=disaster.is_demo,
                provenance="SIMULATED" if disaster.is_demo else "CALCULATED_GEO",
            )
            db.add(z)
            zones.append(z)
        db.commit()
        for z in zones:
            db.refresh(z)

    ranked: List[Dict[str, Any]] = []
    for z in zones:
        scored = score_zone(
            zone_lat=z.latitude,
            zone_lon=z.longitude,
            radius_m=z.radius_m,
            population_estimate=z.population_estimate,
            disaster_type=disaster.disaster_type,
            detections=detections,
            damages=damages,
            facilities=facilities,
            blockages=blockages,
            resources=resources,
            weights=disaster.prioritisation_weights,
        )
        z.priority_score = scored["priority_score"]
        z.priority_level = scored["priority_level"]
        z.confidence = scored["confidence"]
        z.uncertainty = scored["uncertainty"]
        z.data_completeness = scored["data_completeness"]
        z.requires_verification = scored["requires_verification"]
        z.factor_breakdown = scored["factor_breakdown"]
        z.missing_factors = scored["missing_factors"]
        z.evidence_summary = scored["evidence_summary"]
        z.recommended_action = scored["recommended_action"]
        z.rationale = scored["rationale"]
        ranked.append({
            "zone_id": z.id,
            "name": z.name,
            "score": z.manual_override_score if z.manual_override_score is not None else z.priority_score,
            "level": z.manual_override_level or z.priority_level,
            "uncertainty": z.uncertainty,
        })

    db.commit()

    # Refresh active verification targets (preserve already tasked/completed if matching zone)
    existing_by_zone = {
        t.priority_zone_id: t
        for t in db.query(ActiveVerificationTarget).filter(ActiveVerificationTarget.disaster_id == disaster.id).all()
        if t.priority_zone_id is not None
    }
    targets = compute_verification_targets(zones, damages, facilities, blockages)
    for t in targets:
        zid = t["priority_zone_id"]
        if zid in existing_by_zone:
            row = existing_by_zone[zid]
            row.verification_priority_score = t["verification_priority_score"]
            row.uncertainty_score = t["uncertainty_score"]
            row.impact_score = t["impact_score"]
            row.decision_relevance_score = t["decision_relevance_score"]
            row.reasons = t["reasons"]
            row.explanation = t["explanation"]
        else:
            db.add(ActiveVerificationTarget(
                disaster_id=disaster.id,
                priority_zone_id=zid,
                target_name=t["target_name"],
                latitude=t["latitude"],
                longitude=t["longitude"],
                verification_priority_score=t["verification_priority_score"],
                uncertainty_score=t["uncertainty_score"],
                impact_score=t["impact_score"],
                decision_relevance_score=t["decision_relevance_score"],
                reasons=t["reasons"],
                explanation=t["explanation"],
                is_demo=disaster.is_demo,
            ))

    db.commit()
    ranked.sort(key=lambda r: r["score"], reverse=True)

    return AgentStepResult(
        agent_name="PrioritisationAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output={
            "zones_scored": len(zones),
            "top_zones": ranked[:5],
            "verification_targets_ranked": len(targets),
        },
    )
