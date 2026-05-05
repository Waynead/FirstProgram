from __future__ import annotations

from pathlib import Path

import yaml


class SceneManager:
    def __init__(self, directory: Path) -> None:
        self.scenes = {}
        for path in directory.glob("*.yaml"):
            with path.open("r", encoding="utf-8") as handle:
                payload = yaml.safe_load(handle) or {}
            self.scenes[payload["id"]] = payload

    def scene_for_block(self, step: int, block, scene_sequence: list[str] | None = None) -> dict:
        scene_id = block.scene_id
        scene = dict(self.scenes[scene_id])
        allowed_actions = self.allowed_actions_for(scene_id, block.allowed_actions)
        scene["runtime_context"] = {
            "step": step,
            "time_slot": block.label,
            "schedule_block": block.block_id,
            "default_goal": block.default_goal,
            "checkpoint_tag": block.checkpoint_tag,
            "scene_sequence": scene_sequence or [],
        }
        scene["allowed_actions"] = allowed_actions
        return scene

    def allowed_actions_for(self, scene_id: str, requested_actions: list[str]) -> list[str]:
        scene = self.scenes[scene_id]
        whitelist = set(scene.get("allowed_actions", []))
        return [action for action in requested_actions if action in whitelist]

    def select_action(self, scene: dict, agent) -> str:
        allowed_actions = scene.get("allowed_actions", [])
        if agent.action.action_name in allowed_actions:
            return agent.action.action_name
        if not allowed_actions:
            return "observe"
        if agent.psychology.stress >= 0.72 and "withdraw" in allowed_actions:
            return "withdraw"
        if agent.psychology.energy <= 0.28 and "rest" in allowed_actions:
            return "rest"
        return allowed_actions[0]

    def scene_summary(self, scene: dict) -> dict:
        return {
            "id": scene["id"],
            "name": scene.get("name", scene["id"]),
            "category": scene.get("category", "physical"),
            "allowed_actions": scene.get("allowed_actions", []),
            "zones": [zone.get("id") for zone in scene.get("zones", [])],
            "schedule_block": scene.get("runtime_context", {}).get("schedule_block", ""),
            "time_slot": scene.get("runtime_context", {}).get("time_slot", ""),
            "checkpoint_tag": scene.get("runtime_context", {}).get("checkpoint_tag"),
        }
