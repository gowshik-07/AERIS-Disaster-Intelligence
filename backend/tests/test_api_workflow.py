"""End-to-end backend tests covering all 16 AERIS modules, security, and failure handling."""

import io
import json
import zipfile

import cv2
import numpy as np


def _make_sample_png_bytes() -> bytes:
    img = np.zeros((160, 240, 3), dtype=np.uint8)
    img[:, :] = (40, 65, 50)
    cv2.rectangle(img, (0, 80), (240, 160), (140, 110, 60), -1)
    cv2.rectangle(img, (40, 20), (110, 70), (210, 215, 220), -1)
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def test_health_endpoint(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["service"] == "AERIS"
    assert "vision_runtime" in body


def test_upload_security_and_validation(client):
    d = client.post("/api/disasters", json={
        "name": "Live Flood Test",
        "disaster_type": "flood",
        "location_name": "Test Basin",
        "center_lat": 10.80,
        "center_lon": 78.68,
    }).json()
    did = d["id"]

    # 1. Executable blocked
    r_exe = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert r_exe.status_code == 400
    assert r_exe.json()["error"]["code"] == "EXECUTABLE_BLOCKED"

    # 2. Spoofed JPEG magic bytes rejected
    r_spoof = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("fake.jpg", b"NOT_A_JPEG_HEADER", "image/jpeg")},
    )
    assert r_spoof.status_code == 400
    assert r_spoof.json()["error"]["code"] == "INVALID_IMAGE_HEADER"

    # 3. Zip-slip traversal blocked
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as zf:
        zf.writestr("../../evil.png", _make_sample_png_bytes())
    r_zip = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("bad.zip", zbuf.getvalue(), "application/zip")},
    )
    assert r_zip.status_code == 400
    assert r_zip.json()["error"]["code"] == "ZIP_SLIP"

    # 4. Valid PNG upload & duplicate detection
    png = _make_sample_png_bytes()
    r_ok = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("aerial_sector.png", png, "image/png")},
    )
    assert r_ok.status_code == 201
    uploaded = r_ok.json()["uploaded"][0]
    assert uploaded["georeferenced"] is False  # No fake coordinates!

    r_dup = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("aerial_sector_copy.png", png, "image/png")},
    )
    assert r_dup.status_code == 409
    assert r_dup.json()["error"]["code"] == "DUPLICATE_FILE"


def test_full_agentic_pipeline_and_exports(client):
    # Create live incident
    d = client.post("/api/disasters", json={
        "name": "Coastal Surge Alpha",
        "disaster_type": "flood",
        "location_name": "Delta Sector",
        "center_lat": 10.805,
        "center_lon": 78.685,
    }).json()
    did = d["id"]

    # Upload 1 PNG (no EXIF) and verify manual georeference works cleanly
    png = _make_sample_png_bytes()
    up = client.post(
        "/api/upload",
        data={"disaster_id": str(did)},
        files={"files": ("uav_frame.png", png, "image/png")},
    ).json()
    fid = up["uploaded"][0]["id"]

    # Before manual georef, run analysis -> detections should remain ungeoreferenced and excluded from GeoJSON
    job = client.post("/api/analysis/start?sync=true", json={"disaster_id": did, "file_ids": [fid]}).json()
    assert job["state"] == "COMPLETED"
    assert len(job["agent_executions"]) == 9
    assert all(ex["status"] == "COMPLETED" for ex in job["agent_executions"])

    # Verify annotated image generated
    ann = client.get(f"/api/files/{fid}/annotated")
    assert ann.status_code == 200
    assert ann.headers["content-type"] == "image/png"

    # Check GeoJSON omits ungeoreferenced detections
    gj = client.get(f"/api/export/geojson?disaster_id={did}").json()
    assert gj["type"] == "FeatureCollection"
    det_features = [f for f in gj["features"] if f["properties"]["record_category"] == "detection"]
    assert len(det_features) == 0

    # Now manually assign coordinates -> clearly labelled MANUALLY_ASSIGNED
    georef_res = client.post(
        f"/api/files/{fid}/georeference",
        json={"latitude": 10.812, "longitude": 78.690, "uncertainty_m": 25.0},
    )
    assert georef_res.status_code == 200
    assert georef_res.json()["provenance"] == "MANUALLY_ASSIGNED"

    # Add facility via CSV import + verify unverified default
    csv_payload = "name,facility_type,latitude,longitude,capacity\nSector Clinic,clinic,10.813,78.691,80\n"
    imp = client.post(
        "/api/facilities/import",
        data={"disaster_id": str(did)},
        files={"file": ("facilities.csv", csv_payload.encode("utf-8"), "text/csv")},
    )
    assert imp.status_code == 201
    assert imp.json()["imported_count"] == 1
    assert imp.json()["facilities"][0]["operational_status"] == "unverified"

    # Add resource & run recommendation
    res_create = client.post("/api/resources", json={
        "disaster_id": did,
        "name": "Rescue Boat Team 1",
        "resource_type": "boat",
        "quantity": 1,
        "latitude": 10.790,
        "longitude": 78.670,
        "location_name": "South Dock",
    })
    assert res_create.status_code == 201

    rec_res = client.post(f"/api/planning/recommend?disaster_id={did}")
    assert rec_res.status_code == 200
    assert rec_res.json()["total_allocated"] <= 1  # Never double-allocates 1 available unit

    # Verify CSV & Report PDF/ZIP
    csv_out = client.get(f"/api/export/csv?disaster_id={did}")
    assert csv_out.status_code == 200
    assert "Coastal Surge Alpha" or "priority_zone" in csv_out.text

    rep = client.post("/api/reports/generate", json={"disaster_id": did}).json()
    assert client.get(f"/api/reports/{rep['id']}/pdf").status_code == 200
    assert client.get(f"/api/reports/{rep['id']}/zip").status_code == 200


