export type ProvenanceTag =
  | 'DIRECT_OBSERVATION'
  | 'MODEL_PREDICTION'
  | 'HEURISTIC_ESTIMATE'
  | 'CALCULATED_GEO'
  | 'AI_REASONING'
  | 'MANUALLY_ASSIGNED'
  | 'HUMAN_VERIFIED'
  | 'SIMULATED'
  | string;

export interface Disaster {
  id: number;
  name: string;
  disaster_type: string;
  location_name: string;
  description: string;
  center_lat: number | null;
  center_lon: number | null;
  affected_radius_km: number;
  status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  prioritisation_weights: Record<string, number> | null;
  created_at: string;
  updated_at: string;
}

export interface UploadedFile {
  id: number;
  disaster_id: number;
  original_filename: string;
  stored_filename: string;
  file_category: string;
  mime_type: string | null;
  file_size_bytes: number;
  sha256_hash: string;
  upload_status: string;
  processing_status: string;
  processing_progress: number;
  error_message: string | null;
  georeferenced: boolean;
  crs: string | null;
  center_lat: number | null;
  center_lon: number | null;
  coordinate_uncertainty_m: number | null;
  metadata_json: Record<string, any> | null;
  annotated_path: string | null;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
  updated_at: string;
}

export interface AgentExecution {
  id: number;
  job_id: number;
  agent_name: string;
  step_order: number;
  status: string;
  execution_mode: string;
  input_summary: Record<string, any> | null;
  output_json: Record<string, any> | null;
  error_message: string | null;
  retry_count: number;
  duration_ms: number | null;
  started_at: string | null;
  completed_at: string | null;
}

export interface AnalysisJob {
  id: number;
  disaster_id: number;
  job_key: string;
  state: string;
  current_step: string;
  progress: number;
  file_ids: number[];
  summary_json: Record<string, any> | null;
  error_message: string | null;
  is_demo: boolean;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  agent_executions: AgentExecution[];
}

export interface Detection {
  id: number;
  disaster_id: number;
  file_id: number | null;
  job_id: number | null;
  label: string;
  confidence: number;
  bbox_x1: number;
  bbox_y1: number;
  bbox_x2: number;
  bbox_y2: number;
  frame_index: number | null;
  frame_timestamp_sec: number | null;
  annotated_image_path: string | null;
  model_name: string;
  model_mode: string;
  georeferenced: boolean;
  latitude: number | null;
  longitude: number | null;
  crs: string | null;
  coordinate_uncertainty_m: number | null;
  is_demo: boolean;
  provenance: ProvenanceTag;
  verification_status: string;
  created_at: string;
}

