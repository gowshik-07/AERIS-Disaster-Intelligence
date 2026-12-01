"""Agentic analysis job orchestration and status routes."""

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import create_or_reuse_analysis_job, execute_analysis_pipeline
from app.database.database import SessionLocal, get_db
from app.database.models import AnalysisJob, Disaster
from app.database.schemas import AnalysisJobRead, AnalysisStartRequest
from app.utils.error_handling import ensure_found

router = APIRouter(prefix="/api", tags=["Analysis & Agents"])


def _run_job_in_background(job_id: int, use_llm_reasoning: bool) -> None:
    db = SessionLocal()
    try:
        execute_analysis_pipeline(db, job_id, use_llm_reasoning=use_llm_reasoning)
    finally:
        db.close()


@router.post("/analysis/start", response_model=AnalysisJobRead, status_code=202)
def start_analysis(
    payload: AnalysisStartRequest,
    background_tasks: BackgroundTasks,
    sync: bool = Query(default=False, description="Run synchronously when true (useful for scripts/tests)"),
    db: Session = Depends(get_db),
):
    disaster = ensure_found(db.query(Disaster).filter(Disaster.id == payload.disaster_id).first(), "Disaster", payload.disaster_id)
    job, reused = create_or_reuse_analysis_job(
        db,
        disaster=disaster,
        file_ids=payload.file_ids,
        force_rerun=payload.force_rerun,
    )
    if not reused:
        if sync:
            execute_analysis_pipeline(db, job.id, use_llm_reasoning=payload.use_llm_reasoning)
            db.refresh(job)
        else:
            background_tasks.add_task(_run_job_in_background, job.id, payload.use_llm_reasoning)
    return job


@router.get("/analysis", response_model=List[AnalysisJobRead])
def list_analysis_jobs(disaster_id: Optional[int] = Query(default=None), db: Session = Depends(get_db)):
    q = db.query(AnalysisJob)
    if disaster_id is not None:
        q = q.filter(AnalysisJob.disaster_id == disaster_id)
    return q.order_by(AnalysisJob.id.desc()).all()


@router.get("/analysis/{job_id}", response_model=AnalysisJobRead)
def get_analysis_job(job_id: int, db: Session = Depends(get_db)):
    job = ensure_found(db.query(AnalysisJob).filter(AnalysisJob.id == job_id).first(), "AnalysisJob", job_id)
    return job
