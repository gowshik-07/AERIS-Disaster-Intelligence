# AERIS — Agentic Emergency Response & Intelligence System

> **"From Disaster Data to Response Decisions."**

AERIS is an end-to-end, locally runnable, full-stack Agentic AI disaster assessment and emergency-response **decision-support** platform. It transforms aerial/satellite imagery, UAV video, geospatial datasets, road network graphs, and facility inventories into explainable priority rankings, resource allocation recommendations, deployment routes, human-in-the-loop verification queues, and georeferenced assessment packages.

> [!IMPORTANT]
> **Epistemic & Operational Integrity Notice**
> - AERIS is a **decision-support prototype**, NOT an autonomous emergency dispatch or drone-control system.
> - Every record carries explicit provenance (`DIRECT_OBSERVATION`, `MODEL_PREDICTION`, `HEURISTIC_ESTIMATE`, `CALCULATED_GEO`, `AI_REASONING`, `MANUALLY_ASSIGNED`, `HUMAN_VERIFIED`, `SIMULATED`).
> - Synthetic demonstration data is always isolated (`is_demo=True`) and bannered: **"SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS."**
> - The official 10-metre positional accuracy target is **never claimed** unless Ground Control Points (GCPs) are supplied and measured.

---

## 1. Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                 REACT + TYPESCRIPT + TAILWIND COMMAND CENTRE                 │
│  Dashboard (Recharts) │ Geospatial Map (Leaflet) │ Upload & CV │ HITL Audit  │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │ REST / JSON / Multipart / File Stream
┌───────────────────────────────────────▼──────────────────────────────────────┐
│                         FASTAPI BACKEND (PYTHON 3.12)                        │
│                                                                              │
│  Central Orchestrator State Machine (CREATED -> VALIDATING -> PROCESSING ->  │
│  ANALYSING -> VERIFYING -> COMPLETED / PARTIALLY_COMPLETED / FAILED)         │
│                                                                              │
│  1. DataIntakeAgent      4. GeospatialAgent         7. ResponsePlanningAgent │
│  2. VisionAnalysisAgent  5. AccessibilityAgent      8. VerificationAgent     │
│  3. DamageAssessmentAgent 6. PrioritisationAgent    9. ReportingAgent        │
└───────────┬──────────────────────┬─────────────────────────┬─────────────────┘
            │                      │                         │
┌───────────▼──────────┐ ┌─────────▼──────────┐ ┌────────────▼─────────────────┐
│  CV & Damage Engine  │ │ Geospatial & Route │ │   SQLite (aeris.db) & Files  │
│ - Ultralytics YOLOv8 │ │ - PyProj (WGS84)   │ │ - SQLAlchemy ORM (16 tables) │
│ - OpenCV HOG/Contour │ │ - Rasterio GeoTIFF │ │ - Uploads / Annotated PNGs   │
│   CPU fallback       │ │ - NetworkX / OSRM  │ │ - PDF (ReportLab) / ZIP      │
└──────────────────────┘ └────────────────────┘ └──────────────────────────────┘
```

---

## 2. Project Structure

```
AERIS/
├── .env.example                    # Environment configuration template (placeholders only)
├── .gitignore
├── IMPLEMENTATION_PLAN.md          # Requirement-to-module mapping
├── BUILD_STATUS.md                 # Honest build & verification log
├── README.md
├── backend/
│   ├── requirements.txt            # Pinned Python dependencies
│   ├── app/
│   │   ├── main.py                 # FastAPI app, CORS, lifespan DB init, exception handlers
│   │   ├── config.py               # Pydantic BaseSettings
│   │   ├── api/routes/             # Modular REST routes (disasters, upload, analysis, detections,
│   │   │                           # geospatial, roads, planning, verification, reports)
│   │   ├── agents/                 # Orchestrator + 9 structured specialized agents + DB tracker
│   │   ├── database/               # SQLAlchemy engine, 16 ORM models, Pydantic schemas
│   │   ├── services/               # CV, video sampling, damage interface, georeferencing,
│   │   │                           # NetworkX/OSRM routing, prioritisation, active verification,
│   │   │                           # resource allocation, exports, ReportLab PDF, demo seeder
│   │   └── utils/                  # File/magic-byte/zip-slip/coord validation, logging, errors
│   └── tests/                      # Pytest integration & unit suite
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx                 # Main command shell & persistent state sync
        ├── services/api.ts         # Typed REST client
        ├── types/index.ts          # Domain TypeScript interfaces
        ├── components/             # Sidebar, Navbar, MapView (Leaflet), Charts (Recharts),
        │                           # AgentStatus, DashboardCard, ProvenanceBadge
        ├── pages/                  # All 10 operational views
        └── test/                   # Vitest + Testing Library tests
