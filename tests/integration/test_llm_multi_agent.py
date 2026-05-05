"""Quick integration test - 2 steps only."""
import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.WARNING, format="%(levelname)s:%(name)s:%(message)s")

ROOT = Path(__file__).resolve().parent.parent.parent
SIM_CORE = ROOT / "packages" / "simulation-core"
if str(SIM_CORE) not in sys.path:
    sys.path.append(str(SIM_CORE))

from engine.runtime import SimulationRuntime

runtime = SimulationRuntime(root=ROOT)
print("Running 2-step simulation...")
result = runtime.run(
    run_id="test-integration",
    experiment_id="baseline",
    steps=2,
    seed=42,
)

print(f"\nRun completed!")
print(f"  Agents: {result['summary']['agentCount']}")
print(f"  Interactions: {result['summary']['interactionCount']}")
print(f"  Dialogues: {result['summary']['dialogueCount']}")
print(f"  Behaviors: {result['summary']['behaviorCount']}")

# Check interaction logs for multi-turn
multi_turn = [log for log in result.get("interaction_logs", []) if log.get("total_turns")]
print(f"\n  Multi-turn interactions: {len(multi_turn)}")
for log in multi_turn[:3]:
    print(f"    {log['source']} -> {log['target']}: turn {log.get('turn_index', '?')}/{log.get('total_turns', '?')} - {log['content'][:50]}")

# Check for LLM-driven decisions
for frame in result.get("replay_frames", [])[:1]:
    for agent_info in frame.get("agents", [])[:2]:
        print(f"\n  Agent: {agent_info.get('agent_id', '?')}")
        print(f"    Action: {agent_info.get('action', '?')}")
