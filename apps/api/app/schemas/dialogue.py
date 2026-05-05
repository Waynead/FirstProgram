from pydantic import BaseModel, Field


class DialogueRequest(BaseModel):
    scene_id: str = Field(default="classroom")
    source_id: str = Field(default="student-player")
    target_id: str = Field(default="student-01")
    mode: str = Field(default="peer_sync")
    event: str | None = None
    user_message: str = Field(..., min_length=1)
    source_state: dict = Field(default_factory=dict)
    target_state: dict = Field(default_factory=dict)
    memory: list[str] = Field(default_factory=list)


class DialogueResponse(BaseModel):
    reply: str
    provider: str
    model: str
    mode: str
    used_fallback: bool
    cache_hit: bool
    elapsed_ms: int
    prompt_digest: str
