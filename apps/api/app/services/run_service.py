import json
import sys
from threading import Lock, Thread
from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

ROOT = Path(__file__).resolve().parents[4]
SIMULATION_CORE = ROOT / "packages" / "simulation-core"
if str(SIMULATION_CORE) not in sys.path:
    sys.path.append(str(SIMULATION_CORE))

from engine.runtime import SimulationRuntime  # noqa: E402

from app.schemas.run import RunCreateRequest, RunSummary


RUN_CACHE: dict[str, dict] = {}
RUN_STATUS: dict[str, dict] = {}
RUN_LOCK = Lock()
RUNTIME_INSTANCES: dict[str, SimulationRuntime] = {}  # run_id -> active runtime for live injection


def create_run(payload: RunCreateRequest) -> RunSummary:
    run_id = f"run-{uuid4().hex[:8]}"
    output_path = str((ROOT / "data" / "outputs" / run_id).resolve())
    created_at = datetime.now().isoformat()
    with RUN_LOCK:
        RUN_STATUS[run_id] = {
            "run_id": run_id,
            "experiment_id": payload.experiment_id,
            "status": "queued",
            "steps": payload.steps,
            "seed": payload.seed,
            "generated_at": created_at,
            "output_path": output_path,
            "summary": {
                "steps": payload.steps,
                "seed": payload.seed,
                "agentCount": 0,
                "behaviorCount": 0,
                "dialogueCount": 0,
                "mentalCount": 0,
                "interactionCount": 0,
                "assessmentCount": 0,
                "checkpointCount": 0,
                "events": [],
                "sceneSequence": [],
            },
            "error": None,
        }

    worker = Thread(
        target=_execute_run,
        args=(run_id, payload.experiment_id, payload.steps, payload.seed,
              [item.model_dump() for item in payload.interventions],
              [item.model_dump() for item in payload.injected_events]),
        daemon=True,
    )
    worker.start()

    return RunSummary(
        run_id=run_id,
        experiment_id=payload.experiment_id,
        status="queued",
        steps=payload.steps,
        seed=payload.seed,
        generated_at=created_at,
        output_path=output_path,
        summary=RUN_STATUS[run_id]["summary"],
    )


def get_run(run_id: str) -> RunSummary:
    with RUN_LOCK:
        status_entry = RUN_STATUS.get(run_id)
    if not status_entry:
        raise HTTPException(status_code=404, detail="Run not found")
    return RunSummary(
        run_id=status_entry["run_id"],
        experiment_id=status_entry["experiment_id"],
        status=status_entry["status"],
        steps=status_entry["steps"],
        seed=status_entry.get("seed", 42),
        generated_at=status_entry["generated_at"],
        output_path=status_entry["output_path"],
        summary=status_entry["summary"],
        error=status_entry.get("error"),
    )


def get_run_result(run_id: str) -> dict:
    with RUN_LOCK:
        status_entry = RUN_STATUS.get(run_id)
    if status_entry and status_entry["status"] == "failed":
        raise HTTPException(status_code=500, detail=status_entry.get("error") or "Run failed")
    if status_entry and status_entry["status"] != "completed":
        raise HTTPException(status_code=409, detail="Run still in progress")

    result = RUN_CACHE.get(run_id)
    if result:
        return result

    output_dir = ROOT / "data" / "outputs" / run_id
    summary_file = output_dir / "summary.json"
    if not summary_file.exists():
        raise HTTPException(status_code=404, detail="Result not found")

    with summary_file.open("r", encoding="utf-8") as handle:
        summary = json.load(handle)

    payload = {
        "run_id": run_id,
        "experiment_id": summary["experiment_id"],
        "steps": summary["steps"],
        "seed": summary.get("seed", 42),
        "generated_at": summary.get("generated_at", datetime.now().isoformat()),
        "output_path": str(output_dir.resolve()),
        "summary": summary,
    }

    for name in (
        "behavior_logs",
        "dialogue_logs",
        "mental_logs",
        "phq9_assessment_logs",
        "interaction_logs",
        "causal_chain",
        "intervention_logs",
        "checkpoint_logs",
        "relation_snapshot",
        "replay_frames",
    ):
        path = output_dir / f"{name}.json"
        if path.exists():
            with path.open("r", encoding="utf-8") as handle:
                payload[name] = json.load(handle)

    return payload


def get_runtime(run_id: str) -> SimulationRuntime | None:
    """Get the active runtime instance for a running simulation (for live event injection)."""
    return RUNTIME_INSTANCES.get(run_id)


def _execute_run(run_id: str, experiment_id: str, steps: int, seed: int,
                 interventions: list[dict], injected_events: list[dict] | None = None) -> None:
    with RUN_LOCK:
        if run_id in RUN_STATUS:
            RUN_STATUS[run_id]["status"] = "running"
    runtime = SimulationRuntime(root=ROOT)
    RUNTIME_INSTANCES[run_id] = runtime
    try:
        result = runtime.run(
            run_id=run_id,
            experiment_id=experiment_id,
            steps=steps,
            seed=seed,
            interventions=interventions,
            injected_events=injected_events,
        )
        with RUN_LOCK:
            RUN_CACHE[run_id] = result
            RUN_STATUS[run_id] = {
                "run_id": run_id,
                "experiment_id": experiment_id,
                "status": "completed",
                "steps": steps,
                "seed": seed,
                "generated_at": result["generated_at"],
                "output_path": str((ROOT / "data" / "outputs" / run_id).resolve()),
                "summary": result["summary"],
                "error": None,
            }
    except Exception as exc:
        import traceback
        print(f"\n!!! SIMULATION RUN FAILED: {run_id} !!!")
        print(f"Error: {exc}")
        traceback.print_exc()
        print(f"!!! END TRACEBACK !!!\n")
        with RUN_LOCK:
            existing = RUN_STATUS.get(run_id, {})
            RUN_STATUS[run_id] = {
                "run_id": run_id,
                "experiment_id": experiment_id,
                "status": "failed",
                "steps": steps,
                "seed": seed,
                "generated_at": existing.get("generated_at", datetime.now().isoformat()),
                "output_path": str((ROOT / "data" / "outputs" / run_id).resolve()),
                "summary": existing.get("summary", {}),
                "error": str(exc),
            }
    finally:
        RUNTIME_INSTANCES.pop(run_id, None)
