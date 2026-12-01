"""Computer vision object detection service with Ultralytics YOLO and honest OpenCV fallback."""

import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np

from app.config import get_settings
from app.utils.logging import logger

try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except Exception:
    YOLO = None
    ULTRALYTICS_AVAILABLE = False

_CACHED_YOLO_MODEL = None
_CACHED_YOLO_ERROR: Optional[str] = None


def _get_yolo_model():
    global _CACHED_YOLO_MODEL, _CACHED_YOLO_ERROR
    settings = get_settings()
    if not settings.use_yolo:
        return None, "YOLO disabled via USE_YOLO=false"
    if not ULTRALYTICS_AVAILABLE:
        return None, "ultralytics package not installed"
    if _CACHED_YOLO_MODEL is not None:
        return _CACHED_YOLO_MODEL, None
    if _CACHED_YOLO_ERROR is not None:
        return None, _CACHED_YOLO_ERROR
    try:
        model = YOLO(settings.yolo_model_path)
        _CACHED_YOLO_MODEL = model
        return model, None
    except Exception as exc:
        _CACHED_YOLO_ERROR = f"Failed to load YOLO weights ({settings.yolo_model_path}): {exc}"
        logger.warning(_CACHED_YOLO_ERROR)
        return None, _CACHED_YOLO_ERROR


def get_vision_runtime_status() -> Dict[str, Any]:
    model, err = _get_yolo_model()
    device = "cpu"
    if model is not None:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            device = "cpu"
    return {
        "ultralytics_installed": ULTRALYTICS_AVAILABLE,
        "yolo_loaded": model is not None,
        "device": device,
        "fallback_active": model is None,
        "fallback_reason": err,
        "capability_note": (
            "Generic COCO object detector (people, vehicles, boats, etc.). "
            "Does NOT directly classify structural building/flood damage."
        ),
    }


def _opencv_fallback_detect(img: np.ndarray) -> List[Dict[str, Any]]:
    """Deterministic OpenCV fallback detector when YOLO weights are unavailable.

    Uses HOG person detector and high-contrast rectangular contour heuristics.
    Explicitly tagged OPENCV_FALLBACK and capped in confidence so it is never confused with YOLO.
    """
    detections: List[Dict[str, Any]] = []
    h, w = img.shape[:2]
    if h < 32 or w < 32:
        return detections

    # 1. OpenCV default HOG pedestrian detector (CPU)
    try:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        scale_w = min(w, 800)
        scale = scale_w / float(w)
        resized = cv2.resize(img, (int(w * scale), max(64, int(h * scale))))
        rects, weights = hog.detectMultiScale(resized, winStride=(8, 8), padding=(8, 8), scale=1.08)
        for (rx, ry, rw, rh), wt in zip(rects, weights):
            conf = float(min(0.65, max(0.25, float(wt) / 2.0)))
            detections.append({
                "label": "person_candidate",
                "confidence": round(conf, 3),
                "bbox": [
                    round(rx / scale, 1),
                    round(ry / scale, 1),
                    round((rx + rw) / scale, 1),
                    round((ry + rh) / scale, 1),
                ],
            })
    except Exception:
        pass

    # 2. Rectangular structure / vehicle candidate contours (Canny + area filter)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blurred, 60, 160)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    img_area = float(w * h)

    candidates = 0
    for cnt in sorted(contours, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(cnt)
        if area < img_area * 0.004 or area > img_area * 0.35:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        aspect = bw / float(max(bh, 1))
        if 0.3 <= aspect <= 3.5:
            detections.append({
                "label": "structure_or_object_candidate",
                "confidence": 0.32,
                "bbox": [float(x), float(y), float(x + bw), float(y + bh)],
            })
            candidates += 1
        if candidates >= 8:
            break

    return detections


def draw_detections(
    img: np.ndarray,
    detections: List[Dict[str, Any]],
    mode_label: str,
    output_path: Path,
) -> Path:
    """Draw bounding boxes, labels, confidence, and provenance banner onto an annotated PNG."""
    annotated = img.copy()
    palette = {
        "person": (60, 60, 239),          # Red in BGR
        "person_candidate": (0, 165, 255),
        "car": (246, 130, 59),            # Blue/Cyan
        "truck": (246, 130, 59),
        "bus": (246, 130, 59),
        "boat": (16, 185, 129),           # Emerald
    }
    for det in detections:
        x1, y1, x2, y2 = [int(round(v)) for v in det["bbox"]]
        label = det["label"]
        conf = det["confidence"]
        color = palette.get(label, (212, 182, 6))  # Cyan/Teal default
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        text = f"{label} {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        ty = max(th + 6, y1)
        cv2.rectangle(annotated, (x1, ty - th - 6), (x1 + tw + 8, ty), color, -1)
        cv2.putText(
            annotated,
            text,
            (x1 + 4, ty - 4),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

    # Top provenance bar
    h, w = annotated.shape[:2]
    cv2.rectangle(annotated, (0, 0), (w, 26), (15, 23, 42), -1)
    cv2.putText(
        annotated,
        f"AERIS CV | Mode: {mode_label} | Detections: {len(detections)}",
        (8, 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (148, 226, 255),
        1,
        cv2.LINE_AA,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(output_path), annotated)
    return output_path


def run_object_detection_on_image(
    image_path: Path,
    processed_dir: Path,
    conf_threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """Run object detection on an image file and produce an annotated PNG."""
    settings = get_settings()
    threshold = conf_threshold if conf_threshold is not None else settings.yolo_confidence_threshold

    img = cv2.imread(str(image_path))
    if img is None:
        raise ValueError(f"OpenCV could not decode image '{image_path.name}'.")

    model, err = _get_yolo_model()
    detections: List[Dict[str, Any]] = []
    model_name = settings.yolo_model_path
    model_mode = "OPENCV_FALLBACK"

    if model is not None:
        try:
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            model_mode = f"YOLO_{device.upper()}"
        except Exception:
            model_mode = "YOLO_CPU"

        results = model.predict(source=img, conf=threshold, verbose=False)
        for res in results:
            names = res.names or {}
            if res.boxes is None:
                continue
            for box in res.boxes:
                cls_id = int(box.cls[0].item())
                conf = float(box.conf[0].item())
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                detections.append({
                    "label": str(names.get(cls_id, f"class_{cls_id}")),
                    "confidence": round(conf, 4),
                    "bbox": [round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)],
                })
    else:
        model_name = "OpenCV-HOG-Contour-Fallback"
        model_mode = "OPENCV_FALLBACK"
        detections = _opencv_fallback_detect(img)

    out_name = f"annotated_{image_path.stem}_{uuid.uuid4().hex[:8]}.png"
    out_path = processed_dir / out_name
    draw_detections(img, detections, model_mode, out_path)

    return {
        "detections": detections,
        "annotated_image_path": str(out_path),
        "model_name": model_name,
        "model_mode": model_mode,
        "fallback_reason": err,
        "image_width": int(img.shape[1]),
        "image_height": int(img.shape[0]),
    }
