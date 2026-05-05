from fastapi import APIRouter

from app.services.config_service import list_scene_configs


router = APIRouter()


@router.get("/scenes")
def scenes() -> list[dict]:
    return list_scene_configs()
