def build_dialogue_logs(step: int, scene_id: str, agent) -> list[dict]:
    return [
        {
            "step": step,
            "scene_id": scene_id,
            "agent_id": agent.agent_id,
            "content": "最近压力有点大，但我还是想试试看。",
        }
    ]
