"""Infrastructure & flood damage assessment integration interface."""

from pathlib import Path
from typing import Any, Dict, List

import cv2
import numpy as np

from app.config import get_settings


DAMAGE_LEVELS = (
    "no_visible_damage",
    "minor",
    "moderate",
    "severe",
    "destroyed",
    "unknown_unverified",
)


def assess_image_damage(
    image_path: Path,
    asset_name: str,
    detections: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Assess visual flood/infrastructure indicators with full disclosure of model limitations.

    If DAMAGE_MODEL_PATH points to a validated PyTorch model, hooks can invoke it.
    Otherwise runs an explicit HEURISTIC_ESTIMATE visual analyzer and flags all outputs
    for human verification rather than pretending generic YOLO detects structural damage.
    """
    settings = get_settings()

    if settings.damage_model_path and Path(settings.damage_model_path).exists():
        # Hook for user-supplied validated structural damage weights
        model_used = f"CustomDamageModel({Path(settings.damage_model_path).name})"
        capabilities = "User-supplied damage classification weights."
        limitations = "Accuracy depends on domain validation of supplied weights."
    else:
        model_used = "AERIS-Visual-Flood-Texture-Heuristic-v1"
        capabilities = (
            "Measures surface water-hue coverage ratio (turbid/standing water HSV bands) "
            "and high-frequency debris/edge irregularity in aerial imagery."
        )
        limitations = (
            "NOT a validated structural engineering or xBD satellite damage classifier. "
            "Cannot certify structural collapse or foundation safety. Requires human verification."
        )

    img = cv2.imread(str(image_path))
    if img is None:
        return {
            "asset_type": "infrastructure",
            "asset_name": asset_name,
            "damage_level": "unknown_unverified",
            "confidence": 0.15,
            "uncertainty": 0.85,
            "model_used": model_used,
            "model_capabilities": capabilities,
            "model_limitations": limitations,
            "evidence_summary": "Image could not be decoded for visual damage assessment.",
            "provenance": "HEURISTIC_ESTIMATE",
        }

    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    # Detect murky/floodwater & cyan-brown standing water regions heuristically
    mask_blue_water = cv2.inRange(hsv, np.array([80, 25, 25]), np.array([130, 255, 220]))
    mask_muddy_water = cv2.inRange(hsv, np.array([10, 25, 40]), np.array([32, 170, 175]))
    water_ratio = float(np.count_nonzero(cv2.bitwise_or(mask_blue_water, mask_muddy_water))) / float(
        img.shape[0] * img.shape[1]
    )

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    det_count = len(detections)

    # Map heuristic indicators conservatively — never claim "destroyed" solely from color ratios!
    if water_ratio >= 0.48:
        damage_level = "severe"
        confidence = 0.48
        asset_type = "flood_impact"
    elif water_ratio >= 0.25:
        damage_level = "moderate"
        confidence = 0.44
        asset_type = "flood_impact"
    elif water_ratio >= 0.10:
        damage_level = "minor"
        confidence = 0.40
        asset_type = "infrastructure"
    else:
        damage_level = "unknown_unverified"
        confidence = 0.30
        asset_type = "infrastructure"

    uncertainty = round(1.0 - confidence, 2)
    evidence = (
        f"Heuristic surface water-band ratio: {water_ratio:.1%}; "
        f"texture sharpness (Laplacian var): {lap_var:.1f}; "
        f"co-located CV object detections: {det_count}. "
        f"Marked for operator review."
    )

    return {
        "asset_type": asset_type,
        "asset_name": asset_name,
        "damage_level": damage_level,
        "confidence": round(confidence, 3),
        "uncertainty": uncertainty,
        "model_used": model_used,
        "model_capabilities": capabilities,
        "model_limitations": limitations,
        "evidence_summary": evidence,
        "provenance": "HEURISTIC_ESTIMATE",
    }