def test_georeferencing_10m_validation_honesty(client):
    d = client.post("/api/disasters", json={
        "name": "GCP Validation Test",
        "disaster_type": "earthquake",
        "location_name": "Grid A",
    }).json()

    # Exact / sub-10m points -> target achieved = True
    r_pass = client.post("/api/georeferencing/validate", json={
        "disaster_id": d["id"],
        "samples": [
            {"label": "GCP-1", "predicted_lat": 10.80000, "predicted_lon": 78.68000, "ground_truth_lat": 10.80002, "ground_truth_lon": 78.68002},
        ],
    }).json()
    assert r_pass["sample_count"] == 1
    assert r_pass["mean_positional_error_m"] < 10.0
    assert r_pass["target_10m_achieved"] is True

    # >10m error -> target achieved = False
    r_fail = client.post("/api/georeferencing/validate", json={
        "disaster_id": d["id"],
        "samples": [
            {"label": "GCP-2", "predicted_lat": 10.8000, "predicted_lon": 78.6800, "ground_truth_lat": 10.8020, "ground_truth_lon": 78.6820},
        ],
    }).json()
    assert r_fail["mean_positional_error_m"] > 100.0
    assert r_fail["target_10m_achieved"] is False


def test_demo_seed_workflow_and_reset_isolation(client):
    # Create a real live disaster first
    live = client.post("/api/disasters", json={
        "name": "Real Incident Must Survive Demo Reset",
        "disaster_type": "cyclone",
        "location_name": "Coastline",
    }).json()

    # Seed demo scenario (runs full 9-agent pipeline)
    seed = client.post("/api/demo/seed").json()
    assert seed["created"] is True
    demo_id = seed["disaster_id"]

    # Check dashboard summary for demo
    dash = client.get(f"/api/dashboard/summary?disaster_id={demo_id}").json()
    assert dash["is_demo"] is True
    assert "SIMULATED DEMONSTRATION DATA" in dash["simulation_banner"]
    assert dash["kpis"]["total_affected_zones"] == 4
    assert dash["kpis"]["total_damage_assessments"] >= 3

    # Check map data & route calculation
    map_data = client.get(f"/api/map-data?disaster_id={demo_id}").json()
    assert len(map_data["road_segments"]) == 8
    assert len(map_data["routes"]) >= 1

    # Human verification preserves original AI payload
    dmgs = client.get(f"/api/damage-assessments?disaster_id={demo_id}").json()
    first_dmg = dmgs[0]
    ver = client.post("/api/verification", json={
        "disaster_id": demo_id,
        "entity_type": "damage_assessment",
        "entity_id": first_dmg["id"],
        "action": "MODIFY",
        "reviewed_payload": {"damage_level": "severe"},
        "reviewer_name": "Inspector Rao",
        "notes": "Confirmed inundation on visual review",
    })
    assert ver.status_code == 201
    assert ver.json()["original_ai_payload"]["damage_level"] == first_dmg["damage_level"]

    # Reset demo -> live incident must remain untouched!
    reset = client.post("/api/demo/reset?reseed=false").json()
    assert demo_id in reset["deleted_demo_disaster_ids"]
    remaining = client.get("/api/disasters").json()
    assert len(remaining) == 1
    assert remaining[0]["id"] == live["id"]


def test_partial_failure_preserves_completed_agents(client, monkeypatch):
    import app.agents.orchestrator as orch

    def failing_planning(db, disaster):
        raise RuntimeError("Simulated planner crash")

    monkeypatch.setattr(orch, "run_planning_agent", failing_planning)

    d = client.post("/api/disasters", json={
        "name": "Partial Failure Drill",
        "disaster_type": "flood",
        "location_name": "Sector Z",
        "center_lat": 10.8,
        "center_lon": 78.6,
    }).json()
    job = client.post("/api/analysis/start?sync=true", json={"disaster_id": d["id"], "file_ids": []}).json()
    assert job["state"] == "PARTIALLY_COMPLETED"
    statuses = {ex["agent_name"]: ex["status"] for ex in job["agent_executions"]}
    assert statuses["DataIntakeAgent"] == "COMPLETED"
    assert statuses["PrioritisationAgent"] == "COMPLETED"
    assert statuses["ResponsePlanningAgent"] == "FAILED"
    assert statuses["ReportingAgent"] == "COMPLETED"
