"""Base classes and structured execution tracker for AERIS agents."""

import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from app.database.models import AgentExecution
from app.utils.logging import logger


@dataclass
class AgentStepResult:
    agent_name: str
    status: str = "COMPLETED"  # COMPLETED, FAILED, SKIPPED
    execution_mode: str = "DETERMINISTIC"  # DETERMINISTIC, MODEL_INFERENCE, LLM_REASONING, FALLBACK
    output: Dict[str, Any] = field(default_factory=dict)
    error_message: Optional[str] = None
    recoverable: bool = False


def execute_tracked_agent(
    db: Session,
    job_id: int,
    agent_name: str,
    step_order: int,
    input_summary: Dict[str, Any],
    fn: Callable[[], AgentStepResult],
    max_retries: int = 1,
) -> AgentStepResult:
    """Run an agent step with structured DB tracking, timing, and bounded retry on recoverable errors."""
    record = AgentExecution(
        job_id=job_id,
        agent_name=agent_name,
        step_order=step_order,
        status="RUNNING",
        execution_mode="DETERMINISTIC",
        input_summary=input_summary,
        started_at=datetime.now(timezone.utc),
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    t0 = time.perf_counter()
    attempt = 0
    last_result: Optional[AgentStepResult] = None

    while attempt <= max_retries:
        try:
            res = fn()
            last_result = res
            if res.status == "FAILED" and res.recoverable and attempt < max_retries:
                attempt += 1
                record.retry_count = attempt
                db.commit()
                continue
            break
        except Exception as exc:
            logger.exception("Agent %s raised exception on attempt %s", agent_name, attempt)
            last_result = AgentStepResult(
                agent_name=agent_name,
                status="FAILED",
                execution_mode="DETERMINISTIC",
                output={},
                error_message=str(exc),
                recoverable=True,
            )
            if attempt < max_retries:
                attempt += 1
                record.retry_count = attempt
                db.commit()
                continue
            break

    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    assert last_result is not None
    record.status = last_result.status
    record.execution_mode = last_result.execution_mode
    record.output_json = last_result.output
    record.error_message = last_result.error_message
    record.duration_ms = elapsed_ms
    record.completed_at = datetime.now(timezone.utc)
    db.commit()
    return last_result
