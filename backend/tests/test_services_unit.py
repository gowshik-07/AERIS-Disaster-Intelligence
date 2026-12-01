"""Targeted unit tests for video processing, GeoTIFF CRS, routing fallback, active verification, and LLM fallback."""

from pathlib import Path

import cv2
import numpy as np
import rasterio
from rasterio.transform import from_origin

from app.database.models import CriticalFacility, DamageAssessment, PriorityZone, RoadBlockage, RoadSegment
from app.services.active_verification import compute_verification_targets
from app.services.georeferencing import extract_geotiff_georeferencing, pixel_to_geotiff_wgs84
from app.services.llm_reasoning import generate_grounded_reasoning
from app.services.routing import calculate_route_with_fallback
from app.services.video_processing import analyze_video_frames


def test_geotiff_crs_and_pixel_projection(tmp_path: Path):
    tif_path = tmp_path / "sample_utm.tif"
    data = np.zeros((3, 64, 64), dtype=np.uint8)
    data[0] = 100
    transform = from_origin(246000.0, 1196000.0, 10.0, 10.0)  # EPSG:32644 (UTM 44N)
    with rasterio.open(
        tif_path,
        "w",
        driver="GTiff",
        height=64,
        width=64,
        count=3,
        dtype="uint8",
        crs="EPSG:32644",
        transform=transform,
    ) as dst:
        dst.write(data)

    geo = extract_geotiff_georeferencing(tif_path)
    assert geo["georeferenced"] is True
    assert geo["crs"] == "EPSG:32644"
    assert geo["center_lat"] is not None
    assert geo["center_lon"] is not None

    pt = pixel_to_geotiff_wgs84(tif_path, 32, 32)
    assert pt is not None
    lat, lon = pt
    assert -90 <= lat <= 90 and -180 <= lon <= 180


def test_video_frame_sampling_and_annotation(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("USE_YOLO", "false")
    vid_path = tmp_path / "sample_uav.mp4"
    out_dir = tmp_path / "processed"
    out_dir.mkdir()

    writer = cv2.VideoWriter(str(vid_path), cv2.VideoWriter_fourcc(*"mp4v"), 10.0, (160, 120))
    for i in range(15):
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        cv2.rectangle(frame, (20 + i, 20), (80 + i, 80), (200, 210, 220), -1)
        writer.write(frame)
    writer.release()

    res = analyze_video_frames(vid_path, out_dir)
    assert res["sampled_frame_count"] >= 1
    assert res["model_mode"] == "OPENCV_FALLBACK"
    assert Path(res["sampled_frames"][0]["annotated_image_path"]).exists()


def test_routing_avoids_confirmed_blockage_and_keeps_fallback_label():
    seg1 = RoadSegment(
        id=1, disaster_id=1, segment_code="S1", name="Direct Blocked",
        from_node="A", to_node="C", from_lat=10.80, from_lon=78.66, to_lat=10.80, to_lon=78.70,
        length_km=4.0, road_class="primary", status="open",
    )
    seg2 = RoadSegment(
        id=2, disaster_id=1, segment_code="S2", name="Bypass 1",
        from_node="A", to_node="B", from_lat=10.80, from_lon=78.66, to_lat=10.82, to_lon=78.68,
        length_km=3.0, road_class="secondary", status="open",
    )
    seg3 = RoadSegment(
        id=3, disaster_id=1, segment_code="S3", name="Bypass 2",
        from_node="B", to_node="C", from_lat=10.82, from_lon=78.68, to_lat=10.80, to_lon=78.70,
        length_km=3.0, road_class="secondary", status="open",
    )
    confirmed_blk = RoadBlockage(
        id=1, disaster_id=1, segment_id=1, road_name="Direct Blocked",
        blockage_type="floodwater", severity="impassable",
        latitude=10.80, longitude=78.68, verification_status="confirmed",
    )
    route = calculate_route_with_fallback(
        segments=[seg1, seg2, seg3],
        blockages=[confirmed_blk],
        origin_lat=10.80,
        origin_lon=78.66,
        dest_lat=10.80,
        dest_lon=78.70,
    )
    assert route["routing_engine"] == "LOCAL_GRAPH_FALLBACK"
    assert route["primary_route_geojson"]["properties"]["nodes"] == ["A", "B", "C"]


def test_active_verification_and_deterministic_llm_fallback():
    z1 = PriorityZone(
        id=1, disaster_id=1, zone_code="Z1", name="High Uncertainty Zone",
        latitude=10.81, longitude=78.68, radius_m=400, priority_score=80, priority_level="CRITICAL",
        confidence=0.35, uncertainty=0.65, data_completeness=0.5, requires_verification=True,
        factor_breakdown={}, missing_factors=["population_exposure"], evidence_summary=[],
        recommended_action="Verify", rationale="Test",
    )
    fac = CriticalFacility(
        id=1, disaster_id=1, name="Central Hospital", facility_type="hospital",
        latitude=10.811, longitude=78.681, operational_status="unverified",
    )
    dmg = DamageAssessment(
        id=1, disaster_id=1, asset_type="building", asset_name="Ward A",
        damage_level="unknown_unverified", confidence=0.3, uncertainty=0.7,
        model_used="test", model_capabilities="test", model_limitations="test",
        latitude=10.81, longitude=78.68, georeferenced=True, verification_status="unverified",
    )
    targets = compute_verification_targets([z1], [dmg], [fac], [])
    assert len(targets) == 1
    assert targets[0]["verification_priority_score"] > 50
    assert "no autonomous flight" in targets[0]["explanation"].lower()

    text, mode = generate_grounded_reasoning({"scenario_name": "Test Flood", "detection_count": 2}, enable_llm=False)
    assert mode == "DETERMINISTIC"
    assert "Test Flood" in text
