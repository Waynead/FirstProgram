from fastapi import APIRouter

from app.services.overview_service import get_overview


router = APIRouter()


@router.get("/overview")
def overview() -> dict:
    return get_overview()
