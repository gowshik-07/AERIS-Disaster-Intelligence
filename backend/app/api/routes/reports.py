"""Reports, PDF/ZIP packages, GeoJSON, and CSV export routes."""

import json
import uuid
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.database import get_db
from app.database.models import (
    CriticalFacility,
    DamageAssessment,
    Detection,
    Disaster,
    PriorityZone,
    Report,
    Resource,
    ResourceAssignment,
    RoadBlockage,
    RouteRecommendation,
    UploadedFile,
    VerificationRecord,
)
from app.database.schemas import ReportGenerateRequest, ReportRead
from app.services.export_service import build_csv_export, build_geojson_export
from app.services.report_generation import (
    assemble_report_payload,
    build_assessment_zip,
    render_pdf_report,
)
from app.utils.error_handling import AerisError, ensure_found

router = APIRouter(prefix="/api", tags=["Reports & Exports"])


@router.get("/reports", response_model=List[ReportRead])
def list_reports(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(Report)
    if disaster_id is not None:
        q = q.filter(Report.disaster_id == disaster_id)
    return q.order_by(Report.created_at.desc()).all()


@router.post("/reports/generate", response_model=ReportRead, status_code=201)
def generate_report(payload: ReportGenerateRequest, db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    settings = get_settings()
    export_dir = Path(settings.export_dir)

    files = db.query(UploadedFile).filter(UploadedFile.disaster_id == disaster.id).all()
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()
    assignments = db.query(ResourceAssignment).filter(ResourceAssignment.disaster_id == disaster.id).all()
    routes = db.query(RouteRecommendation).filter(RouteRecommendation.disaster_id == disaster.id).all()
    verifications = db.query(VerificationRecord).filter(VerificationRecord.disaster_id == disaster.id).all()

    report_payload = assemble_report_payload(
        disaster=disaster,
        files=files,
        detections=detections,
        damages=damages,
        zones=zones,
        facilities=facilities,
        blockages=blockages,
        resources=resources,
        assignments=assignments,
        routes=routes,
        verifications=verifications,
    )

    pdf_path = export_dir / f"aeris_report_d{disaster.id}_{uuid.uuid4().hex[:8]}.pdf"
    render_pdf_report(report_payload, pdf_path)

    zip_path = build_assessment_zip(
        disaster=disaster,
        payload=report_payload,
        pdf_path=pdf_path,
        files=files,
        detections=detections,
        damages=damages,
        zones=zones,
        facilities=facilities,
        blockages=blockages,
        resources=resources,
        export_dir=export_dir,
    )

    rep = Report(
        disaster_id=disaster.id,
        title=payload.title or f"AERIS Assessment — {disaster.name}",
        summary_text=report_payload["executive_summary"],
        report_json=report_payload,
        pdf_path=str(pdf_path),
        zip_path=str(zip_path),
        is_demo=disaster.is_demo,
        provenance="SIMULATED" if disaster.is_demo else "DETERMINISTIC",
    )
    db.add(rep)
    db.commit()
    db.refresh(rep)
    return rep


@router.get("/reports/{report_id}/pdf")
def download_report_pdf(report_id: int, db: Session = Depends(get_db)):
    rep = ensure_found(db.query(Report).filter(Report.id == report_id).first(), "Report", report_id)
    if not rep.pdf_path or not Path(rep.pdf_path).exists():
        raise AerisError("PDF report file not found on disk.", status_code=404, code="PDF_MISSING")
    return FileResponse(path=rep.pdf_path, media_type="application/pdf", filename=f"aeris_report_{rep.id}.pdf")


@router.get("/reports/{report_id}/zip")
def download_report_zip(report_id: int, db: Session = Depends(get_db)):
    rep = ensure_found(db.query(Report).filter(Report.id == report_id).first(), "Report", report_id)
    if not rep.zip_path or not Path(rep.zip_path).exists():
        raise AerisError("ZIP assessment package not found on disk.", status_code=404, code="ZIP_MISSING")
    return FileResponse(path=rep.zip_path, media_type="application/zip", filename=f"aeris_package_{rep.id}.zip")


@router.get("/export/geojson")
def export_geojson(disaster_id: int = Query(...), db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    blockages = db.query(RoadBlockage).filter(RoadBlockage.disaster_id == disaster.id).all()

    geojson = build_geojson_export(disaster, detections, damages, zones, facilities, blockages)
    return Response(
        content=json.dumps(geojson, indent=2),
        media_type="application/geo+json",
        headers={"Content-Disposition": f'attachment; filename="aeris_disaster_{disaster.id}.geojson"'},
    )


@router.get("/export/csv")
def export_csv(disaster_id: int = Query(...), db: Session = Depends(get_db)):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == disaster_id).first(), "Disaster", disaster_id)
    detections = db.query(Detection).filter(Detection.disaster_id == disaster.id).all()
    damages = db.query(DamageAssessment).filter(DamageAssessment.disaster_id == disaster.id).all()
    zones = db.query(PriorityZone).filter(PriorityZone.disaster_id == disaster.id).all()
    facilities = db.query(CriticalFacility).filter(CriticalFacility.disaster_id == disaster.id).all()
    resources = db.query(Resource).filter(Resource.disaster_id == disaster.id).all()

    csv_text = build_csv_export(disaster, detections, damages, zones, facilities, resources)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="aeris_disaster_{disaster.id}.csv"'},
    )
