from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "packages" / "simulation-core"))

from engine.runtime import SimulationRuntime  # noqa: E402


if __name__ == "__main__":
    runtime = SimulationRuntime(root=ROOT)
    result = runtime.run(run_id="local-demo-run", experiment_id="baseline", steps=12, seed=42)
    print(result["summary"])
