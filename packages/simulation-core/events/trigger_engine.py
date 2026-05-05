from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Condition evaluators for dynamic events
# ---------------------------------------------------------------------------

def _get_agent_metric(agent, metric: str) -> float:
    """Extract a single metric value from an agent's psychological state."""
    ps = agent.psychology
    mapping = {
        "agent_stress": ps.stress,
        "agent_loneliness": ps.loneliness,
        "agent_anxiety": ps.anxiety,
        "agent_self_esteem": ps.self_esteem,
        "agent_mood": ps.mood_valence,
        "agent_energy": ps.energy,
        "agent_support": ps.support,
    }
    return mapping.get(metric, 0.0)


def _compare(value: float, operator: str, threshold: float) -> bool:
    ops = {">": value > threshold, "<": value < threshold,
           ">=": value >= threshold, "<=": value <= threshold,
           "==": value == threshold}
    return ops.get(operator, False)


def _evaluate_condition(
    condition: dict[str, Any],
    agents: list,
    current_scene_id: str,
    interaction_logs: list[dict],
    coordinator_triggered: bool,
) -> bool:
    """Evaluate a single dynamic event condition. Returns True if triggered."""
    metric = condition.get("metric", "")
    operator = condition.get("operator", ">")
    threshold = float(condition.get("threshold", 0.5))
    min_count = int(condition.get("min_count", 1))
    scene_filter = condition.get("scene")

    # Scene filter: skip if not in the right scene
    if scene_filter and current_scene_id != scene_filter:
        return False

    # Aggregate metrics
    if metric in ("average_mood", "average_stress", "average_anxiety",
                   "average_loneliness", "average_energy", "average_support"):
        inner_metric = "agent_" + metric.split("_", 1)[1]
        values = [_get_agent_metric(a, inner_metric) for a in agents]
        avg = sum(values) / len(values) if values else 0.0
        return _compare(avg, operator, threshold)

    if metric == "interaction_conflict_count":
        conflict_count = sum(
            1 for log in interaction_logs
            if log.get("mode") in ("conflict", "pressure", "rumor")
        )
        return _compare(conflict_count, operator, threshold)

    if metric == "coordinator_triggered":
        return coordinator_triggered == bool(threshold)

    # Per-agent metrics: count how many agents exceed the threshold
    if metric.startswith("agent_"):
        count = sum(
            1 for agent in agents
            if _compare(_get_agent_metric(agent, metric), operator, threshold)
        )
        return count >= min_count

    logger.warning("Unknown dynamic event metric: %s", metric)
    return False


# ---------------------------------------------------------------------------
# Event Trigger Engine
# ---------------------------------------------------------------------------

class EventTriggerEngine:
    """Unified event engine supporting fixed, dynamic, and external events."""

    def __init__(self, event_plan: Any) -> None:
        # Support both old format (flat list) and new format (dict with fixed/dynamic_rules)
        if isinstance(event_plan, dict):
            self._fixed_events: list[dict] = list(event_plan.get("fixed", []))
            self._dynamic_rules: list[dict] = list(event_plan.get("dynamic_rules", []))
        elif isinstance(event_plan, list):
            self._fixed_events = list(event_plan)
            self._dynamic_rules = []
        else:
            self._fixed_events = []
            self._dynamic_rules = []

        self._cooldowns: dict[str, int] = {}       # rule_id -> last triggered step
        self._once_triggered: set[str] = set()

    # --- Fixed events (original logic) ---

    def events_for_step(self, step: int) -> list[dict]:
        """Return fixed events scheduled for this step."""
        if not self._fixed_events:
            return []

        # Cyclic string mode
        if isinstance(self._fixed_events[0], str):
            event_name = self._fixed_events[step % len(self._fixed_events)]
            return [
                {
                    "step": step,
                    "event": event_name,
                    "type": event_name,
                    "description": f"{event_name} triggered by default cyclic event plan.",
                    "scope": "group",
                }
            ]

        # Step-matched dict mode
        return [event for event in self._fixed_events if int(event.get("step", -1)) == step]

    # --- Dynamic events (new) ---

    def check_dynamic_events(
        self,
        step: int,
        agents: list,
        current_scene_id: str,
        interaction_logs: list[dict] | None = None,
        coordinator_triggered: bool = False,
    ) -> list[dict]:
        """Check dynamic rules against current system state. Returns triggered events."""
        if not self._dynamic_rules:
            return []

        triggered = []
        for rule in self._dynamic_rules:
            rule_id = rule.get("id", "")

            # Cooldown check
            cooldown = int(rule.get("cooldown", 0))
            if cooldown > 0 and step - self._cooldowns.get(rule_id, -999) < cooldown:
                continue

            # Once-only check
            if rule.get("once") and rule_id in self._once_triggered:
                continue

            # Evaluate condition
            condition = rule.get("condition", {})
            if _evaluate_condition(condition, agents, current_scene_id,
                                   interaction_logs or [], coordinator_triggered):
                event = {
                    "event": rule.get("event", rule_id),
                    "type": rule.get("type", "social"),
                    "description": rule.get("description", f"Dynamic event: {rule_id}"),
                    "scope": rule.get("scope", "group"),
                    "step": step,
                    "source": "dynamic",
                }
                triggered.append(event)
                self._cooldowns[rule_id] = step
                self._once_triggered.add(rule_id)
                logger.info("Dynamic event triggered: %s at step %d", rule_id, step)

        return triggered
