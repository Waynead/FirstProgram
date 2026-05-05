def build_mental_logs(step: int, agent, phq9_score: int, phq9_severity: str, cause_refs: list[str]) -> list[dict]:
    return [
        {
            "step": step,
            "agent_id": agent.agent_id,
            "mental_state": agent.mental_state.copy(),
            "phq9_score": phq9_score,
            "phq9_profile": agent.phq9_profile.copy(),
            "phq9_answers": agent.phq9_answers.copy(),
            "phq9_severity": phq9_severity,
            "assessment_checkpoint": getattr(agent.latest_assessment, "checkpoint", ""),
            "assessment_step": getattr(agent.latest_assessment, "step", -1),
            "cause_refs": cause_refs,
        }
    ]
