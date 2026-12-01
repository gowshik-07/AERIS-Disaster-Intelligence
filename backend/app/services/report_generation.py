"""Structured disaster assessment report, PDF rendering, and ZIP package builder."""

import json
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.database.models import (
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    Resource,
    ResourceAssignment,
    RoadBlockage,
    RouteRecommendation,
    UploadedFile,
    VerificationRecord,
)
from app.services.export_service import build_csv_export, build_geojson_export


def assemble_report_payload(
    disaster: Disaster,
    files: List[UploadedFile],
    detections: List[Detection],
    damages: List[DamageAssessment],
    zones: List[PriorityZone],
    facilities: List[CriticalFacility],
    blockages: List[RoadBlockage],
    resources: List[Resource],
    assignments: List[ResourceAssignment],
    routes: List[RouteRecommendation],
    verifications: List[VerificationRecord],
    llm_narrative: Optional[str] = None,
) -> Dict[str, Any]:
    """Assemble a complete, provenance-tagged assessment report dictionary."""
    now = datetime.now(timezone.utc).isoformat()
    georef_files = sum(1 for f in files if f.georeferenced)
    georef_dets = sum(1 for d in detections if d.georeferenced)

    limitations = [
        "Decision-support intelligence only; does NOT automatically dispatch emergency services.",
        "Generic COCO object detection (e.g., YOLOv8) detects people/vehicles/boats, not structural damage.",
        "Without ground control point (GCP) validation, the 10-metre positional accuracy target is NOT claimed achieved.",
        "Person detections in aerial imagery indicate detected persons only, never confirmed trapped survivors.",
    ]
    if disaster.is_demo:
        limitations.insert(0, "SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.")

    if any(r.routing_engine != "OSRM_EXTERNAL" for r in routes):
        limitations.append(
            "Route recommendations use local NetworkX road-graph fallback with nominal average speed assumptions."
        )

    verified_count = len(verifications)
    summary_text = llm_narrative or (
        f"AERIS Assessment for '{disaster.name}' ({disaster.disaster_type} at {disaster.location_name}). "
        f"Analyzed {len(files)} input source(s) ({georef_files} georeferenced), yielding {len(detections)} "
        f"object detection(s) ({georef_dets} georeferenced) and {len(damages)} damage record(s). "
        f"Identified {len(zones)} priority zone(s), {len(blockages)} road blockage report(s), "
        f"{len(facilities)} critical facility/ies, and {len(assignments)} recommended resource assignment(s). "
        f"Human audit records logged: {verified_count}."
    )

    return {
        "system": "AERIS — Agentic Emergency Response & Intelligence System",
        "generated_at": now,
        "is_demo": disaster.is_demo,
        "simulation_notice": (
            "SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS."
            if disaster.is_demo
            else None
        ),
        "scenario": {
            "id": disaster.id,
            "name": disaster.name,
            "type": disaster.disaster_type,
            "location": disaster.location_name,
            "center_lat": disaster.center_lat,
            "center_lon": disaster.center_lon,
            "provenance": disaster.provenance,
        },
        "executive_summary": summary_text,
        "input_sources": [
            {
                "id": f.id,
                "filename": f.original_filename,
                "category": f.file_category,
                "georeferenced": f.georeferenced,
                "crs": f.crs,
                "status": f.processing_status,
                "provenance": f.provenance,
            }
            for f in files
        ],
        "detection_summary": {
            "total": len(detections),
            "georeferenced": georef_dets,
            "by_label": _count_by(detections, lambda d: d.label),
            "by_mode": _count_by(detections, lambda d: d.model_mode),
        },
        "damage_summary": {
            "total": len(damages),
            "by_level": _count_by(damages, lambda d: d.reviewed_damage_level or d.damage_level),
            "models_used": sorted({d.model_used for d in damages}),
        },
        "road_accessibility": {
            "total_blockages": len(blockages),
            "confirmed_blockages": sum(1 for b in blockages if b.verification_status == "confirmed"),
            "routes_computed": len(routes),
            "routing_engines": sorted({r.routing_engine for r in routes}),
        },
        "priority_zones": [
            {
                "zone_code": z.zone_code,
                "name": z.name,
                "effective_score": z.manual_override_score if z.manual_override_score is not None else z.priority_score,
                "effective_level": z.manual_override_level or z.priority_level,
                "confidence": z.confidence,
                "uncertainty": z.uncertainty,
                "missing_factors": z.missing_factors,
                "recommended_action": z.recommended_action,
                "verification_status": z.verification_status,
            }
            for z in sorted(
                zones,
                key=lambda x: x.manual_override_score if x.manual_override_score is not None else x.priority_score,
                reverse=True,
            )
        ],
        "resource_recommendations": [
            {
                "resource_id": a.resource_id,
                "priority_zone_id": a.priority_zone_id,
                "allocated_quantity": a.allocated_quantity,
                "distance_km": a.distance_km,
                "accessibility_status": a.accessibility_status,
                "status": a.status,
                "rationale": a.rationale,
            }
            for a in assignments
        ],
        "human_verification": {
            "total_audit_events": verified_count,
            "recent_actions": [
                {
                    "entity_type": v.entity_type,
                    "entity_id": v.entity_id,
                    "action": v.action,
                    "reviewer": v.reviewer_name,
                    "timestamp": v.created_at.isoformat() if v.created_at else None,
                }
                for v in verifications[:15]
            ],
        },
        "system_limitations": limitations,
    }


