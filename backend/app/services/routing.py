"""Road accessibility analysis and routing service (NetworkX local graph + optional OSRM)."""

from typing import Any, Dict, List, Optional, Tuple

import httpx
import networkx as nx

from app.config import get_settings
from app.database.models import RoadBlockage, RoadSegment
from app.services.georeferencing import geodesic_distance_km


def _build_road_graph(
    segments: List[RoadSegment],
    blockages: List[RoadBlockage],
    avoid_uncertain: bool = False,
) -> Tuple[nx.Graph, Dict[str, Tuple[float, float]], Dict[int, List[str]]]:
    """Build an undirected NetworkX graph from RoadSegments and annotate blockage warnings."""
    G = nx.Graph()
    node_coords: Dict[str, Tuple[float, float]] = {}
    segment_warnings: Dict[int, List[str]] = {}

    for seg in segments:
        node_coords[seg.from_node] = (seg.from_lat, seg.from_lon)
        node_coords[seg.to_node] = (seg.to_lat, seg.to_lon)
        G.add_node(seg.from_node, lat=seg.from_lat, lon=seg.from_lon)
        G.add_node(seg.to_node, lat=seg.to_lat, lon=seg.to_lon)

        warnings: List[str] = []
        impassable = seg.status == "blocked"
        penalty = 1.0

        if seg.status == "restricted":
            penalty = 1.8
            warnings.append(f"Segment '{seg.name}' marked restricted ({seg.verification_status}).")
        elif seg.status == "uncertain":
            penalty = 1.4 if not avoid_uncertain else 10.0
            warnings.append(f"Segment '{seg.name}' has uncertain accessibility.")

        # Check blockages linked to this segment or within 250m of segment midpoint
        mid_lat = (seg.from_lat + seg.to_lat) / 2.0
        mid_lon = (seg.from_lon + seg.to_lon) / 2.0
        for blk in blockages:
            if blk.verification_status == "rejected":
                continue
            linked = blk.segment_id == seg.id
            near = geodesic_distance_km(mid_lat, mid_lon, blk.latitude, blk.longitude) <= 0.25
            if linked or near:
                if blk.severity == "impassable" and blk.verification_status == "confirmed":
                    impassable = True
                    warnings.append(f"Confirmed impassable blockage on '{seg.name}' ({blk.blockage_type}).")
                elif blk.severity == "impassable":
                    # Unverified AI or manual report: treat as high-penalty/uncertain, not absolute truth
                    if avoid_uncertain:
                        impassable = True
                    else:
                        penalty = max(penalty, 4.0)
                    warnings.append(
                        f"Unverified impassable report on '{seg.name}' ({blk.blockage_type}); requires verification."
                    )
                elif blk.severity in ("restricted", "uncertain", "passable_with_caution"):
                    if avoid_uncertain and blk.severity == "uncertain":
                        impassable = True
                    else:
                        penalty = max(penalty, 2.2)
                    warnings.append(
                        f"Reported {blk.severity} obstacle near '{seg.name}' ({blk.blockage_type}, conf {blk.confidence:.2f})."
                    )

        segment_warnings[seg.id] = warnings
        if not impassable:
            G.add_edge(
                seg.from_node,
                seg.to_node,
                segment_id=seg.id,
                name=seg.name,
                length_km=seg.length_km,
                weight=seg.length_km * penalty,
                status=seg.status,
                warnings=warnings,
            )

    return G, node_coords, segment_warnings


def _nearest_node(lat: float, lon: float, node_coords: Dict[str, Tuple[float, float]]) -> Tuple[str, float]:
    best_node = ""
    best_dist = float("inf")
    for node_id, (nlat, nlon) in node_coords.items():
        d = geodesic_distance_km(lat, lon, nlat, nlon)
        if d < best_dist:
            best_dist = d
            best_node = node_id
    return best_node, best_dist


def _path_to_coords_and_stats(
    G: nx.Graph,
    node_coords: Dict[str, Tuple[float, float]],
    path: List[str],
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
) -> Tuple[List[List[float]], float, List[str]]:
    coords: List[List[float]] = [[origin_lon, origin_lat]]
    total_km = 0.0
    warnings: List[str] = []

    if path:
        first_lat, first_lon = node_coords[path[0]]
        snap_start = geodesic_distance_km(origin_lat, origin_lon, first_lat, first_lon)
        if snap_start > 0.05:
            total_km += snap_start
            warnings.append(f"Origin snapped {snap_start:.2f} km to nearest road node.")

        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            edge = G[u][v]
            total_km += float(edge["length_km"])
            warnings.extend(edge.get("warnings", []))
            ulat, ulon = node_coords[u]
            coords.append([ulon, ulat])

        last_lat, last_lon = node_coords[path[-1]]
        coords.append([last_lon, last_lat])
        snap_end = geodesic_distance_km(last_lat, last_lon, dest_lat, dest_lon)
        if snap_end > 0.05:
            total_km += snap_end
            warnings.append(f"Destination snapped {snap_end:.2f} km from nearest road node.")

    coords.append([dest_lon, dest_lat])
    return coords, round(total_km, 3), list(dict.fromkeys(warnings))


def _try_osrm_route(
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    if not settings.osrm_base_url:
        return None
    url = (
        f"{settings.osrm_base_url.rstrip('/')}/route/v1/driving/"
        f"{origin_lon},{origin_lat};{dest_lon},{dest_lat}?overview=full&geometries=geojson&alternatives=true"
    )
    try:
        with httpx.Client(timeout=6.0) as client:
            resp = client.get(url)
            resp.raise_for_status()
            data = resp.json()
            routes = data.get("routes") or []
            if not routes:
                return None
            primary = routes[0]
            alt = routes[1] if len(routes) > 1 else None
            return {
                "primary_geojson": {"type": "Feature", "geometry": primary["geometry"], "properties": {"kind": "primary"}},
                "distance_km": round(primary["distance"] / 1000.0, 3),
                "estimated_time_min": round(primary["duration"] / 60.0, 1),
                "alt_geojson": (
                    {"type": "Feature", "geometry": alt["geometry"], "properties": {"kind": "alternative"}}
                    if alt
                    else None
                ),
                "alt_distance_km": round(alt["distance"] / 1000.0, 3) if alt else None,
                "alt_time_min": round(alt["duration"] / 60.0, 1) if alt else None,
            }
    except Exception:
        return None


def calculate_route_with_fallback(
    segments: List[RoadSegment],
    blockages: List[RoadBlockage],
    origin_lat: float,
    origin_lon: float,
    dest_lat: float,
    dest_lon: float,
    avoid_uncertain: bool = False,
) -> Dict[str, Any]:
    """Calculate primary and alternative routes using OSRM if configured, or NetworkX local road graph."""
    settings = get_settings()
    speed_kmh = max(5.0, settings.default_routing_speed_kmh)

    osrm_res = _try_osrm_route(origin_lat, origin_lon, dest_lat, dest_lon)
    if osrm_res is not None:
        return {
            "primary_route_geojson": osrm_res["primary_geojson"],
            "alternative_route_geojson": osrm_res["alt_geojson"],
            "distance_km": osrm_res["distance_km"],
            "estimated_time_min": osrm_res["estimated_time_min"],
            "alternative_distance_km": osrm_res["alt_distance_km"],
            "alternative_time_min": osrm_res["alt_time_min"],
            "routing_engine": "OSRM_EXTERNAL",
            "route_confidence": 0.80,
            "warnings": ["OSRM external route does not automatically ingest unverified local blockage reports."],
        }

    # Local NetworkX graph fallback
    if not segments:
        straight_km = round(geodesic_distance_km(origin_lat, origin_lon, dest_lat, dest_lon), 3)
        est_min = round((straight_km / speed_kmh) * 60.0, 1)
        return {
            "primary_route_geojson": {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [[origin_lon, origin_lat], [dest_lon, dest_lat]]},
                "properties": {"kind": "straight_line_fallback"},
            },
            "alternative_route_geojson": None,
            "distance_km": straight_km,
            "estimated_time_min": est_min,
            "alternative_distance_km": None,
            "alternative_time_min": None,
            "routing_engine": "STRAIGHT_LINE_FALLBACK",
            "route_confidence": 0.25,
            "warnings": [
                "No road network segments stored for this incident; displaying straight-line geodesic estimate.",
                f"Travel time estimated at {speed_kmh:.0f} km/h nominal speed; actual road conditions unknown.",
            ],
        }

    G, node_coords, _ = _build_road_graph(segments, blockages, avoid_uncertain=avoid_uncertain)
    start_node, _ = _nearest_node(origin_lat, origin_lon, node_coords)
    end_node, _ = _nearest_node(dest_lat, dest_lon, node_coords)

    warnings: List[str] = [
        f"Calculated via LOCAL_GRAPH_FALLBACK (NetworkX). Travel time assumes {speed_kmh:.0f} km/h average speed."
    ]
    primary_geojson: Dict[str, Any]
    alt_geojson: Optional[Dict[str, Any]] = None
    alt_dist_km: Optional[float] = None
    alt_time_min: Optional[float] = None

    try:
        path = nx.shortest_path(G, source=start_node, target=end_node, weight="weight")
        coords, dist_km, path_warnings = _path_to_coords_and_stats(
            G, node_coords, path, origin_lat, origin_lon, dest_lat, dest_lon
        )
        warnings.extend(path_warnings)
        primary_geojson = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"kind": "primary", "nodes": path},
        }
        est_min = round((dist_km / speed_kmh) * 60.0, 1)
        confidence = 0.72 if not path_warnings else 0.52

        # Compute alternative path by increasing weights on middle edges of primary path
        if len(path) >= 3:
            G_alt = G.copy()
            for i in range(len(path) - 1):
                u, v = path[i], path[i + 1]
                if G_alt.has_edge(u, v):
                    G_alt[u][v]["weight"] = G_alt[u][v]["weight"] * 5.0
            try:
                alt_path = nx.shortest_path(G_alt, source=start_node, target=end_node, weight="weight")
                if alt_path != path:
                    a_coords, a_dist, _ = _path_to_coords_and_stats(
                        G, node_coords, alt_path, origin_lat, origin_lon, dest_lat, dest_lon
                    )
                    alt_geojson = {
                        "type": "Feature",
                        "geometry": {"type": "LineString", "coordinates": a_coords},
                        "properties": {"kind": "alternative", "nodes": alt_path},
                    }
                    alt_dist_km = a_dist
                    alt_time_min = round((a_dist / speed_kmh) * 60.0, 1)
            except nx.NetworkXNoPath:
                warnings.append("No independent alternative road path available around active restrictions.")
    except nx.NetworkXNoPath:
        dist_km = round(geodesic_distance_km(origin_lat, origin_lon, dest_lat, dest_lon), 3)
        est_min = round((dist_km / speed_kmh) * 60.0, 1)
        confidence = 0.20
        warnings.append(
            "All mapped road paths between origin and destination appear blocked or disconnected; "
            "returning geodesic direct vector as fallback."
        )
        primary_geojson = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [[origin_lon, origin_lat], [dest_lon, dest_lat]]},
            "properties": {"kind": "blocked_fallback"},
        }

    return {
        "primary_route_geojson": primary_geojson,
        "alternative_route_geojson": alt_geojson,
        "distance_km": dist_km,
        "estimated_time_min": est_min,
        "alternative_distance_km": alt_dist_km,
        "alternative_time_min": alt_time_min,
        "routing_engine": "LOCAL_GRAPH_FALLBACK",
        "route_confidence": round(confidence, 2),
        "warnings": list(dict.fromkeys(warnings)),
    }
