from pydantic import BaseModel, Field


class CheckpointIntervention(BaseModel):
    checkpoint_id: str
    action: str = Field(default="no_intervention")


class RunCreateRequest(BaseModel):
    experiment_id: str = Field(..., description="Experiment configuration id")
    seed: int = Field(default=42, description="Simulation random seed")
    steps: int = Field(default=24, ge=1, le=240, description="Simulation steps")
    interventions: list[CheckpointIntervention] = Field(default_factory=list)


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
