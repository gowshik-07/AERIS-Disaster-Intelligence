"""Video frame extraction and sampled CV analysis service."""

import uuid
from pathlib import Path
from typing import Any, Dict, List

import cv2

from app.config import get_settings
from app.services.image_processing import draw_detections, _get_yolo_model, _opencv_fallback_detect


def analyze_video_frames(video_path: Path, processed_dir: Path) -> Dict[str, Any]:
    """Extract frames at configurable intervals, run object detection, and annotate sampled frames."""
    settings = get_settings()
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        raise ValueError(f"OpenCV could not open video file '{video_path.name}'.")

    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration_sec = round(total_frames / fps, 2) if fps > 0 and total_frames > 0 else 0.0

    step_frames = max(1, int(round(fps * settings.video_frame_interval_seconds)))
    max_frames = settings.video_max_frames

    model, err = _get_yolo_model()
    model_name = settings.yolo_model_path if model is not None else "OpenCV-HOG-Contour-Fallback"
    model_mode = "YOLO_CPU" if model is not None else "OPENCV_FALLBACK"
    if model is not None:
        try:
            import torch
            if torch.cuda.is_available():
                model_mode = "YOLO_GPU"
        except Exception:
            pass

    sampled_frames: List[Dict[str, Any]] = []
    all_detections: List[Dict[str, Any]] = []

    frame_idx = 0
    processed_count = 0
    try:
        while processed_count < max_frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ok, frame = cap.read()
            if not ok or frame is None:
                break

            timestamp_sec = round(frame_idx / fps, 2) if fps > 0 else float(processed_count)
            frame_dets: List[Dict[str, Any]] = []

            if model is not None:
                results = model.predict(source=frame, conf=settings.yolo_confidence_threshold, verbose=False)
                for res in results:
                    names = res.names or {}
                    if res.boxes is None:
                        continue
                    for box in res.boxes:
                        cls_id = int(box.cls[0].item())
                        conf = float(box.conf[0].item())
                        x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                        frame_dets.append({
                            "label": str(names.get(cls_id, f"class_{cls_id}")),
                            "confidence": round(conf, 4),
                            "bbox": [round(x1, 2), round(y1, 2), round(x2, 2), round(y2, 2)],
                        })
            else:
                frame_dets = _opencv_fallback_detect(frame)

            frame_out = processed_dir / f"frame_{video_path.stem}_{frame_idx}_{uuid.uuid4().hex[:6]}.png"
            draw_detections(frame, frame_dets, f"{model_mode} @ {timestamp_sec}s", frame_out)

            sampled_frames.append({
                "frame_index": frame_idx,
                "timestamp_sec": timestamp_sec,
                "annotated_image_path": str(frame_out),
                "detection_count": len(frame_dets),
            })
            for d in frame_dets:
                all_detections.append({
                    **d,
                    "frame_index": frame_idx,
                    "frame_timestamp_sec": timestamp_sec,
                    "annotated_image_path": str(frame_out),
                })

            processed_count += 1
            frame_idx += step_frames
    finally:
        cap.release()

    return {
        "fps": round(float(fps), 2),
        "total_frames": total_frames,
        "duration_sec": duration_sec,
        "sampled_frame_count": len(sampled_frames),
        "sampled_frames": sampled_frames,
        "detections": all_detections,
        "model_name": model_name,
        "model_mode": model_mode,
        "fallback_reason": err,
    }
