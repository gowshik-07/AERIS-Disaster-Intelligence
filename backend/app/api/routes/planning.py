"""Priority ranking, resource CRUD, resource allocation planning, and route calculation routes."""

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.agents.planning_agent import run_planning_agent
from app.agents.prioritisation_agent import run_prioritisation_agent
from app.database.database import get_db
from app.database.models import (
    Disaster,
    PriorityZone,
    Resource,
    ResourceAssignment,
    RoadBlockage,
    RoadSegment,
    RouteRecommendation,
    VerificationRecord,
)
from app.database.schemas import (
    PriorityOverrideRequest,
    PriorityZoneRead,
    ResourceAssignmentRead,
    ResourceCreate,
    ResourceRead,
    ResourceUpdate,
    RouteCalculateRequest,
    RouteRecommendationRead,
)
from app.services.routing import calculate_route_with_fallback
from app.utils.error_handling import ensure_found
from app.utils.validation import validate_lat_lon

router = APIRouter(prefix="/api", tags=["Prioritisation, Resources & Planning"])


@router.get("/priority-zones", response_model=List[PriorityZoneRead])
def list_priority_zones(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(PriorityZone)
    if disaster_id is not None:
        q = q.filter(PriorityZone.disaster_id == disaster_id)
    zones = q.all()
    zones.sort(key=lambda z: z.manual_override_score if z.manual_override_score is not None else z.priority_score, reverse=True)
    return zones


@router.post("/priority-zones/recalculate")
def recalculate_priority_zones(disaster_id: int = Query(...), db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    res = run_prioritisation_agent(db, disaster)
    return res.output


@router.post("/priority-zones/{zone_id}/override", response_model=PriorityZoneRead)
def override_priority_zone(zone_id: int, payload: PriorityOverrideRequest, db: Session = Depends(get_db)):
    zone = ensure_found(db.query(PriorityZone).filter(PriorityZone.id == zone_id).first(), "PriorityZone", zone_id)
    original = {
        "priority_score": zone.priority_score,
        "priority_level": zone.priority_level,
        "manual_override_score": zone.manual_override_score,
        "manual_override_level": zone.manual_override_level,
    }
    zone.manual_override_score = payload.manual_override_score
    zone.manual_override_level = payload.manual_override_level
    zone.override_reason = payload.override_reason
    zone.verification_status = "modified"

    db.add(VerificationRecord(
        disaster_id=zone.disaster_id,
        entity_type="priority_zone",
        entity_id=zone.id,
        action="MODIFY",
        original_ai_payload=original,
        reviewed_payload={
            "manual_override_score": payload.manual_override_score,
            "manual_override_level": payload.manual_override_level,
            "override_reason": payload.override_reason,
        },
        reviewer_name=payload.reviewer_name,
        notes=payload.override_reason,
        is_demo=zone.is_demo,
    ))
    db.commit()
    db.refresh(zone)
    return zone


@router.get("/resources", response_model=List[ResourceRead])
def list_resources(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(Resource)
    if disaster_id is not None:
        q = q.filter(Resource.disaster_id == disaster_id)
    return q.order_by(Resource.id.asc()).all()


@router.post("/resources", response_model=ResourceRead, status_code=201)
def create_resource(payload: ResourceCreate, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    validate_lat_lon(payload.latitude, payload.longitude)
    avail_qty = payload.available_quantity if payload.available_quantity is not None else payload.quantity
    avail_qty = min(avail_qty, payload.quantity)
    res = Resource(
        disaster_id=disaster.id,
        resource_code=payload.resource_code or f"RES-{uuid.uuid4().hex[:6].upper()}",
        name=payload.name,
        resource_type=payload.resource_type,
        quantity=payload.quantity,
        available_quantity=avail_qty,
        unit=payload.unit,
        latitude=payload.latitude,
        longitude=payload.longitude,
        location_name=payload.location_name,
        availability_status=payload.availability_status,
        operational_status=payload.operational_status,
        capability=payload.capability,
        is_demo=disaster.is_demo,
        provenance="MANUALLY_ASSIGNED",
    )
    db.add(res)
    db.commit()
    db.refresh(res)
    return res


@router.put("/resources/{resource_id}", response_model=ResourceRead)
def update_resource(resource_id: int, payload: ResourceUpdate, db: Session = Depends(get_db)):
    res = ensure_found(db.query(Resource).filter(Resource.id == resource_id).first(), "Resource", resource_id)
    data = payload.model_dump(exclude_unset=True)
    if "latitude" in data or "longitude" in data:
        validate_lat_lon(data.get("latitude", res.latitude), data.get("longitude", res.longitude))
    for k, v in data.items():
        setattr(res, k, v)
    if res.available_quantity > res.quantity:
        res.available_quantity = res.quantity
    db.commit()
    db.refresh(res)
    return res


@router.delete("/resources/{resource_id}", status_code=204)
def delete_resource(resource_id: int, db: Session = Depends(get_db)):
    res = ensure_found(db.query(Resource).filter(Resource.id == resource_id).first(), "Resource", resource_id)
    db.delete(res)
    db.commit()
    return None


@router.get("/planning/assignments", response_model=List[ResourceAssignmentRead])
def list_assignments(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(ResourceAssignment)
    if disaster_id is not None:
        q = q.filter(ResourceAssignment.disaster_id == disaster_id)
    return q.order_by(ResourceAssignment.recommendation_score.desc()).all()


@router.post("/planning/recommend")
def recommend_planning(disaster_id: int = Query(...), db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    res = run_planning_agent(db, disaster)
    return res.output


@router.get("/routes", response_model=List[RouteRecommendationRead])
def list_routes(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(RouteRecommendation)
    if disaster_id is not None:
        q = q.filter(RouteRecommendation.disaster_id == disaster_id)
    return q.order_by(RouteRecommendation.id.desc()).all()


@router.post("/routes/calculate", response_model=RouteRecommendationRead, status_code=201)
def calculate_route(payload: RouteCalculateRequest, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    validate_lat_lon(payload.origin_lat, payload.origin_lon)
    validate_lat_lon(payload.destination_lat, payload.destination_lon)

    segments = db.query(RoadSegment).filter(RoadSegment.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()

    route_info = calculate_route_with_fallback(
        segments=segments,
        blockages=blockages,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        dest_lat=payload.destination_lat,
        dest_lon=payload.destination_lon,
        avoid_uncertain=payload.avoid_uncertain_blockages,
    )

    rec = RouteRecommendation(
        disaster_id=disaster.id,
        resource_id=payload.resource_id,
        priority_zone_id=payload.priority_zone_id,
        origin_name=payload.origin_name,
        origin_lat=payload.origin_lat,
        origin_lon=payload.origin_lon,
        destination_name=payload.destination_name,
        destination_lat=payload.destination_lat,
        destination_lon=payload.destination_lon,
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
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec
