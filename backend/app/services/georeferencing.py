"""Geospatial extraction, CRS transformation, geodesic calculation, and 10m validation."""

import math
import statistics
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import ExifTags, Image
from pyproj import Geod, Transformer

from app.utils.logging import logger
from app.utils.validation import validate_lat_lon

try:
    import rasterio
    from rasterio.warp import transform_bounds
    RASTERIO_AVAILABLE = True
except ImportError:
    RASTERIO_AVAILABLE = False

WGS84_GEOD = Geod(ellps="WGS84")


def geodesic_distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute WGS84 ellipsoid geodesic distance in meters."""
    validate_lat_lon(lat1, lon1)
    validate_lat_lon(lat2, lon2)
    _, _, dist_m = WGS84_GEOD.inv(lon1, lat1, lon2, lat2)
    return float(abs(dist_m))


def geodesic_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    return geodesic_distance_m(lat1, lon1, lat2, lon2) / 1000.0


def _dms_to_decimal(dms_tuple, ref: str) -> Optional[float]:
    try:
        degrees = float(dms_tuple[0])
        minutes = float(dms_tuple[1])
        seconds = float(dms_tuple[2])
        decimal = degrees + minutes / 60.0 + seconds / 3600.0
        if ref in ("S", "W"):
            decimal = -decimal
        return decimal
    except Exception:
        return None


def extract_image_georeferencing(file_path: Path) -> Dict[str, Any]:
    """Extract EXIF GPS and camera metadata from standard raster images without fabricating coordinates."""
    result: Dict[str, Any] = {
        "georeferenced": False,
        "crs": None,
        "center_lat": None,
        "center_lon": None,
        "altitude_m": None,
        "coordinate_uncertainty_m": None,
        "camera_make": None,
        "camera_model": None,
        "focal_length_mm": None,
        "orientation": None,
        "image_width": None,
        "image_height": None,
        "reason": "No geospatial metadata found in image.",
        "provenance": "DIRECT_OBSERVATION",
    }
    try:
        with Image.open(file_path) as img:
            result["image_width"], result["image_height"] = img.size
            exif = img.getexif()
            if not exif:
                return result

            tag_map = {ExifTags.TAGS.get(k, k): v for k, v in exif.items()}
            result["camera_make"] = str(tag_map.get("Make", "")).strip() or None
            result["camera_model"] = str(tag_map.get("Model", "")).strip() or None
            if tag_map.get("Orientation") is not None:
                result["orientation"] = int(tag_map["Orientation"])
            if tag_map.get("FocalLength") is not None:
                try:
                    result["focal_length_mm"] = float(tag_map["FocalLength"])
                except Exception:
                    pass

            gps_ifd = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else tag_map.get("GPSInfo")
            if gps_ifd and isinstance(gps_ifd, dict):
                gps_tags = {ExifTags.GPSTAGS.get(k, k): v for k, v in gps_ifd.items()}
                lat_dms = gps_tags.get("GPSLatitude")
                lat_ref = gps_tags.get("GPSLatitudeRef", "N")
                lon_dms = gps_tags.get("GPSLongitude")
                lon_ref = gps_tags.get("GPSLongitudeRef", "E")
                if lat_dms and lon_dms:
                    lat = _dms_to_decimal(lat_dms, str(lat_ref))
                    lon = _dms_to_decimal(lon_dms, str(lon_ref))
                    if lat is not None and lon is not None and math.isfinite(lat) and math.isfinite(lon):
                        validate_lat_lon(lat, lon)
                        result["georeferenced"] = True
                        result["crs"] = "EPSG:4326"
                        result["center_lat"] = round(lat, 7)
                        result["center_lon"] = round(lon, 7)
                        # Standard consumer UAV/camera EXIF GPS horizontal uncertainty without RTK
                        h_err = gps_tags.get("GPSHPositioningError")
                        result["coordinate_uncertainty_m"] = float(h_err) if h_err else 15.0
                        result["reason"] = (
                            "Extracted EXIF GPS coordinates (camera center; object ground footprints "
                            "require orthorectification/DEM unless nadir-projected)."
                        )
                alt = gps_tags.get("GPSAltitude")
                if alt is not None:
                    try:
                        result["altitude_m"] = float(alt)
                    except Exception:
                        pass
    except Exception as exc:
        logger.warning("EXIF extraction failed for %s: %s", file_path.name, exc)
        result["reason"] = f"EXIF inspection error: {exc}"

    return result


def extract_geotiff_georeferencing(file_path: Path) -> Dict[str, Any]:
    """Extract GeoTIFF CRS, affine transform, bounds, and center in EPSG:4326."""
    result: Dict[str, Any] = {
        "georeferenced": False,
        "crs": None,
        "center_lat": None,
        "center_lon": None,
        "bounds_wgs84": None,
        "pixel_resolution_m": None,
        "coordinate_uncertainty_m": None,
        "image_width": None,
        "image_height": None,
        "rasterio_available": RASTERIO_AVAILABLE,
        "reason": "GeoTIFF lacks valid CRS or affine geotransform.",
        "provenance": "DIRECT_OBSERVATION",
    }

    if not RASTERIO_AVAILABLE:
        # Fallback: still inspect image dimensions via Pillow, but honestly report rasterio unavailability
        try:
            with Image.open(file_path) as img:
                result["image_width"], result["image_height"] = img.size
        except Exception:
            pass
        result["reason"] = "rasterio is not installed; GeoTIFF CRS projection could not be decoded."
        return result

    try:
        with rasterio.open(file_path) as src:
            result["image_width"] = src.width
            result["image_height"] = src.height
            if src.crs is None:
                result["reason"] = "TIFF file has no embedded Coordinate Reference System (CRS)."
                return result

            crs_str = src.crs.to_string()
            result["crs"] = crs_str
            left, bottom, right, top = src.bounds
            w, s, e, n = transform_bounds(src.crs, "EPSG:4326", left, bottom, right, top)
            center_lon = (w + e) / 2.0
            center_lat = (s + n) / 2.0
            validate_lat_lon(center_lat, center_lon)

            res_x, res_y = src.res
            if src.crs.is_geographic:
                pixel_m = abs(res_x) * 111320.0
            else:
                pixel_m = (abs(res_x) + abs(res_y)) / 2.0

            result["georeferenced"] = True
            result["center_lat"] = round(center_lat, 7)
            result["center_lon"] = round(center_lon, 7)
            result["bounds_wgs84"] = [round(w, 7), round(s, 7), round(e, 7), round(n, 7)]
            result["pixel_resolution_m"] = round(float(pixel_m), 3)
            result["coordinate_uncertainty_m"] = round(max(2.0, float(pixel_m) * 2.0), 2)
            result["reason"] = f"Extracted GeoTIFF CRS ({crs_str}) and reprojected bounds to EPSG:4326."
    except Exception as exc:
        logger.warning("GeoTIFF extraction failed for %s: %s", file_path.name, exc)
        result["reason"] = f"GeoTIFF read error: {exc}"

    return result


def reproject_point(x: float, y: float, source_crs: str, target_crs: str = "EPSG:4326") -> Tuple[float, float]:
    """Reproject a coordinate pair between CRSs using PyProj (always_xy=True -> lon/lat)."""
    transformer = Transformer.from_crs(source_crs, target_crs, always_xy=True)
    out_x, out_y = transformer.transform(x, y)
    return float(out_x), float(out_y)


def pixel_to_geotiff_wgs84(file_path: Path, px: float, py: float) -> Optional[Tuple[float, float]]:
    """Map an image pixel coordinate (px, py) to WGS84 (lat, lon) if file is a valid GeoTIFF."""
    if not RASTERIO_AVAILABLE:
        return None
    try:
        with rasterio.open(file_path) as src:
            if src.crs is None:
                return None
            x_crs, y_crs = src.xy(py, px)
            lon, lat = reproject_point(x_crs, y_crs, src.crs.to_string(), "EPSG:4326")
            validate_lat_lon(lat, lon)
            return round(lat, 7), round(lon, 7)
    except Exception:
        return None


def validate_georeferencing_gcp(samples: List[Dict[str, Any]], methodology: str) -> Dict[str, Any]:
    """Compute real positional accuracy metrics against ground control points.

    Never claims 10m target is met unless sample_count > 0 and measured mean_error_m <= 10.0.
    """
    errors: List[float] = []
    detailed: List[Dict[str, Any]] = []
    for sample in samples:
        err_m = geodesic_distance_m(
            sample["predicted_lat"],
            sample["predicted_lon"],
            sample["ground_truth_lat"],
            sample["ground_truth_lon"],
        )
        errors.append(err_m)
        detailed.append({
            "label": sample["label"],
            "predicted_lat": sample["predicted_lat"],
            "predicted_lon": sample["predicted_lon"],
            "ground_truth_lat": sample["ground_truth_lat"],
            "ground_truth_lon": sample["ground_truth_lon"],
            "positional_error_m": round(err_m, 3),
        })

    sample_count = len(errors)
    mean_err = statistics.mean(errors) if sample_count > 0 else None
    median_err = statistics.median(errors) if sample_count > 0 else None
    max_err = max(errors) if sample_count > 0 else None
    target_met = bool(sample_count > 0 and mean_err is not None and mean_err <= 10.0)

    return {
        "sample_count": sample_count,
        "mean_positional_error_m": round(mean_err, 3) if mean_err is not None else None,
        "median_positional_error_m": round(median_err, 3) if median_err is not None else None,
        "max_positional_error_m": round(max_err, 3) if max_err is not None else None,
        "official_target_m": 10.0,
        "target_10m_achieved": target_met,
        "validation_methodology": methodology,
        "samples": detailed,
    }
