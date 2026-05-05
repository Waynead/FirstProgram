from fastapi import APIRouter

from app.services.run_service import get_run_result


router = APIRouter()


@router.get("/results/{run_id}")
def results(run_id: str) -> dict:
    return get_run_result(run_id)
