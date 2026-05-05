from fastapi import APIRouter

from app.schemas.run import RunCreateRequest, RunSummary
from app.services.run_service import create_run, get_run


router = APIRouter()


@router.post("/runs", response_model=RunSummary)
def start_run(payload: RunCreateRequest) -> RunSummary:
    return create_run(payload)


@router.get("/runs/{run_id}", response_model=RunSummary)
def get_run_summary(run_id: str) -> RunSummary:
    return get_run(run_id)
