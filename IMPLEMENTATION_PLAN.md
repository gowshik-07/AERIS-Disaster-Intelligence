# AERIS — Implementation Plan

**Project**: AERIS — Agentic Emergency Response & Intelligence System  
**Tagline**: *From Disaster Data to Response Decisions.*

---

## 1. Architecture Overview

AERIS is an end-to-end, locally runnable, full-stack disaster assessment and emergency response decision-support platform built with clear separation between **Frontend (React + TypeScript + Vite + Tailwind + Leaflet + Recharts)** and **Backend (Python + FastAPI + SQLAlchemy + SQLite + OpenCV/YOLOv8 + Geospatial/NetworkX + ReportLab)**.

### Core Pipeline
```
DATA INPUT → INTAKE VALIDATION → VISION ANALYSIS → DAMAGE ASSESSMENT
→ GEOREFERENCING → GIS SPATIAL ANALYSIS → ROAD ACCESSIBILITY
→ PRIORITISATION → RESPONSE PLANNING → CONSISTENCY VERIFICATION
→ HUMAN REVIEW (HITL) → DASHBOARD & MAP → REPORTS & EXPORTS
```

### Provenance & Epistemic Integrity
Every record carries explicit provenance metadata so simulated, heuristic, model-predicted, deterministic, and human-verified information are never conflated:
- `DIRECT_OBSERVATION` — Uploaded imagery, EXIF GPS, GeoTIFF bounds, CSV/GeoJSON records
- `MODEL_PREDICTION` — YOLOv8 object detections, optional damage model predictions
- `HEURISTIC_ESTIMATE` — Fallback visual/CV indicators (explicitly labelled unvalidated)
- `CALCULATED_GEO` — PyProj geodesic distances, NetworkX shortest paths, spatial intersections
- `AI_REASONING` — Grounded explanation synthesis (optional backend LLM or deterministic template)
- `MANUALLY_ASSIGNED` — Operator-entered coordinates or manual overrides
- `HUMAN_VERIFIED` — Operator-confirmed/modified records with preserved audit trail
- `SIMULATED` — Synthetic demonstration scenario (`is_demo = true`)

---

## 2. Requirement-to-Module Mapping