def _count_by(items, key_fn) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for item in items:
        k = str(key_fn(item))
        counts[k] = counts.get(k, 0) + 1
    return counts


def render_pdf_report(payload: Dict[str, Any], output_path: Path) -> Path:
    """Render a structured PDF assessment report using ReportLab."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(output_path), pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("AerisTitle", parent=styles["Heading1"], fontSize=16, textColor=colors.HexColor("#0f172a"))
    h2 = ParagraphStyle("AerisH2", parent=styles["Heading2"], fontSize=12, textColor=colors.HexColor("#0369a1"), spaceBefore=10)
    warn_style = ParagraphStyle("AerisWarn", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#b91c1c"), spaceAfter=8)
    body = styles["Normal"]

    story: List[Any] = []
    story.append(Paragraph("AERIS — Disaster Assessment & Response Intelligence Report", title_style))
    story.append(Spacer(1, 6))

    if payload.get("is_demo"):
        story.append(Paragraph("<b>WARNING: SIMULATED DEMONSTRATION DATA — NOT REAL DISASTER OBSERVATIONS.</b>", warn_style))

    scen = payload["scenario"]
    story.append(Paragraph(
        f"<b>Incident:</b> {scen['name']} ({scen['type']}) — {scen['location']}<br/>"
        f"<b>Generated:</b> {payload['generated_at']}",
        body,
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Executive Summary", h2))
    story.append(Paragraph(payload["executive_summary"], body))

    story.append(Paragraph("Priority Zones", h2))
    pz_rows = [["Zone", "Score", "Level", "Confidence", "Uncertainty", "Verification"]]
    for z in payload.get("priority_zones", [])[:10]:
        pz_rows.append([
            z["name"][:28],
            str(z["effective_score"]),
            z["effective_level"],
            f"{z['confidence']:.2f}",
            f"{z['uncertainty']:.2f}",
            z["verification_status"],
        ])
    if len(pz_rows) == 1:
        pz_rows.append(["No priority zones generated", "-", "-", "-", "-", "-"])

    t = Table(pz_rows, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0f172a")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    story.append(t)

    story.append(Paragraph("Detections & Damage Assessment", h2))
    det_s = payload["detection_summary"]
    dmg_s = payload["damage_summary"]
    story.append(Paragraph(
        f"Total detections: {det_s['total']} (Georeferenced: {det_s['georeferenced']}). "
        f"Classes: {json.dumps(det_s['by_label'])}.<br/>"
        f"Total damage records: {dmg_s['total']}. Levels: {json.dumps(dmg_s['by_level'])}.",
        body,
    ))

    story.append(Paragraph("System Limitations & Epistemic Notice", h2))
    for lim in payload.get("system_limitations", []):
        story.append(Paragraph(f"• {lim}", body))

    doc.build(story)
    return output_path


def build_assessment_zip(
    disaster: Disaster,
    payload: Dict[str, Any],
    pdf_path: Path,
    files: List[UploadedFile],
    detections: List[Detection],
    damages: List[DamageAssessment],
    zones: List[PriorityZone],
    facilities: List[CriticalFacility],
    blockages: List[RoadBlockage],
    resources: List[Resource],
    export_dir: Path,
) -> Path:
    """Create a downloadable ZIP containing report JSON, PDF, GeoJSON, CSV, and annotated imagery."""
    export_dir.mkdir(parents=True, exist_ok=True)
    zip_path = export_dir / f"aeris_package_disaster_{disaster.id}_{uuid.uuid4().hex[:8]}.zip"

    geojson_data = build_geojson_export(disaster, detections, damages, zones, facilities, blockages)
    csv_data = build_csv_export(disaster, detections, damages, zones, facilities, resources)

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("report.json", json.dumps(payload, indent=2, default=str))
        zf.writestr("georeferenced_export.geojson", json.dumps(geojson_data, indent=2, default=str))
        zf.writestr("assessment_records.csv", csv_data)
        if pdf_path.exists():
            zf.write(pdf_path, arcname="assessment_report.pdf")
        seen_annotated = set()
        for f in files:
            if f.annotated_path and Path(f.annotated_path).exists():
                arc = f"annotated_images/{Path(f.annotated_path).name}"
                if arc not in seen_annotated:
                    zf.write(f.annotated_path, arcname=arc)
                    seen_annotated.add(arc)

    return zip_path
