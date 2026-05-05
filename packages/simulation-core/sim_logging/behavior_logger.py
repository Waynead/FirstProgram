def build_behavior_logs(step: int, scene_id: str, agent, action: str) -> list[dict]:
    return [
        {
            "step": step,
            "scene_id": scene_id,
            "agent_id": agent.agent_id,
            "action": action,
            "goal": agent.decision.goal,
            "plan": agent.decision.current_plan,
            "reasoning": agent.decision.reasoning,
        }
    ]
