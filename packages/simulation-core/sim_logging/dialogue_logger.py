def build_dialogue_logs(step: int, scene_id: str, agent, interaction_logs: list[dict]) -> list[dict]:
    rows = []
    for item in interaction_logs:
        if item["source"] == agent.agent_id or item["target"] == agent.agent_id:
            rows.append(
                {
                    "step": step,
                    "scene_id": scene_id,
                    "agent_id": agent.agent_id,
                    "interaction_id": item["id"],
                    "content": item["content"],
                    "mode": item["mode"],
                }
            )
    return rows
