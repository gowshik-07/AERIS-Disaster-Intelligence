"""Pydantic schemas for request validation and structured API responses."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Disasters ---

class DisasterCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    disaster_type: str = Field(default="flood", max_length=64)
    location_name: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    center_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    center_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    affected_radius_km: float = Field(default=5.0, gt=0, le=500)


class PrioritisationWeightsUpdate(BaseModel):
    damage_severity: float = Field(default=0.25, ge=0, le=1)
    population_exposure: float = Field(default=0.20, ge=0, le=1)
    critical_infrastructure_proximity: float = Field(default=0.15, ge=0, le=1)
    hazard_exposure: float = Field(default=0.15, ge=0, le=1)
    road_inaccessibility: float = Field(default=0.10, ge=0, le=1)
    resource_gap: float = Field(default=0.10, ge=0, le=1)
    time_sensitivity: float = Field(default=0.05, ge=0, le=1)


class DisasterRead(ORMModel):
    id: int
    name: str
    disaster_type: str
    location_name: str
    description: str
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    affected_radius_km: float
    status: str
    is_demo: bool
    provenance: str
    prioritisation_weights: Optional[Dict[str, float]] = None
    created_at: datetime
    updated_at: datetime


# --- Files ---

class ManualGeorefAssign(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    uncertainty_m: float = Field(default=50.0, gt=0, le=100000)
    notes: str = "Manually assigned by operator"


class UploadedFileRead(ORMModel):
    id: int
    disaster_id: int
    original_filename: str
    stored_filename: str
    file_category: str
    mime_type: Optional[str] = None
    file_size_bytes: int
    sha256_hash: str
    upload_status: str
    processing_status: str
    processing_progress: int
    error_message: Optional[str] = None
    georeferenced: bool
    crs: Optional[str] = None
    center_lat: Optional[float] = None
    center_lon: Optional[float] = None
    coordinate_uncertainty_m: Optional[float] = None
    metadata_json: Optional[Dict[str, Any]] = None
    annotated_path: Optional[str] = None
    is_demo: bool
    provenance: str
    created_at: datetime
    updated_at: datetime


# --- Analysis & Agents ---

class AnalysisStartRequest(BaseModel):
    disaster_id: int
    file_ids: List[int] = Field(default_factory=list)
    force_rerun: bool = False
    use_llm_reasoning: bool = False


class AgentExecutionRead(ORMModel):
    id: int
    job_id: int
    agent_name: str
    step_order: int
    status: str
    execution_mode: str
    input_summary: Optional[Dict[str, Any]] = None
    output_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    retry_count: int
    duration_ms: Optional[int] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class AnalysisJobRead(ORMModel):
    id: int
    disaster_id: int
    job_key: str
    state: str
    current_step: str
    progress: int
    file_ids: List[int]
    summary_json: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    is_demo: bool
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    agent_executions: List[AgentExecutionRead] = Field(default_factory=list)


# --- Detections & Damage ---

class DetectionRead(ORMModel):
    id: int
    disaster_id: int
    file_id: Optional[int] = None
    job_id: Optional[int] = None
    label: str
    confidence: float
    bbox_x1: float
    bbox_y1: float
    bbox_x2: float
    bbox_y2: float
    frame_index: Optional[int] = None
    frame_timestamp_sec: Optional[float] = None
    annotated_image_path: Optional[str] = None
    model_name: str
    model_mode: str
    georeferenced: bool
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    crs: Optional[str] = None
    coordinate_uncertainty_m: Optional[float] = None
    is_demo: bool
    provenance: str
    verification_status: str
    created_at: datetime


class DamageAssessmentCreate(BaseModel):
    disaster_id: int
    file_id: Optional[int] = None
    asset_type: str = Field(..., pattern="^(building|road|flood_impact|infrastructure)$")
    asset_name: str = Field(..., min_length=2, max_length=200)
    damage_level: str = Field(
        ...,
        pattern="^(no_visible_damage|minor|moderate|severe|destroyed|unknown_unverified)$",
    )
    confidence: float = Field(default=0.8, ge=0, le=1)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    evidence_summary: str = ""


class DamageAssessmentRead(ORMModel):
    id: int
    disaster_id: int
    file_id: Optional[int] = None
    asset_type: str
    asset_name: str
    damage_level: str
    confidence: float
    uncertainty: float
    model_used: str
    model_capabilities: str
    model_limitations: str
    evidence_summary: str
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    georeferenced: bool
    crs: Optional[str] = None
    is_demo: bool
    provenance: str
    verification_status: str
    reviewed_damage_level: Optional[str] = None
    reviewer_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# --- Georeferencing Validation ---

class GCPValidationSample(BaseModel):
    label: str
    predicted_lat: float = Field(..., ge=-90, le=90)
    predicted_lon: float = Field(..., ge=-180, le=180)
    ground_truth_lat: float = Field(..., ge=-90, le=90)
    ground_truth_lon: float = Field(..., ge=-180, le=180)


class GeorefValidationRequest(BaseModel):
    disaster_id: int
    methodology: str = "WGS84 geodesic error against operator-supplied Ground Control Points"
    samples: List[GCPValidationSample] = Field(..., min_length=1)


# --- Roads & Facilities ---

class RoadBlockageCreate(BaseModel):
    disaster_id: int
    segment_id: Optional[int] = None
    road_name: str = Field(..., min_length=2, max_length=200)
    blockage_type: str = Field(default="floodwater", max_length=64)
    severity: str = Field(
        default="uncertain",
        pattern="^(passable_with_caution|restricted|impassable|uncertain)$",
    )
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    confidence: float = Field(default=0.7, ge=0, le=1)
    notes: str = ""


class RoadBlockageRead(ORMModel):
    id: int
    disaster_id: int
    segment_id: Optional[int] = None
    road_name: str
    blockage_type: str
    severity: str
    latitude: float
    longitude: float
    source: str
    confidence: float
    notes: str
    verification_status: str
    is_demo: bool
    provenance: str
    observed_at: datetime


class RoadSegmentRead(ORMModel):
    id: int
    disaster_id: int
    segment_code: str
    name: str
    from_node: str
    to_node: str
    from_lat: float
    from_lon: float
    to_lat: float
    to_lon: float
    length_km: float
    road_class: str
    status: str
    source: str
    confidence: float
    verification_status: str
    is_demo: bool
    provenance: str
    observed_at: datetime


class CriticalFacilityCreate(BaseModel):
    disaster_id: int
    name: str = Field(..., min_length=2, max_length=200)
    facility_type: str = Field(..., max_length=64)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    operational_status: str = Field(
        default="unverified",
        pattern="^(operational|partially_operational|disrupted|damaged|unverified)$",
    )
    capacity: Optional[int] = Field(default=None, ge=0)
    contact_info: Optional[str] = None
    notes: str = ""


class CriticalFacilityStatusUpdate(BaseModel):
    operational_status: str = Field(
        ...,
        pattern="^(operational|partially_operational|disrupted|damaged|unverified)$",
    )
    verification_status: str = Field(
        default="confirmed",
        pattern="^(unverified|confirmed|rejected|modified|flagged)$",
    )
    notes: Optional[str] = None


class CriticalFacilityRead(ORMModel):
    id: int
    disaster_id: int
    name: str
    facility_type: str
    latitude: float
    longitude: float
    operational_status: str
    capacity: Optional[int] = None
    contact_info: Optional[str] = None
    distance_to_nearest_hazard_km: Optional[float] = None
    notes: str
    verification_status: str
    is_demo: bool
    provenance: str
    created_at: datetime
    updated_at: datetime


# --- Priority ---

class PriorityOverrideRequest(BaseModel):
    manual_override_score: float = Field(..., ge=0, le=100)
    manual_override_level: str = Field(..., pattern="^(CRITICAL|HIGH|MODERATE|LOW)$")
    override_reason: str = Field(..., min_length=3, max_length=500)
    reviewer_name: str = "Command Operator"


class PriorityZoneRead(ORMModel):
    id: int
    disaster_id: int
    zone_code: str
    name: str
    latitude: float
    longitude: float
    radius_m: float
    priority_score: float
    priority_level: str
    confidence: float
    uncertainty: float
    data_completeness: float
    requires_verification: bool
    population_estimate: Optional[int] = None
    factor_breakdown: Dict[str, Any]
    missing_factors: List[str]
    evidence_summary: List[str]
    recommended_action: str
    rationale: str
    manual_override_score: Optional[float] = None
    manual_override_level: Optional[str] = None
    override_reason: Optional[str] = None
    verification_status: str
    is_demo: bool
    provenance: str
    created_at: datetime
    updated_at: datetime


# --- Resources & Planning ---

class ResourceCreate(BaseModel):
    disaster_id: int
    resource_code: Optional[str] = None
    name: str = Field(..., min_length=2, max_length=200)
    resource_type: str = Field(..., max_length=64)
    quantity: int = Field(default=1, ge=1)
    available_quantity: Optional[int] = Field(default=None, ge=0)
    unit: str = "units"
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    location_name: str = "Staging Base"
    availability_status: str = Field(
        default="available",
        pattern="^(available|allocated|unavailable|maintenance)$",
    )
    operational_status: str = "ready"
    capability: str = ""


class ResourceUpdate(BaseModel):
    name: Optional[str] = None
    quantity: Optional[int] = Field(default=None, ge=1)
    available_quantity: Optional[int] = Field(default=None, ge=0)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    location_name: Optional[str] = None
    availability_status: Optional[str] = Field(
        default=None,
        pattern="^(available|allocated|unavailable|maintenance)$",
    )
    operational_status: Optional[str] = None
    capability: Optional[str] = None


class ResourceRead(ORMModel):
    id: int
    disaster_id: int
    resource_code: str
    name: str
    resource_type: str
    quantity: int
    available_quantity: int
    unit: str
    latitude: float
    longitude: float
    location_name: str
    availability_status: str
    operational_status: str
    capability: str
    assigned_zone_id: Optional[int] = None
    is_demo: bool
    provenance: str
    updated_at: datetime


class ResourceAssignmentRead(ORMModel):
    id: int
    disaster_id: int
    resource_id: int
    priority_zone_id: int
    allocated_quantity: int
    distance_km: Optional[float] = None
    accessibility_status: str
    recommendation_score: float
    rationale: str
    shortage_flag: bool
    alternative_note: Optional[str] = None
    status: str
    verification_status: str
    is_demo: bool
    provenance: str
    created_at: datetime


class RouteCalculateRequest(BaseModel):
    disaster_id: int
    resource_id: Optional[int] = None
    priority_zone_id: Optional[int] = None
    origin_name: str = "Staging Point"
    origin_lat: float = Field(..., ge=-90, le=90)
    origin_lon: float = Field(..., ge=-180, le=180)
    destination_name: str = "Target Zone"
    destination_lat: float = Field(..., ge=-90, le=90)
    destination_lon: float = Field(..., ge=-180, le=180)
    avoid_uncertain_blockages: bool = False


class RouteRecommendationRead(ORMModel):
    id: int
    disaster_id: int
    resource_id: Optional[int] = None
    priority_zone_id: Optional[int] = None
    origin_name: str
    origin_lat: float
    origin_lon: float
    destination_name: str
    destination_lat: float
    destination_lon: float
    primary_route_geojson: Dict[str, Any]
    alternative_route_geojson: Optional[Dict[str, Any]] = None
    distance_km: float
    estimated_time_min: Optional[float] = None
    alternative_distance_km: Optional[float] = None
    alternative_time_min: Optional[float] = None
    routing_engine: str
    route_confidence: float
    warnings: List[str]
    verification_status: str
    is_demo: bool
    provenance: str
    created_at: datetime


# --- Verification & Active Verification ---

class VerificationActionRequest(BaseModel):
    disaster_id: int
    entity_type: str = Field(
        ...,
        pattern="^(detection|damage_assessment|road_blockage|priority_zone|resource_assignment|route_recommendation)$",
    )
    entity_id: int
    action: str = Field(..., pattern="^(CONFIRM|REJECT|MODIFY|FLAG_INVESTIGATION)$")
    reviewed_payload: Optional[Dict[str, Any]] = None
    reviewer_name: str = "Command Operator"
    notes: str = ""


class VerificationRecordRead(ORMModel):
    id: int
    disaster_id: int
    entity_type: str
    entity_id: int
    action: str
    original_ai_payload: Dict[str, Any]
    reviewed_payload: Optional[Dict[str, Any]] = None
    reviewer_name: str
    notes: str
    is_demo: bool
    created_at: datetime


class ActiveTargetTaskUpdate(BaseModel):
    assigned_method: str = Field(..., pattern="^(unassigned|drone_observation|field_verification)$")
    task_status: str = Field(default="TASKED_MANUAL", pattern="^(PENDING|TASKED_MANUAL|COMPLETED)$")
    field_findings: Optional[str] = None


class ActiveVerificationTargetRead(ORMModel):
    id: int
    disaster_id: int
    priority_zone_id: Optional[int] = None
    target_name: str
    latitude: float
    longitude: float
    verification_priority_score: float
    uncertainty_score: float
    impact_score: float
    decision_relevance_score: float
    reasons: List[str]
    explanation: str
    assigned_method: str
    task_status: str
    field_findings: Optional[str] = None
    is_demo: bool
    created_at: datetime
    updated_at: datetime


# --- Reports ---

class ReportGenerateRequest(BaseModel):
    disaster_id: int
    title: Optional[str] = None
    include_simulated_disclaimer: bool = True


class ReportRead(ORMModel):
    id: int
    disaster_id: int
    title: str
    summary_text: str
    report_json: Dict[str, Any]
    pdf_path: Optional[str] = None
    zip_path: Optional[str] = None
    is_demo: bool
    provenance: str
    created_at: datetime
