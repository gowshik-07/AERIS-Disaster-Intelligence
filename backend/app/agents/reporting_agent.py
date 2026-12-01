"""I. Reporting Agent — compiles grounded assessment report, PDF, and ZIP export."""

import uuid
from pathlib import Path
from typing import Any, Dict

from sqlalchemy.orm import Session

from app.agents.base import AgentStepResult
from app.config import get_settings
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
from app.services.llm_reasoning import generate_grounded_reasoning
from app.services.report_generation import (
    assemble_report_payload,
    build_assessment_zip,
    render_pdf_report,
)


def run_reporting_agent(
    db: Session,
    disaster: Disaster,
    use_llm_reasoning: bool = False,
    verification_warnings_count: int = 0,
    shortage_count: int = 0,
) -> AgentStepResult:
    """Generate structured report, PDF, and downloadable ZIP bundle."""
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

    top_zones = [
        {
            "name": z.name,
            "score": z.manual_override_score if z.manual_override_score is not None else z.priority_score,
            "level": z.manual_override_level or z.priority_level,
        }
        for z in sorted(
            zones,
            key=lambda x: x.manual_override_score if x.manual_override_score is not None else x.priority_score,
            reverse=True,
        )
    ]

    facts: Dict[str, Any] = {
        "scenario_name": disaster.name,
        "is_demo": disaster.is_demo,
        "detection_count": len(detections),
        "damage_count": len(damages),
        "top_zones": top_zones[:5],
        "shortage_count": shortage_count,
        "verification_warnings": verification_warnings_count,
    }
    narrative, exec_mode = generate_grounded_reasoning(facts, enable_llm=use_llm_reasoning)

    payload = assemble_report_payload(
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
        llm_narrative=narrative,
    )

    pdf_path = export_dir / f"aeris_report_disaster_{disaster.id}_{uuid.uuid4().hex[:8]}.pdf"
    render_pdf_report(payload, pdf_path)

    zip_path = build_assessment_zip(
        disaster=disaster,
        payload=payload,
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

    report_row = Report(
        disaster_id=disaster.id,
        title=f"AERIS Assessment — {disaster.name}",
        summary_text=narrative,
        report_json=payload,
        pdf_path=str(pdf_path),
        zip_path=str(zip_path),
        is_demo=disaster.is_demo,
        provenance="SIMULATED" if disaster.is_demo else exec_mode,
    )
    db.add(report_row)
    db.commit()
    db.refresh(report_row)

    return AgentStepResult(
        agent_name="ReportingAgent",
        status="COMPLETED",
        execution_mode=exec_mode,
        output={
            "report_id": report_row.id,
            "pdf_generated": pdf_path.exists(),
            "zip_generated": zip_path.exists(),
        },
    )
