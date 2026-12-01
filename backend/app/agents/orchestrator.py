"""Central Agentic AI Orchestrator implementing a deterministic state machine."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy.orm import Session

from app.agents.accessibility_agent import run_accessibility_agent
from app.agents.base import AgentStepResult, execute_tracked_agent
from app.agents.damage_agent import run_damage_agent
from app.agents.geo_agent import run_geo_agent
from app.agents.intake_agent import run_intake_agent
from app.agents.planning_agent import run_planning_agent
from app.agents.prioritisation_agent import run_prioritisation_agent
from app.agents.reporting_agent import run_reporting_agent
from app.agents.verification_agent import run_verification_agent
from app.agents.vision_agent import run_vision_agent
from app.database.models import AnalysisJob, Disaster, UploadedFile


def _make_job_key(disaster_id: int, file_ids: List[int]) -> str:
    sorted_ids = ",".join(str(i) for i in sorted(file_ids))
    return f"d{disaster_id}:files[{sorted_ids}]"


def create_or_reuse_analysis_job(
    db: Session,
    disaster: Disaster,
    file_ids: List[int],
    force_rerun: bool = False,
) -> tuple[AnalysisJob, bool]:
    """Create a new AnalysisJob or prevent duplicate active/identical jobs unless force_rerun=True."""
    if not file_ids:
        file_ids = [
            f.id for f in db.query(UploadedFile).filter(UploadedFile.disaster_id == disaster.id).all()
        ]
    job_key = _make_job_key(disaster.id, file_ids)

    if not force_rerun:
        existing = (
            db.query(AnalysisJob)
            .filter(
                AnalysisJob.disaster_id == disaster.id,
                AnalysisJob.job_key == job_key,
                AnalysisJob.state.in_(["CREATED", "VALIDATING", "PROCESSING", "ANALYSING", "VERIFYING"]),
            )
            .order_by(AnalysisJob.id.desc())
            .first()
        )
        if existing:
            return existing, True

    job = AnalysisJob(
        disaster_id=disaster.id,
        job_key=job_key,
        state="CREATED",
        current_step="Queued",
        progress=0,
        file_ids=file_ids,
        is_demo=disaster.is_demo,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job, False


def execute_analysis_pipeline(
    db: Session,
    job_id: int,
    use_llm_reasoning: bool = False,
) -> Optional[AnalysisJob]:
    """Execute the 9-agent dependency pipeline with partial-failure preservation."""
    job = db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first()
    if job is None:
        return None

    disaster = db.query(Disaster).filter(Disaster.id == job.disaster_id).first()
    if disaster is None:
        job.state = "FAILED"
        job.error_message = "Associated disaster scenario was deleted."
        db.commit()
        return job

    job.started_at = datetime.now(timezone.utc)
    job.state = "VALIDATING"
    job.current_step = "DataIntakeAgent"
    job.progress = 10
    db.commit()

    files = (
        db.query(UploadedFile)
        .filter(UploadedFile.disaster_id == disaster.id, UploadedFile.id.in_(job.file_ids))
        .all()
        if job.file_ids
        else []
    )

    failures: List[str] = []

    def _run_step(order: int, name: str, state: str, prog: int, fn, inp: dict) -> AgentStepResult:
        job.state = state
        job.current_step = name
        job.progress = prog
        db.commit()
        res = execute_tracked_agent(db, job.id, name, order, inp, fn)
        if res.status == "FAILED":
            failures.append(f"{name}: {res.error_message}")
        return res

    # 1. Data Intake Agent
    intake_res = _run_step(
        1, "DataIntakeAgent", "VALIDATING", 15,
        lambda: run_intake_agent(db, disaster, files),
        {"file_count": len(files)},
    )

    # 2. Vision Analysis Agent
    vision_res = _run_step(
        2, "VisionAnalysisAgent", "PROCESSING", 30,
        lambda: run_vision_agent(db, disaster.id, job.id, files),
        {"media_files": intake_res.output.get("media_files", 0)},
    )

    # 3. Damage Assessment Agent
    damage_res = _run_step(
        3, "DamageAssessmentAgent", "PROCESSING", 45,
        lambda: run_damage_agent(db, disaster.id, files),
        {"files_analyzed": len(vision_res.output.get("files_analyzed", []))},
    )

    # 4. Geospatial Agent
    _run_step(
        4, "GeospatialAgent", "ANALYSING", 58,
        lambda: run_geo_agent(db, disaster.id),
        {"disaster_id": disaster.id},
    )

    # 5. Accessibility Agent
    _run_step(
        5, "AccessibilityAgent", "ANALYSING", 70,
        lambda: run_accessibility_agent(db, disaster.id),
        {"disaster_id": disaster.id},
    )

    # 6. Prioritisation Agent
    _run_step(
        6, "PrioritisationAgent", "ANALYSING", 80,
        lambda: run_prioritisation_agent(db, disaster),
        {"disaster_id": disaster.id},
    )

    # 7. Response Planning Agent
    plan_res = _run_step(
        7, "ResponsePlanningAgent", "ANALYSING", 88,
        lambda: run_planning_agent(db, disaster),
        {"disaster_id": disaster.id},
    )

    # 8. Verification Agent
    verif_res = _run_step(
        8, "VerificationAgent", "VERIFYING", 94,
        lambda: run_verification_agent(db, disaster),
        {"disaster_id": disaster.id},
    )

    # 9. Reporting Agent
    shortages_cnt = len(plan_res.output.get("shortages", [])) if plan_res.status == "COMPLETED" else 0
    warnings_cnt = len(verif_res.output.get("warnings", [])) if verif_res.status == "COMPLETED" else 0
    _run_step(
        9, "ReportingAgent", "VERIFYING", 98,
        lambda: run_reporting_agent(
            db, disaster, use_llm_reasoning=use_llm_reasoning,
            verification_warnings_count=warnings_cnt,
            shortage_count=shortages_cnt,
        ),
        {"use_llm_reasoning": use_llm_reasoning},
    )

    job.completed_at = datetime.now(timezone.utc)
    job.progress = 100
    if len(failures) == 9:
        job.state = "FAILED"
        job.current_step = "Failed"
        job.error_message = "; ".join(failures)
    elif failures:
        job.state = "PARTIALLY_COMPLETED"
        job.current_step = "Partially Completed"
        job.error_message = "; ".join(failures)
    else:
        job.state = "COMPLETED"
        job.current_step = "Completed"

    job.summary_json = {
        "detections_created": vision_res.output.get("detections_created", 0),
        "damage_assessments_created": damage_res.output.get("assessments_created", 0),
        "verification_warnings": verif_res.output.get("warnings", []),
        "failures": failures,
    }
    db.commit()
    db.refresh(job)
    return job
