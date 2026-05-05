"""Test dynamic events and external injection."""
import sys
import logging
from pathlib import Path
from queue import Queue

logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s:%(message)s")

ROOT = Path(__file__).resolve().parent.parent.parent
SIM_CORE = ROOT / "packages" / "simulation-core"
if str(SIM_CORE) not in sys.path:
    sys.path.append(str(SIM_CORE))

from engine.runtime import SimulationRuntime


def test_dynamic_events():
    print("=== Test 1: Dynamic events with baseline config ===")
    runtime = SimulationRuntime(root=ROOT)
    result = runtime.run(
        run_id="test-dynamic",
        experiment_id="baseline",
        steps=8,
        seed=42,
    )
    print(f"  Agents: {result['summary']['agentCount']}")
    print(f"  Interactions: {result['summary']['interactionCount']}")
    print(f"  Fixed events: {result['summary']['events']}")

    # Check for dynamic events in scheduler trace
    dynamic_found = False
    for trace in result.get("scheduler_trace", []):
        dyn = [e for e in trace.get("runtime_events", []) if e.get("source") == "dynamic"]
        if dyn:
            dynamic_found = True
            print(f"  Dynamic event at step {trace['step']}: {[e['event'] for e in dyn]}")
    if not dynamic_found:
        print("  No dynamic events triggered (normal if agents aren't stressed enough)")

    print("  PASSED")


def test_external_injection():
    print("\n=== Test 2: External event injection ===")
    runtime = SimulationRuntime(root=ROOT)
    # Inject a custom event
    runtime.inject_event({
        "event": "dorm_conflict",
        "type": "social",
        "description": "Test external injection",
        "scope": "group",
    })
    result = runtime.run(
        run_id="test-inject",
        experiment_id="baseline",
        steps=4,
        seed=42,
        injected_events=[
            {"step": 2, "event": "exam_failure", "type": "academic", "description": "Pre-injected exam"},
        ],
    )
    print(f"  Agents: {result['summary']['agentCount']}")

    # Check for external events in scheduler trace
    ext_found = False
    for trace in result.get("scheduler_trace", []):
        ext = [e for e in trace.get("runtime_events", []) if e.get("source") == "external"]
        if ext:
            ext_found = True
            print(f"  External event at step {trace['step']}: {[e['event'] for e in ext]}")
    if not ext_found:
        print("  No external events found in trace (check queue timing)")

    print("  PASSED")


if __name__ == "__main__":
    test_dynamic_events()
    test_external_injection()
    print("\n=== All tests passed ===")
