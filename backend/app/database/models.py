"""SQLAlchemy ORM models for all AERIS domain entities."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Disaster(Base):
    __tablename__ = "disasters"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    disaster_type = Column(String(64), nullable=False, default="flood")
    location_name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    center_lat = Column(Float, nullable=True)
    center_lon = Column(Float, nullable=True)
    affected_radius_km = Column(Float, default=5.0)
    status = Column(String(48), default="ACTIVE")
    is_demo = Column(Boolean, default=False, nullable=False, index=True)
    provenance = Column(String(48), default="MANUALLY_ASSIGNED", nullable=False)
    prioritisation_weights = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    files = relationship("UploadedFile", back_populates="disaster", cascade="all, delete-orphan")
    jobs = relationship("AnalysisJob", back_populates="disaster", cascade="all, delete-orphan")
    detections = relationship("Detection", back_populates="disaster", cascade="all, delete-orphan")
    damage_assessments = relationship("DamageAssessment", back_populates="disaster", cascade="all, delete-orphan")
    geo_records = relationship("GeoRecord", back_populates="disaster", cascade="all, delete-orphan")
    road_segments = relationship("RoadSegment", back_populates="disaster", cascade="all, delete-orphan")
    road_blockages = relationship("RoadBlockage", back_populates="disaster", cascade="all, delete-orphan")
    facilities = relationship("CriticalFacility", back_populates="disaster", cascade="all, delete-orphan")
    resources = relationship("Resource", back_populates="disaster", cascade="all, delete-orphan")
    priority_zones = relationship("PriorityZone", back_populates="disaster", cascade="all, delete-orphan")
    assignments = relationship("ResourceAssignment", back_populates="disaster", cascade="all, delete-orphan")
    routes = relationship("RouteRecommendation", back_populates="disaster", cascade="all, delete-orphan")
    verifications = relationship("VerificationRecord", back_populates="disaster", cascade="all, delete-orphan")
    verification_targets = relationship("ActiveVerificationTarget", back_populates="disaster", cascade="all, delete-orphan")
    reports = relationship("Report", back_populates="disaster", cascade="all, delete-orphan")


class UploadedFile(Base):
    __tablename__ = "uploaded_files"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True)
    file_path = Column(String(500), nullable=False)
    annotated_path = Column(String(500), nullable=True)
    file_category = Column(String(32), nullable=False)  # image, geotiff, video, csv, geojson, archive
    mime_type = Column(String(128), nullable=True)
    file_size_bytes = Column(Integer, nullable=False)
    sha256_hash = Column(String(64), nullable=False, index=True)
    upload_status = Column(String(32), default="UPLOADED", nullable=False)
    processing_status = Column(String(32), default="PENDING", nullable=False)
    processing_progress = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    georeferenced = Column(Boolean, default=False, nullable=False)
    crs = Column(String(64), nullable=True)
    center_lat = Column(Float, nullable=True)
    center_lon = Column(Float, nullable=True)
    coordinate_uncertainty_m = Column(Float, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="DIRECT_OBSERVATION", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="files")
    detections = relationship("Detection", back_populates="source_file", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("disaster_id", "sha256_hash", name="uq_disaster_file_hash"),
    )


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    job_key = Column(String(128), nullable=False, index=True)
    state = Column(String(32), default="CREATED", nullable=False)  # CREATED, VALIDATING, PROCESSING, ANALYSING, VERIFYING, COMPLETED, PARTIALLY_COMPLETED, FAILED
    current_step = Column(String(128), default="Queued", nullable=False)
    progress = Column(Integer, default=0, nullable=False)
    file_ids = Column(JSON, default=list, nullable=False)
    summary_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="jobs")
    agent_executions = relationship("AgentExecution", back_populates="job", cascade="all, delete-orphan")


class AgentExecution(Base):
    __tablename__ = "agent_executions"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("analysis_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(64), nullable=False)
    step_order = Column(Integer, nullable=False)
    status = Column(String(32), default="PENDING", nullable=False)  # PENDING, RUNNING, COMPLETED, FAILED, SKIPPED
    execution_mode = Column(String(48), default="DETERMINISTIC", nullable=False)  # DETERMINISTIC, MODEL_INFERENCE, LLM_REASONING, FALLBACK
    input_summary = Column(JSON, nullable=True)
    output_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Integer, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    job = relationship("AnalysisJob", back_populates="agent_executions")


class Detection(Base):
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="CASCADE"), nullable=True, index=True)
    job_id = Column(Integer, ForeignKey("analysis_jobs.id", ondelete="SET NULL"), nullable=True)
    label = Column(String(64), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    bbox_x1 = Column(Float, nullable=False)
    bbox_y1 = Column(Float, nullable=False)
    bbox_x2 = Column(Float, nullable=False)
    bbox_y2 = Column(Float, nullable=False)
    frame_index = Column(Integer, nullable=True)
    frame_timestamp_sec = Column(Float, nullable=True)
    annotated_image_path = Column(String(500), nullable=True)
    model_name = Column(String(128), nullable=False)
    model_mode = Column(String(48), default="YOLO_CPU", nullable=False)  # YOLO_CPU, YOLO_GPU, OPENCV_FALLBACK, SIMULATED
    georeferenced = Column(Boolean, default=False, nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    crs = Column(String(64), nullable=True)
    coordinate_uncertainty_m = Column(Float, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="MODEL_PREDICTION", nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="detections")
    source_file = relationship("UploadedFile", back_populates="detections")


class DamageAssessment(Base):
    __tablename__ = "damage_assessments"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True)
    asset_type = Column(String(64), nullable=False)  # building, road, flood_impact, infrastructure
    asset_name = Column(String(200), nullable=False)
    damage_level = Column(String(48), nullable=False)  # no_visible_damage, minor, moderate, severe, destroyed, unknown_unverified
    confidence = Column(Float, nullable=False)
    uncertainty = Column(Float, default=0.5, nullable=False)
    model_used = Column(String(128), nullable=False)
    model_capabilities = Column(Text, nullable=False)
    model_limitations = Column(Text, nullable=False)
    evidence_summary = Column(Text, default="")
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    georeferenced = Column(Boolean, default=False, nullable=False)
    crs = Column(String(64), nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="HEURISTIC_ESTIMATE", nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)
    reviewed_damage_level = Column(String(48), nullable=True)
    reviewer_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="damage_assessments")


class GeoRecord(Base):
    __tablename__ = "geo_records"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(Integer, ForeignKey("uploaded_files.id", ondelete="SET NULL"), nullable=True)
    record_type = Column(String(64), nullable=False)  # exif_gps, geotiff_bounds, manual_assignment, gcp_validation
    label = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    crs = Column(String(64), default="EPSG:4326", nullable=False)
    uncertainty_m = Column(Float, nullable=True)
    ground_truth_lat = Column(Float, nullable=True)
    ground_truth_lon = Column(Float, nullable=True)
    positional_error_m = Column(Float, nullable=True)
    geometry_geojson = Column(JSON, nullable=True)
    metadata_json = Column(JSON, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="DIRECT_OBSERVATION", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="geo_records")


class RoadSegment(Base):
    __tablename__ = "road_segments"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    segment_code = Column(String(64), nullable=False)
    name = Column(String(200), nullable=False)
    from_node = Column(String(64), nullable=False)
    to_node = Column(String(64), nullable=False)
    from_lat = Column(Float, nullable=False)
    from_lon = Column(Float, nullable=False)
    to_lat = Column(Float, nullable=False)
    to_lon = Column(Float, nullable=False)
    length_km = Column(Float, nullable=False)
    road_class = Column(String(48), default="secondary", nullable=False)
    status = Column(String(32), default="open", nullable=False)  # open, restricted, blocked, uncertain
    source = Column(String(128), default="LOCAL_NETWORK_GRAPH", nullable=False)
    confidence = Column(Float, default=0.7, nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="CALCULATED_GEO", nullable=False)
    observed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="road_segments")


class RoadBlockage(Base):
    __tablename__ = "road_blockages"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    segment_id = Column(Integer, ForeignKey("road_segments.id", ondelete="SET NULL"), nullable=True)
    road_name = Column(String(200), nullable=False)
    blockage_type = Column(String(64), nullable=False)  # floodwater, debris, bridge_damage, landslide, obstacle_unconfirmed
    severity = Column(String(32), default="uncertain", nullable=False)  # passable_with_caution, restricted, impassable, uncertain
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    source = Column(String(64), default="MANUAL_REPORT", nullable=False)
    confidence = Column(Float, default=0.6, nullable=False)
    notes = Column(Text, default="")
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="MANUALLY_ASSIGNED", nullable=False)
    observed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="road_blockages")


class CriticalFacility(Base):
    __tablename__ = "critical_facilities"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    facility_type = Column(String(64), nullable=False)  # hospital, clinic, fire_station, police_station, shelter, eoc, water, power, other
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    operational_status = Column(String(48), default="unverified", nullable=False)  # operational, partially_operational, disrupted, damaged, unverified
    capacity = Column(Integer, nullable=True)
    contact_info = Column(String(200), nullable=True)
    distance_to_nearest_hazard_km = Column(Float, nullable=True)
    notes = Column(Text, default="")
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="DIRECT_OBSERVATION", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="facilities")


class PriorityZone(Base):
    __tablename__ = "priority_zones"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    zone_code = Column(String(64), nullable=False)
    name = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius_m = Column(Float, default=350.0, nullable=False)
    priority_score = Column(Float, nullable=False)
    priority_level = Column(String(32), nullable=False)  # CRITICAL, HIGH, MODERATE, LOW
    confidence = Column(Float, nullable=False)
    uncertainty = Column(Float, nullable=False)
    data_completeness = Column(Float, nullable=False)
    requires_verification = Column(Boolean, default=False, nullable=False)
    population_estimate = Column(Integer, nullable=True)
    factor_breakdown = Column(JSON, nullable=False)
    missing_factors = Column(JSON, default=list, nullable=False)
    evidence_summary = Column(JSON, default=list, nullable=False)
    recommended_action = Column(Text, nullable=False)
    rationale = Column(Text, nullable=False)
    manual_override_score = Column(Float, nullable=True)
    manual_override_level = Column(String(32), nullable=True)
    override_reason = Column(Text, nullable=True)
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="CALCULATED_GEO", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="priority_zones")


class Resource(Base):
    __tablename__ = "resources"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_code = Column(String(64), nullable=False)
    name = Column(String(200), nullable=False)
    resource_type = Column(String(64), nullable=False)  # rescue_team, ambulance, medical_supplies, rescue_equipment, boat, drone, emergency_vehicle, shelter_capacity
    quantity = Column(Integer, default=1, nullable=False)
    available_quantity = Column(Integer, default=1, nullable=False)
    unit = Column(String(48), default="units", nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    location_name = Column(String(200), default="Staging Base")
    availability_status = Column(String(32), default="available", nullable=False)  # available, allocated, unavailable, maintenance
    operational_status = Column(String(32), default="ready", nullable=False)
    capability = Column(String(255), default="")
    assigned_zone_id = Column(Integer, ForeignKey("priority_zones.id", ondelete="SET NULL"), nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="MANUALLY_ASSIGNED", nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="resources")


class ResourceAssignment(Base):
    __tablename__ = "resource_assignments"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="CASCADE"), nullable=False)
    priority_zone_id = Column(Integer, ForeignKey("priority_zones.id", ondelete="CASCADE"), nullable=False)
    allocated_quantity = Column(Integer, default=1, nullable=False)
    distance_km = Column(Float, nullable=True)
    accessibility_status = Column(String(32), default="uncertain", nullable=False)
    recommendation_score = Column(Float, default=0.0, nullable=False)
    rationale = Column(Text, default="")
    shortage_flag = Column(Boolean, default=False, nullable=False)
    alternative_note = Column(Text, nullable=True)
    status = Column(String(48), default="PENDING_OPERATOR_APPROVAL", nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="CALCULATED_GEO", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="assignments")


class RouteRecommendation(Base):
    __tablename__ = "route_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    resource_id = Column(Integer, ForeignKey("resources.id", ondelete="SET NULL"), nullable=True)
    priority_zone_id = Column(Integer, ForeignKey("priority_zones.id", ondelete="SET NULL"), nullable=True)
    origin_name = Column(String(200), nullable=False)
    origin_lat = Column(Float, nullable=False)
    origin_lon = Column(Float, nullable=False)
    destination_name = Column(String(200), nullable=False)
    destination_lat = Column(Float, nullable=False)
    destination_lon = Column(Float, nullable=False)
    primary_route_geojson = Column(JSON, nullable=False)
    alternative_route_geojson = Column(JSON, nullable=True)
    distance_km = Column(Float, nullable=False)
    estimated_time_min = Column(Float, nullable=True)
    alternative_distance_km = Column(Float, nullable=True)
    alternative_time_min = Column(Float, nullable=True)
    routing_engine = Column(String(64), default="LOCAL_GRAPH_FALLBACK", nullable=False)
    route_confidence = Column(Float, default=0.6, nullable=False)
    warnings = Column(JSON, default=list, nullable=False)
    verification_status = Column(String(32), default="unverified", nullable=False)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="CALCULATED_GEO", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="routes")


class VerificationRecord(Base):
    __tablename__ = "verification_records"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    entity_type = Column(String(48), nullable=False)  # detection, damage_assessment, road_blockage, priority_zone, resource_assignment, route_recommendation
    entity_id = Column(Integer, nullable=False)
    action = Column(String(32), nullable=False)  # CONFIRM, REJECT, MODIFY, FLAG_INVESTIGATION
    original_ai_payload = Column(JSON, nullable=False)
    reviewed_payload = Column(JSON, nullable=True)
    reviewer_name = Column(String(128), default="Command Operator", nullable=False)
    notes = Column(Text, default="")
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="verifications")


class ActiveVerificationTarget(Base):
    __tablename__ = "active_verification_targets"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    priority_zone_id = Column(Integer, ForeignKey("priority_zones.id", ondelete="SET NULL"), nullable=True)
    target_name = Column(String(200), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    verification_priority_score = Column(Float, nullable=False)
    uncertainty_score = Column(Float, nullable=False)
    impact_score = Column(Float, nullable=False)
    decision_relevance_score = Column(Float, nullable=False)
    reasons = Column(JSON, default=list, nullable=False)
    explanation = Column(Text, nullable=False)
    assigned_method = Column(String(48), default="unassigned", nullable=False)  # unassigned, drone_observation, field_verification
    task_status = Column(String(32), default="PENDING", nullable=False)  # PENDING, TASKED_MANUAL, COMPLETED
    field_findings = Column(Text, nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="verification_targets")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    disaster_id = Column(Integer, ForeignKey("disasters.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    summary_text = Column(Text, nullable=False)
    report_json = Column(JSON, nullable=False)
    pdf_path = Column(String(500), nullable=True)
    zip_path = Column(String(500), nullable=True)
    is_demo = Column(Boolean, default=False, nullable=False)
    provenance = Column(String(48), default="AI_REASONING", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    disaster = relationship("Disaster", back_populates="reports")
