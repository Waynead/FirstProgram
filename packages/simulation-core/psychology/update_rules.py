EVENT_IMPACTS = {
    "exam_failure": {"mood_valence": -0.20, "stress": 0.24, "self_esteem": -0.16, "support": -0.02, "energy": -0.10, "anxiety": 0.18, "loneliness": 0.05},
    "friend_comfort": {"mood_valence": 0.18, "stress": -0.14, "self_esteem": 0.12, "support": 0.18, "energy": 0.06, "anxiety": -0.08, "loneliness": -0.11},
    "dorm_conflict": {"mood_valence": -0.16, "stress": 0.20, "self_esteem": -0.10, "support": -0.10, "energy": -0.05, "anxiety": 0.12, "loneliness": 0.14},
    "rumor_spread": {"mood_valence": -0.18, "stress": 0.18, "self_esteem": -0.10, "support": -0.12, "energy": -0.04, "anxiety": 0.12, "loneliness": 0.16},
    "counselor_talk": {"mood_valence": 0.10, "stress": -0.12, "self_esteem": 0.09, "support": 0.10, "energy": 0.04, "anxiety": -0.05, "loneliness": -0.04},
    "group_broadcast": {"mood_valence": 0.06, "stress": -0.06, "self_esteem": 0.02, "support": 0.08, "energy": 0.01, "anxiety": -0.02, "loneliness": -0.05},
    "scene_switch": {"mood_valence": 0.02, "stress": -0.04, "self_esteem": 0.0, "support": 0.0, "energy": 0.0, "anxiety": -0.02, "loneliness": -0.01},
    # Dynamic events (state-triggered)
    "classroom_tension": {"mood_valence": -0.10, "stress": 0.12, "self_esteem": -0.05, "support": -0.04, "energy": -0.06, "anxiety": 0.10, "loneliness": 0.04},
    "social_isolation_alert": {"mood_valence": -0.06, "stress": 0.05, "self_esteem": -0.04, "support": -0.06, "energy": -0.02, "anxiety": 0.04, "loneliness": 0.10},
    "collective_low_mood": {"mood_valence": -0.12, "stress": 0.08, "self_esteem": -0.06, "support": -0.03, "energy": -0.08, "anxiety": 0.06, "loneliness": 0.06},
}


def apply_event_impact(agent, runtime_events: list[dict]) -> None:
    if not runtime_events:
        _apply_background_decay(agent)
        return

    personality = agent.personality or {}
    neuroticism = float(personality.get("neuroticism", 0.5))
    extraversion = float(personality.get("extraversion", 0.5))
    agreeableness = float(personality.get("agreeableness", 0.5))
    conscientiousness = float(personality.get("conscientiousness", 0.5))

    for event in runtime_events:
        # External events with target: skip if this agent is not the target
        event_target = event.get("target")
        if event_target and event_target != agent.agent_id:
            continue

        # Use impact_override if present (external injection), otherwise look up table
        impact = event.get("impact_override") or EVENT_IMPACTS.get(event.get("event", event.get("type", "")), {})
        if not impact:
            continue

        stress_gain = impact.get("stress", 0.0) * (0.8 + neuroticism * 0.7) - agent.psychology.support * 0.08
        mood_shift = impact.get("mood_valence", 0.0) * (0.82 + neuroticism * 0.28)
        esteem_shift = impact.get("self_esteem", 0.0) * (0.78 + (1 - conscientiousness) * 0.3)
        support_shift = impact.get("support", 0.0) + 0.03 * agreeableness
        energy_shift = impact.get("energy", 0.0)
        anxiety_shift = impact.get("anxiety", 0.0) * (0.78 + neuroticism * 0.35)
        loneliness_shift = impact.get("loneliness", 0.0) - 0.04 * extraversion

        agent.update_psychology(
            mood_valence=mood_shift,
            stress=stress_gain,
            self_esteem=esteem_shift,
            support=support_shift,
            energy=energy_shift,
            anxiety=anxiety_shift,
            loneliness=loneliness_shift,
        )

    _apply_background_decay(agent)


def _apply_background_decay(agent) -> None:
    support_buffer = 0.025 if agent.psychology.support >= 0.65 else 0.0

    if agent.psychology.mood_valence < 0.0:
        agent.update_psychology(mood_valence=0.03 + support_buffer)
    elif agent.psychology.mood_valence > 0.25:
        agent.update_psychology(mood_valence=-0.015)

    if agent.psychology.stress > 0.5:
        agent.update_psychology(stress=-0.04 - support_buffer, anxiety=-0.03)
    elif agent.psychology.stress < 0.18:
        agent.update_psychology(stress=0.01)

    if agent.psychology.energy < 0.4:
        agent.update_psychology(energy=0.03)

    if agent.psychology.loneliness > 0.55 and agent.psychology.support > 0.45:
        agent.update_psychology(loneliness=-0.03)
