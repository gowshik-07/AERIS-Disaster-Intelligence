"""Input, file, magic-byte, archive, and coordinate validation helpers."""

import hashlib
import json
import math
import re
import zipfile
from pathlib import Path
from typing import Dict, Optional, Set, Tuple

from app.utils.error_handling import AerisError


ALLOWED_EXTENSIONS: Dict[str, str] = {
    ".jpg": "image",
    ".jpeg": "image",
    ".png": "image",
    ".webp": "image",
    ".tif": "geotiff",
    ".tiff": "geotiff",
    ".mp4": "video",
    ".mov": "video",
    ".avi": "video",
    ".csv": "csv",
    ".geojson": "geojson",
    ".json": "geojson",
    ".zip": "archive",
}

BLOCKED_EXECUTABLE_EXTS: Set[str] = {
    ".exe", ".bat", ".cmd", ".ps1", ".sh", ".msi", ".dll", ".so",
    ".py", ".js", ".ts", ".php", ".jsp", ".html", ".htm", ".svg",
}

ALLOWED_MIME_BY_CATEGORY: Dict[str, Set[str]] = {
    "image": {"image/jpeg", "image/png", "image/webp", "application/octet-stream"},
    "geotiff": {"image/tiff", "image/geotiff", "application/octet-stream"},
    "video": {"video/mp4", "video/quicktime", "video/x-msvideo", "application/octet-stream"},
    "csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel", "application/octet-stream"},
    "geojson": {"application/geo+json", "application/json", "text/plain", "application/octet-stream"},
    "archive": {"application/zip", "application/x-zip-compressed", "application/octet-stream"},
}


def sanitize_filename(filename: str) -> str:
    """Strip directory parts and unsafe characters from an uploaded filename."""
    if not filename or not filename.strip():
        raise AerisError("Filename must not be empty.", status_code=400, code="INVALID_FILENAME")
    base = Path(filename.replace("\\", "/")).name
    if base in {"", ".", ".."} or ".." in base:
        raise AerisError("Unsafe filename detected.", status_code=400, code="UNSAFE_FILENAME")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not cleaned:
        raise AerisError("Filename contains no valid characters.", status_code=400, code="INVALID_FILENAME")
    return cleaned[:180]


def classify_extension(filename: str) -> Tuple[str, str]:
    """Return (extension, category) or raise AerisError if unsupported/executable."""
    ext = Path(filename).suffix.lower()
    if ext in BLOCKED_EXECUTABLE_EXTS:
        raise AerisError(
            f"Executable or script file '{ext}' is strictly prohibited.",
            status_code=400,
            code="EXECUTABLE_BLOCKED",
        )
    category = ALLOWED_EXTENSIONS.get(ext)
    if not category:
        raise AerisError(
            f"Unsupported file extension '{ext}'. Supported: {', '.join(sorted(ALLOWED_EXTENSIONS.keys()))}",
            status_code=400,
            code="UNSUPPORTED_EXTENSION",
        )
    return ext, category


def validate_magic_bytes(category: str, ext: str, content: bytes) -> None:
    """Verify file header bytes match the declared category to prevent spoofed uploads."""
    if len(content) == 0:
        raise AerisError("Uploaded file is empty.", status_code=400, code="EMPTY_FILE")

    header = content[:32]

    if category == "image":
        if ext in {".jpg", ".jpeg"} and not header.startswith(b"\xff\xd8\xff"):
            raise AerisError("File content is not a valid JPEG image.", status_code=400, code="INVALID_IMAGE_HEADER")
        elif ext == ".png" and not header.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AerisError("File content is not a valid PNG image.", status_code=400, code="INVALID_IMAGE_HEADER")
        elif ext == ".webp" and not (header[:4] == b"RIFF" and header[8:12] == b"WEBP"):
            raise AerisError("File content is not a valid WebP image.", status_code=400, code="INVALID_IMAGE_HEADER")

    elif category == "geotiff":
        if not (header.startswith(b"II*\x00") or header.startswith(b"MM\x00*") or header.startswith(b"II+\x00") or header.startswith(b"MM\x00+")):
            raise AerisError("File content is not a valid TIFF/GeoTIFF.", status_code=400, code="INVALID_TIFF_HEADER")

    elif category == "video":
        if ext == ".mp4" and b"ftyp" not in header[:16]:
            raise AerisError("File content is not a valid MP4 container.", status_code=400, code="INVALID_VIDEO_HEADER")
        elif ext == ".avi" and not (header[:4] == b"RIFF" and header[8:12] == b"AVI "):
            raise AerisError("File content is not a valid AVI container.", status_code=400, code="INVALID_VIDEO_HEADER")

    elif category == "geojson":
        try:
            decoded = content.decode("utf-8")
            parsed = json.loads(decoded)
            if not isinstance(parsed, dict):
                raise AerisError("GeoJSON/JSON root must be an object.", status_code=400, code="INVALID_GEOJSON")
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AerisError(f"Invalid UTF-8 JSON/GeoJSON file: {exc}", status_code=400, code="INVALID_GEOJSON")

    elif category == "csv":
        try:
            sample = content[:4096].decode("utf-8-sig")
            if "\x00" in sample:
                raise AerisError("Binary null bytes detected in CSV.", status_code=400, code="INVALID_CSV")
        except UnicodeDecodeError as exc:
            raise AerisError(f"CSV file must be UTF-8 encoded: {exc}", status_code=400, code="INVALID_CSV")

    elif category == "archive":
        if not header.startswith(b"PK\x03\x04") and not header.startswith(b"PK\x05\x06"):
            raise AerisError("File content is not a valid ZIP archive.", status_code=400, code="INVALID_ZIP_HEADER")