| Requirement / Module | Backend Files | Frontend Files | Verification / Tests | Known Limitations & Fallbacks |
|---|---|---|---|---|
| **M1: Command Centre Dashboard** | `app/api/routes/dashboard.py`, `app/api/routes/disasters.py` | `src/pages/Dashboard.tsx`, `src/components/DashboardCard.tsx`, `src/components/Charts.tsx`, `src/components/AgentStatus.tsx` | API integration test for `/api/dashboard/summary`, UI render check | Uses SQLite; live polling/refresh instead of WebSocket cluster |
| **M2: Disaster Data Upload** | `app/api/routes/upload.py`, `app/utils/validation.py` | `src/pages/UploadAnalysis.tsx`, `src/components/UploadPanel.tsx` | Upload validation tests (bad MIME, oversize, path traversal, zip-slip, duplicate hash) | Max file size enforced; safe ZIP extraction only extracts allowlisted types |
| **M3: AI Image & Video Analysis** | `app/services/image_processing.py`, `app/services/video_processing.py`, `app/api/routes/detections.py` | `src/components/DetectionOverlay.tsx`, `src/pages/UploadAnalysis.tsx` | Image & sampled-frame detection test, annotated PNG generation test | Generic COCO YOLOv8 detects people/vehicles/boats, NOT structural damage; CPU OpenCV HOG+contour fallback if weights/Ultralytics unavailable |
| **M4: Damage Assessment** | `app/services/damage_assessment.py`, `app/api/routes/damage.py` | `src/pages/DamageAssessment.tsx` | Damage record creation, heuristic/model mode disclosure, manual update test | No bundled xBD structural-damage weights; uses pluggable interface + clearly labelled `HEURISTIC_UNVERIFIED` / `SIMULATED` / `MANUAL` modes |
| **M5: Georeferencing & Validation** | `app/services/georeferencing.py`, `app/api/routes/geospatial.py` | `src/pages/MapIntelligence.tsx`, `src/pages/Settings.tsx` | EXIF extraction, CRS reprojection, GCP 10m validation error math test | Unreferenced images are never given fake lat/lon; require manual assignment; 10m target only reported if GCPs are supplied and measured |
| **M6: Geospatial Command Map** | `app/api/routes/geospatial.py` (`/api/map-data`) | `src/pages/MapIntelligence.tsx`, `src/components/MapView.tsx` | `/api/map-data` schema & filter tests, Vite build verification | Requires internet for OSM/Carto dark tiles; shows graceful offline notice if tiles fail |
| **M7: Road Accessibility Analysis** | `app/services/routing.py`, `app/api/routes/roads.py` | `src/pages/RoadAnalysis.tsx` | Blockage CRUD, NetworkX shortest & alternate path test, uncertain blockage handling | Uses local NetworkX graph (or optional OSRM URL if configured); clearly labelled `LOCAL_GRAPH_FALLBACK` |
| **M8: Critical Facilities** | `app/api/routes/facilities.py` | `src/pages/RoadAnalysis.tsx` / `src/pages/MapIntelligence.tsx` | CSV/GeoJSON import, status update, geodesic distance calculation test | Imported facilities default to `unverified` operational status |
| **M9: Agentic AI Workflow** | `app/agents/orchestrator.py`, `app/agents/*.py` (9 agents) | `src/components/AgentStatus.tsx`, `src/pages/Dashboard.tsx` | End-to-end orchestrator state machine test, partial-failure recovery test | Deterministic execution by default; optional backend LLM reasoning via env key (`GEMINI_API_KEY` / `OPENAI_API_KEY`) |
| **M10: Disaster Prioritisation Engine** | `app/services/prioritisation.py`, `app/api/routes/priority.py` | `src/pages/Prioritisation.tsx`, `src/components/PriorityPanel.tsx` | Weighted score calculation, missing-factor uncertainty penalty, human override audit test | Decision-support score only; configurable weights; never equates person detections with trapped survivors |
| **M11: Active Verification & Info Gain** | `app/services/active_verification.py`, `app/api/routes/verification.py` | `src/pages/Verification.tsx` | Verification Priority Score ranking & drone/field tasking status test | Transparent heuristic Verification Priority Score (not Bayesian info gain); no autonomous drone control |
| **M12: Resource Management** | `app/services/resource_allocation.py`, `app/api/routes/resources.py` | `src/pages/ResourcePlanning.tsx`, `src/components/ResourcePanel.tsx` | Resource CRUD, no double-allocation test, shortage detection test | Decision-support recommendations only; never dispatches real emergency services |
| **M13: Route & Deployment Planning** | `app/services/routing.py`, `app/api/routes/planning.py` | `src/pages/ResourcePlanning.tsx` | Primary + alternative route calculation, manual override recalculation test | Travel time uses configurable average speed over road graph; clearly labelled estimated |
| **M14: Human Verification (HITL)** | `app/api/routes/verification.py` | `src/pages/Verification.tsx`, `src/components/VerificationPanel.tsx` | Confirm/Reject/Modify/Flag + original AI payload preservation test | Single-operator prototype (reviewer name field, no multi-tenant SSO) |
| **M15: Report Generation** | `app/services/report_generation.py`, `app/api/routes/reports.py` | `src/pages/Reports.tsx` | PDF, JSON, and ZIP assessment package generation tests | PDF rendered via ReportLab with simulated-data watermark when `is_demo=True` |
| **M16: GeoJSON & CSV Export** | `app/services/export_service.py`, `app/api/routes/reports.py` | `src/pages/Reports.tsx` | Valid GeoJSON FeatureCollection & CSV export tests; excludes ungeoreferenced records | Ungeoreferenced detections omitted from GeoJSON and counted in export metadata |
| **Demo Mode** | `app/services/demo_seed.py`, `app/api/routes/demo.py` | Global Demo Banner & Controls | Seed, full workflow run, reset-demo isolation test (live data preserved) | Synthetic flood scenario with generated sample aerial PNGs |

---

## 3. Staged Execution Plan

- **Stage 1**: Environment setup, directory structure, config, `.env.example`, database models & initialization.
- **Stage 2**: Core backend services (validation, upload, CV/YOLO + fallback, damage interface, georeferencing + 10m validation, routing/NetworkX, prioritisation, active verification, resource allocation, exports & PDF reports).
- **Stage 3**: Agentic AI Orchestrator + 9 specialized structured agents + Demo Scenario Seeder + all REST API routes.
- **Stage 4**: Backend test suite (`pytest`) covering every module, edge case, failure mode, and integration workflow.
- **Stage 5**: React + TypeScript + Vite + Tailwind CSS dark command-centre frontend across all pages, interactive Leaflet map, Recharts visualizations, upload queue, HITL verification, and exports.
- **Stage 6**: Full integration verification — frontend build (`tsc` + `vite build`), frontend tests, backend + frontend live smoke test, and documentation (`README.md`, `BUILD_STATUS.md`).
