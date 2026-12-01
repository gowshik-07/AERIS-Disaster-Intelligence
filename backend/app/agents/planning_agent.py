"""G. Response Planning Agent — recommends non-overlapping resource assignments and routes."""

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.database.models import (
    Disaster,
    PriorityZone,
    Resource,
    ResourceAssignment,
    RoadBlockage,
    RoadSegment,
    RouteRecommendation,
)
from app.services.resource_allocation import recommend_resource_allocations


def run_planning_agent(db: Session, disaster: Disaster) -> AgentStepResult:
    """Generate decision-support resource assignments and routes (no auto-dispatch)."""
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()
    segments = db.query(RoadSegment).filter(RoadSegment.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()

    plan = recommend_resource_allocations(
        disaster_type=disaster.disaster_type,
        zones=zones,
        resources=resources,
        segments=segments,
        blockages=blockages,
    )

    # Clear unreviewed prior recommendations for this disaster before writing fresh plan
    db.query(ResourceAssignment).filter(
        ResourceAssignment.disaster_id == disaster.id,
        ResourceAssignment.verification_status == "unverified",
    ).delete(synchronize_session=False)
    db.query(RouteRecommendation).filter(
        RouteRecommendation.disaster_id == disaster.id,
        RouteRecommendation.verification_status == "unverified",
    ).delete(synchronize_session=False)
    db.flush()

    zone_map = {z.id: z for z in zones}
    res_map = {r.id: r for r in resources}

    for rec in plan["recommendations"]:
        res = res_map[rec["resource_id"]]
        zone = zone_map[rec["priority_zone_id"]]
        route_info = rec["route_info"]

        db.add(ResourceAssignment(
            disaster_id=disaster.id,
            resource_id=res.id,
            priority_zone_id=zone.id,
            allocated_quantity=rec["allocated_quantity"],
            distance_km=rec["distance_km"],
            accessibility_status=rec["accessibility_status"],
            recommendation_score=rec["recommendation_score"],
            rationale=rec["rationale"],
            shortage_flag=rec["shortage_flag"],
            alternative_note=rec["alternative_note"],
            status="PENDING_OPERATOR_APPROVAL",
            verification_status="unverified",
            is_demo=disaster.is_demo,
            provenance="SIMULATED" if disaster.is_demo else "CALCULATED_GEO",
        ))

        db.add(RouteRecommendation(
            disaster_id=disaster.id,
            resource_id=res.id,
            priority_zone_id=zone.id,
            origin_name=res.location_name,
            origin_lat=res.latitude,
            origin_lon=res.longitude,
            destination_name=zone.name,
            destination_lat=zone.latitude,
            destination_lon=zone.longitude,
            primary_route_geojson=route_info["primary_route_geojson"],
            alternative_route_geojson=route_info["alternative_route_geojson"],
            distance_km=route_info["distance_km"],
            estimated_time_min=route_info["estimated_time_min"],
            alternative_distance_km=route_info["alternative_distance_km"],
            alternative_time_min=route_info["alternative_time_min"],
            routing_engine=route_info["routing_engine"],
            route_confidence=route_info["route_confidence"],
            warnings=route_info["warnings"],
            verification_status="unverified",
            is_demo=disaster.is_demo,
            provenance="SIMULATED" if disaster.is_demo else "CALCULATED_GEO",
        ))

    db.commit()

    return AgentStepResult(
        agent_name="ResponsePlanningAgent",
        status="COMPLETED",
        execution_mode="DETERMINISTIC",
        output={
            "total_allocated": plan["total_allocated"],
            "total_shortage_zones": plan["total_shortage_zones"],
            "assignments_recommended": plan["total_allocated"],
            "shortages": plan["shortages"],
            "dispatch_policy": "OPERATOR_APPROVAL_REQUIRED",
        },
    )
