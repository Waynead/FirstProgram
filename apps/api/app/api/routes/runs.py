from fastapi import APIRouter, HTTPException

from app.schemas.run import InjectedEvent, RunCreateRequest, RunSummary
from app.services.run_service import create_run, get_run, get_runtime


router = APIRouter()


@router.post("/runs", response_model=RunSummary)
def start_run(payload: RunCreateRequest) -> RunSummary:
    return create_run(payload)


@router.get("/runs/{run_id}", response_model=RunSummary)
def get_run_summary(run_id: str) -> RunSummary:
    return get_run(run_id)


@router.post("/runs/{run_id}/inject")
def inject_event(run_id: str, event: InjectedEvent):
    """Inject an event into a running simulation (consumed at the next step)."""
    summary = get_run(run_id)
    if summary.status != "running":
        raise HTTPException(status_code=400, detail=f"Run is {summary.status}, not running")

    runtime = get_runtime(run_id)
    if runtime is None:
        raise HTTPException(status_code=404, detail="Runtime instance not found (may have completed)")

    runtime.inject_event(event.model_dump())
    return {"ok": True, "message": f"Event '{event.event}' queued for next step"}