export interface DamageAssessment {
  id: number;
  disaster_id: number;
  file_id: number | null;
  asset_type: string;
  asset_name: string;
  damage_level: string;
  confidence: number;
  uncertainty: number;
  model_used: string;
  model_capabilities: string;
  model_limitations: string;
  evidence_summary: string;
  latitude: number | null;
  longitude: number | null;
  georeferenced: boolean;
  crs: string | null;
  is_demo: boolean;
  provenance: ProvenanceTag;
  verification_status: string;
  reviewed_damage_level: string | null;
  reviewer_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface RoadSegment {
  id: number;
  disaster_id: number;
  segment_code: string;
  name: string;
  from_node: string;
  to_node: string;
  from_lat: number;
  from_lon: number;
  to_lat: number;
  to_lon: number;
  length_km: number;
  road_class: string;
  status: string;
  source: string;
  confidence: number;
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  observed_at: string;
}

export interface RoadBlockage {
  id: number;
  disaster_id: number;
  segment_id: number | null;
  road_name: string;
  blockage_type: string;
  severity: string;
  latitude: number;
  longitude: number;
  source: string;
  confidence: number;
  notes: string;
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  observed_at: string;
}

export interface CriticalFacility {
  id: number;
  disaster_id: number;
  name: string;
  facility_type: string;
  latitude: number;
  longitude: number;
  operational_status: string;
  capacity: number | null;
  contact_info: string | null;
  distance_to_nearest_hazard_km: number | null;
  notes: string;
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
  updated_at: string;
}

export interface PriorityZone {
  id: number;
  disaster_id: number;
  zone_code: string;
  name: string;
  latitude: number;
  longitude: number;
  radius_m: number;
  priority_score: number;
  priority_level: string;
  confidence: number;
  uncertainty: number;
  data_completeness: number;
  requires_verification: boolean;
  population_estimate: number | null;
  factor_breakdown: Record<string, any>;
  missing_factors: string[];
  evidence_summary: string[];
  recommended_action: string;
  rationale: string;
  manual_override_score: number | null;
  manual_override_level: string | null;
  override_reason: string | null;
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
  updated_at: string;
}

export interface Resource {
  id: number;
  disaster_id: number;
  resource_code: string;
  name: string;
  resource_type: string;
  quantity: number;
  available_quantity: number;
  unit: string;
  latitude: number;
  longitude: number;
  location_name: string;
  availability_status: string;
  operational_status: string;
  capability: string;
  assigned_zone_id: number | null;
  is_demo: boolean;
  provenance: ProvenanceTag;
  updated_at: string;
}

export interface ResourceAssignment {
  id: number;
  disaster_id: number;
  resource_id: number;
  priority_zone_id: number;
  allocated_quantity: number;
  distance_km: number | null;
  accessibility_status: string;
  recommendation_score: number;
  rationale: string;
  shortage_flag: boolean;
  alternative_note: string | null;
  status: string;
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
}

export interface RouteRecommendation {
  id: number;
  disaster_id: number;
  resource_id: number | null;
  priority_zone_id: number | null;
  origin_name: string;
  origin_lat: number;
  origin_lon: number;
  destination_name: string;
  destination_lat: number;
  destination_lon: number;
  primary_route_geojson: any;
  alternative_route_geojson: any | null;
  distance_km: number;
  estimated_time_min: number | null;
  alternative_distance_km: number | null;
  alternative_time_min: number | null;
  routing_engine: string;
  route_confidence: number;
  warnings: string[];
  verification_status: string;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
}

export interface VerificationRecord {
  id: number;
  disaster_id: number;
  entity_type: string;
  entity_id: number;
  action: string;
  original_ai_payload: Record<string, any>;
  reviewed_payload: Record<string, any> | null;
  reviewer_name: string;
  notes: string;
  is_demo: boolean;
  created_at: string;
}

export interface ActiveVerificationTarget {
  id: number;
  disaster_id: number;
  priority_zone_id: number | null;
  target_name: string;
  latitude: number;
  longitude: number;
  verification_priority_score: number;
  uncertainty_score: number;
  impact_score: number;
  decision_relevance_score: number;
  reasons: string[];
  explanation: string;
  assigned_method: string;
  task_status: string;
  field_findings: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface Report {
  id: number;
  disaster_id: number;
  title: string;
  summary_text: string;
  report_json: Record<string, any>;
  pdf_path: string | null;
  zip_path: string | null;
  is_demo: boolean;
  provenance: ProvenanceTag;
  created_at: string;
}

export interface DashboardSummary {
  has_active_scenario: boolean;
  disaster?: Disaster;
  is_demo?: boolean;
  simulation_banner?: string | null;
  kpis?: Record<string, number>;
  latest_job?: {
    id: number;
    state: string;
    current_step: string;
    progress: number;
    completed_at: string | null;
  } | null;
  charts?: {
    damage_distribution: { name: string; value: number }[];
    priority_distribution: { name: string; value: number }[];
    resource_allocation: { name: string; value: number }[];
    detection_confidence: { band: string; count: number }[];
    detection_labels: { name: string; value: number }[];
    analysis_timeline: any[];
  };
  vision_runtime: {
    ultralytics_installed: boolean;
    yolo_loaded: boolean;
    device: string;
    fallback_active: boolean;
    fallback_reason: string | null;
    capability_note: string;
  };
}
