# AERIS — Build Status

Last Updated: 2026-12-01

| Stage | Description | Status | Notes / Evidence |
|---|---|---|---|
| Stage 0 | Workspace & runtime inspection | DONE | Python 3.12.10 (`backend/.venv`) and user-local Node.js v22.14.0 / npm 10.9.2 verified |
| Stage 1 | Backend skeleton, config, SQLite DB schema | DONE | 16 SQLAlchemy ORM models, Pydantic v2 schemas, `init_db()` on lifespan, `.env.example` |
| Stage 2 | Core CV, geospatial, routing, prioritisation, export services | DONE | OpenCV HOG+contour fallback + optional YOLOv8 hook, PyProj/Rasterio GeoTIFF, NetworkX + optional OSRM, weighted prioritisation with missing-factor accounting, active verification VPS, ReportLab PDF + GeoJSON/CSV/ZIP |
| Stage 3 | 9-agent orchestrator, demo seeder, FastAPI routes | DONE | State-machine orchestrator (`DataIntakeAgent`..`ReportingAgent`), bounded retry & partial-failure preservation, isolated `is_demo` flood scenario seeder & reset |
| Stage 4 | Backend pytest suite & fixes | DONE | `pytest -v`: **10 passed in 7.67s** (`test_api_workflow.py` + `test_services_unit.py`) |
| Stage 5 | React + TS + Tailwind + Leaflet + Recharts frontend | DONE | Dark command-centre UI across 10 pages; fixed OSM dark-filtered basemap tiles (replaced Carto API-key tiles), agent card badge clipping, and upload table overflow |
| Stage 6 | Build, live E2E verification, README & final audit | DONE | Live browser E2E verification on `http://127.0.0.1:5173`, live HTTP checks on HITL/active verification/CSV/GeoJSON/PDF/ZIP, `tsc -b && vite build` passed (`2014 modules`), `vitest run` passed (`1/1`), `README.md` completed |

## Unverified / External Dependencies
- `ultralytics` YOLOv8 weights download & GPU CUDA inference were not executed due to PyPI CUDA wheel download timeout; CPU OpenCV HOG+contour fallback (`OPENCV_FALLBACK`) is active and verified.
- External `OSRM_BASE_URL` and external LLM APIs (`GEMINI_API_KEY`, `OPENAI_API_KEY`) were not tested against live remote credentials; deterministic & `LOCAL_GRAPH_FALLBACK` paths are verified.
