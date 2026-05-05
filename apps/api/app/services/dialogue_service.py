import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SIMULATION_CORE = ROOT / "packages" / "simulation-core"
if str(SIMULATION_CORE) not in sys.path:
    sys.path.append(str(SIMULATION_CORE))

from llm.dialogue_service import DialogueContext, generate_dialogue_result  # noqa: E402

from app.schemas.dialogue import DialogueRequest, DialogueResponse


def create_dialogue_reply(payload: DialogueRequest) -> DialogueResponse:
    result = generate_dialogue_result(
        DialogueContext(
            scene_id=payload.scene_id,
            source_id=payload.source_id,
            target_id=payload.target_id,
            mode=payload.mode,
            event=payload.event,
            user_message=payload.user_message,
            source_state=payload.source_state,
            target_state=payload.target_state,
            memory=payload.memory,
        )
    )
    return DialogueResponse(
        reply=result.reply,
        provider=result.provider,
        model=result.model,
        mode=result.mode,
        used_fallback=result.used_fallback,
        cache_hit=result.cache_hit,
        elapsed_ms=result.elapsed_ms,
        prompt_digest=result.prompt_digest,
    )