```

---

## 3. Technology Stack

- **Frontend**: React 18, TypeScript, Vite 6, Tailwind CSS 3, Leaflet 1.9, Recharts 2, Lucide Icons, Vitest + React Testing Library.
- **Backend**: Python 3.12, FastAPI 0.115, Uvicorn, Pydantic v2, SQLAlchemy 2.0, SQLite (`aeris.db`, PostgreSQL/PostGIS-compatible via `DATABASE_URL`).
- **Computer Vision & Geospatial**: OpenCV (`opencv-python-headless`), Pillow, PyProj (WGS84 geodesic), Shapely, Rasterio (GeoTIFF CRS/affine), NetworkX (local road graph + optional OSRM), ReportLab (PDF), optional Ultralytics YOLOv8.
- **Optional LLM Reasoning**: Backend-only `httpx` integration for Gemini or OpenAI (`LLM_PROVIDER=none` deterministic mode by default).

---

## 4. Installation & Setup

### Prerequisites
- Python 3.12+
- Node.js 20+ / 22 LTS and npm

### Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

> **Note on Ultralytics / PyTorch & Serverless Deployment**: Core runtime dependencies are in `backend/requirements.txt` (under ~350 MB unpacked, compatible with Vercel's 500 MB Python Function limit). Optional YOLOv8/PyTorch weights are separated into `backend/requirements-ml.txt` because CUDA PyTorch wheels (~5.5 GB) exceed serverless limits. To enable local YOLOv8 inference, run `.\.venv\Scripts\python.exe -m pip install -r requirements-ml.txt` (or install CPU-only PyTorch first via `pip install torch --index-url https://download.pytorch.org/whl/cpu`). When `ultralytics` or weights are unavailable, AERIS automatically activates `OPENCV_FALLBACK`.
>
> On Vercel (`VERCEL=1`), writable SQLite/storage paths automatically default to `/tmp` (ephemeral across cold starts); set `DATABASE_URL` to a managed PostgreSQL URL for persistent cloud storage.

### Frontend Setup
```powershell
cd frontend
npm.cmd install
```
*(On Windows PowerShell with restricted script execution policy, use `npm.cmd` instead of `npm`.)*

### Environment Configuration
Copy `.env.example` to `backend/.env` (optional; safe local defaults apply automatically):
```powershell
copy .env.example backend\.env
```
Key variables:
- `DATABASE_URL`: defaults to `sqlite:///./aeris.db`
- `USE_YOLO`: `true` or `false` (`YOLOv8` vs `OPENCV_FALLBACK`)
- `DAMAGE_MODEL_PATH`: optional path to validated structural damage weights (leave empty for heuristic + human-review mode)
- `OSRM_BASE_URL`: optional OSRM routing endpoint (falls back to `LOCAL_GRAPH_FALLBACK`)
- `LLM_PROVIDER`: `none` (default deterministic), `gemini`, or `openai` (set `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env`, never in frontend code)

### Database Setup
SQLite tables initialize automatically on FastAPI startup via `init_db()` in `app/main.py` (`lifespan`).

---

## 5. Running the Application

Start the **Backend** (port `8000`):
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
FastAPI Swagger/OpenAPI docs are available at `http://127.0.0.1:8000/docs`.

Start the **Frontend** (port `5173`):
```powershell
cd frontend
npm.cmd run dev
```
Open `http://localhost:5173` in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

### Using Demo Mode
1. Click **Load Demo Scenario** in the top bar (calls `POST /api/demo/seed`).
2. AERIS generates 3 synthetic aerial PNGs, a 6-node road network with 8 segments, 2 blockage reports, 4 critical facilities, 4 priority zones, and 4 rescue resources, then executes the full 9-agent pipeline.
3. All demo views display the amber warning banner: `SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.`
4. Click **Reset Demo** (`POST /api/demo/reset`) to wipe and reseed only `is_demo=true` records while preserving any live incidents you created.

---

## 6. Running Tests & Build Checks

### Backend (`pytest`)
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (`tsc`, `vite build`, `vitest`)
```powershell
cd frontend
npm.cmd run build
npm.cmd test
```

---

## 7. Known Limitations & Honest Disclosures

1. **Computer Vision**: Generic COCO `YOLOv8` (and the CPU `OPENCV_FALLBACK` HOG+contour detector) detects objects such as people and vehicles; it **cannot** classify structural building collapse or flood damage severity.
2. **Damage Assessment**: Without user-supplied validated weights in `DAMAGE_MODEL_PATH`, damage assessment runs `AERIS-Visual-Flood-Texture-Heuristic-v1` (`HEURISTIC_ESTIMATE`) and marks all results `unverified` for human review.
3. **Georeferencing & 10m Target**: Uploaded images without EXIF GPS or GeoTIFF CRS metadata remain ungeoreferenced and are omitted from GeoJSON exports unless manually assigned (`MANUALLY_ASSIGNED`). The 10-metre accuracy target is only evaluated when Ground Control Points are submitted via `POST /api/georeferencing/validate`. NavIC positioning is never fabricated.
4. **Routing & Active Verification**: Without `OSRM_BASE_URL`, routing uses a local NetworkX graph (`LOCAL_GRAPH_FALLBACK`) with nominal average speed estimates. Active verification uses a transparent heuristic Verification Priority Score (`VPS`), not Bayesian information gain, and never triggers autonomous drone flight.
5. **Basemap Tiles**: Leaflet map basemap tiles require internet access to CARTO/OpenStreetMap; offline environments show a graceful tile-unavailable notice while keeping vector intelligence layers active.
6. **Human Safety**: Detected person counts represent visual detections only, never confirmed trapped survivor counts. No external emergency services are dispatched automatically.
"# AERIS-Disaster-Intelligence" 
