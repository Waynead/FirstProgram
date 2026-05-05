def build_mental_logs(step: int, agent, phq9_score: int) -> list[dict]:
    return [
        {
            "step": step,
            "agent_id": agent.agent_id,
            "mental_state": agent.mental_state.copy(),
            "phq9_score": phq9_score,
        }
    ]