def validate_upload_size(category: str, size_bytes: int, max_image_mb: int, max_video_mb: int, max_archive_mb: int) -> None:
    if category == "video":
        limit_mb = max_video_mb
    elif category == "archive":
        limit_mb = max_archive_mb
    else:
        limit_mb = max_image_mb
    if size_bytes > limit_mb * 1024 * 1024:
        raise AerisError(
            f"File exceeds maximum allowed size of {limit_mb} MB for category '{category}'.",
            status_code=413,
            code="FILE_TOO_LARGE",
        )


def validate_mime(category: str, content_type: Optional[str]) -> None:
    if not content_type:
        return
    normalized = content_type.split(";")[0].strip().lower()
    allowed = ALLOWED_MIME_BY_CATEGORY.get(category, set())
    if normalized and normalized not in allowed:
        raise AerisError(
            f"MIME type '{normalized}' is not permitted for category '{category}'.",
            status_code=400,
            code="UNSUPPORTED_MIME",
        )


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def safe_extract_zip(zip_path: Path, dest_dir: Path, max_total_bytes: int = 200 * 1024 * 1024) -> list[Path]:
    """Safely extract only supported, non-traversal files from a ZIP archive."""
    extracted: list[Path] = []
    total_uncompressed = 0
    dest_resolved = dest_dir.resolve()
    dest_resolved.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_name = info.filename.replace("\\", "/")
            if member_name.startswith("/") or ".." in Path(member_name).parts:
                raise AerisError(f"Path traversal detected inside ZIP: {info.filename}", status_code=400, code="ZIP_SLIP")
            total_uncompressed += info.file_size
            if total_uncompressed > max_total_bytes:
                raise AerisError("ZIP uncompressed contents exceed safety limit.", status_code=400, code="ZIP_BOMB")

            safe_name = sanitize_filename(Path(member_name).name)
            ext, category = classify_extension(safe_name)
            if category == "archive":
                continue  # skip nested archives for safety
            raw = zf.read(info.filename)
            validate_magic_bytes(category, ext, raw)
            target = (dest_resolved / safe_name).resolve()
            if not str(target).startswith(str(dest_resolved)):
                raise AerisError("Resolved ZIP output escapes destination.", status_code=400, code="ZIP_SLIP")
            target.write_bytes(raw)
            extracted.append(target)

    return extracted


def validate_lat_lon(lat: Optional[float], lon: Optional[float], allow_none: bool = False) -> Tuple[Optional[float], Optional[float]]:
    if lat is None and lon is None:
        if allow_none:
            return None, None
        raise AerisError("Latitude and longitude are required.", status_code=400, code="INVALID_COORDINATES")
    if lat is None or lon is None:
        raise AerisError("Both latitude and longitude must be provided together.", status_code=400, code="INVALID_COORDINATES")
    if not (math.isfinite(lat) and math.isfinite(lon)):
        raise AerisError("Coordinates must be finite numbers.", status_code=400, code="INVALID_COORDINATES")
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise AerisError(
            f"Coordinates out of WGS84 bounds: lat={lat}, lon={lon}.",
            status_code=400,
            code="COORDINATES_OUT_OF_RANGE",
        )
    return float(lat), float(lon)
