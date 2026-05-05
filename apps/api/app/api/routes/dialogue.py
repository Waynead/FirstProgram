from fastapi import APIRouter

from app.schemas.dialogue import DialogueRequest, DialogueResponse
from app.services.dialogue_service import create_dialogue_reply


router = APIRouter()


@router.post("/dialogue/reply", response_model=DialogueResponse)
def dialogue_reply(payload: DialogueRequest) -> DialogueResponse:
    return create_dialogue_reply(payload)
