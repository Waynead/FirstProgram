from pydantic import BaseModel, Field


class CheckpointIntervention(BaseModel):
    checkpoint_id: str
    action: str = Field(default="no_intervention")


class InjectedEvent(BaseModel):
    step: int = Field(default=0, ge=0, le=240, description="Target step (0 = next step for runtime injection)")
    event: str = Field(..., description="Event name, e.g. exam_failure, dorm_conflict")
    type: str = Field(default="custom", description="Event category: academic / social / health / custom")
    description: str = Field(default="")
    scope: str = Field(default="group", description="group / local / digital")
    target: str | None = Field(default=None, description="Specific agent_id, or None for all agents")
    impact_override: dict | None = Field(default=None, description="Custom impact values, e.g. {'stress': 0.1, 'mood_valence': -0.08}")


class RunCreateRequest(BaseModel):
    experiment_id: str = Field(..., description="Experiment configuration id")
    seed: int = Field(default=42, description="Simulation random seed")
    steps: int = Field(default=24, ge=1, le=240, description="Simulation steps")
    interventions: list[CheckpointIntervention] = Field(default_factory=list)
    injected_events: list[InjectedEvent] = Field(default_factory=list, description="Pre-configured events to inject at specific steps")


class RunSummary(BaseModel):
    run_id: str
    experiment_id: str
    status: str
    steps: int
    seed: int
    generated_at: str
    output_path: str
    summary: dict
    error: str | None = None
