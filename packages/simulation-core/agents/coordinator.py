"""Coordinator agent (班长) - observes the class and suggests interventions.

The coordinator has information优势 (can see all agents' psychological states)
but only suggests, never forces. Student agents can choose to follow or ignore.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from llm.llm_decision_service import (
    build_coordinator_prompt,
    request_coordinator_decision,
)

logger = logging.getLogger(__name__)


@dataclass
class CoordinatorAgent:
    role: str = "class_monitor"  # "class_monitor" or "counselor"
    memory: list[dict[str, Any]] = field(default_factory=list)
    memory_lines: list[str] = field(default_factory=list)
    _all_agents_info: list[dict[str, Any]] = field(default_factory=list)
    _recent_interactions: list[dict] = field(default_factory=list)

    def observe(self, agents: list) -> None:
        """Collect current state of all agents."""
        self._all_agents_info = []
        for agent in agents:
            self._all_agents_info.append({
                "agent_id": agent.agent_id,
                "name": agent.name,
                "psychology": agent.psychology.as_dict(),
                "personality": agent.personality,
                "social_links": agent.social_links,
            })
        # Collect recent interactions from agents' memories
        self._recent_interactions = []
        for agent in agents:
            for item in agent.memory.recent_interaction_memory[-3:]:
                if item.get("content"):
                    self._recent_interactions.append({
                        "source": item.get("source", "?"),
                        "target": item.get("target", "?"),
                        "mode": item.get("mode", "?"),
                        "content": item.get("content", ""),
                    })

    def decide_intervention(self, step: int, scene_id: str) -> dict[str, Any] | None:
        """Decide whether to intervene. Returns intervention dict or None."""
        if not self._all_agents_info:
            return None

        # Quick check: are there any high-risk agents?
        high_risk = [
            info for info in self._all_agents_info
            if info["psychology"]["stress"] > 0.7
            or info["psychology"]["loneliness"] > 0.65
            or info["psychology"]["self_esteem"] < 0.35
        ]

        # If no high-risk agents, skip LLM call to save API cost
        if not high_risk:
            return None

        prompt = build_coordinator_prompt(
            all_agents_info=self._all_agents_info,
            step=step,
            scene_id=scene_id,
            recent_interactions=self._recent_interactions,
            coordinator_memory=self.memory_lines,
        )

        result = request_coordinator_decision(prompt)
        if result is None:
            return None

        should_intervene = result.get("should_intervene", False)
        if not should_intervene:
            return None

        # Validate the intervention
        intervention_type = result.get("intervention_type", "none")
        if intervention_type == "none":
            return None

        source = result.get("source")
        target = result.get("target")
        reason = result.get("reason", "")

        # Validate that source and target exist
        agent_ids = {info["agent_id"] for info in self._all_agents_info}
        if source and source not in agent_ids:
            logger.warning("Coordinator suggested source %s which doesn't exist", source)
            source = None
        if target and target not in agent_ids:
            logger.warning("Coordinator suggested target %s which doesn't exist", target)
            target = None

        intervention = {
            "type": intervention_type,
            "source": source,
            "target": target,
            "reason": reason,
            "broadcast_message": result.get("broadcast_message"),
            "step": step,
            "scene_id": scene_id,
        }

        # Remember this intervention
        self.memory.append(intervention)
        self.memory = self.memory[-10:]
        self.memory_lines.append(f"Step {step}: {intervention_type} - {reason}")
        self.memory_lines = self.memory_lines[-10:]

        logger.info("Coordinator intervention at step %d: %s -> %s (%s)",
                     step, source, target, intervention_type)

        return intervention
