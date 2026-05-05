from fastapi import APIRouter

from app.services.config_service import list_experiments


router = APIRouter()


@router.get("/experiments")
def experiments() -> list[dict]:
    return list_experiments()
