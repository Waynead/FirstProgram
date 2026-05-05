from llm.dialogue_service import DialogueContext, generate_dialogue


EVENT_IMPACT_MAP = {
    "exam": {"mood": -1, "stress": 2, "support": 0, "mode": "pressure"},
    "rumor": {"mood": -2, "stress": 2, "support": -1, "mode": "rumor"},
    "peer_support": {"mood": 2, "stress": -1, "support": 2, "mode": "support"},
}


def build_interactions(
    step: int,
    scene_id: str,
    agents: list,
    active_events: list[str],
    message_bus,
) -> tuple[list[dict], list[dict], list[dict]]:
    interaction_logs: list[dict] = []
    causal_chain: list[dict] = []
    intervention_logs: list[dict] = []

    current_event = active_events[0] if active_events else None
    if current_event:
        intervention_logs.append(
            {
                "id": f"intervention-{step}",
                "step": step,
                "scene_id": scene_id,
                "event": current_event,
                "mode": EVENT_IMPACT_MAP.get(current_event, {}).get("mode", "external"),
                "description": describe_event(current_event),
            }
        )

    for index, source in enumerate(agents):
        target = agents[(index + 1) % len(agents)]
        deltas = compute_interaction_delta(source, target, current_event)
        target.update_psychology(
            mood=deltas["mood"],
            stress=deltas["stress"],
            support=deltas["support"],
        )

        interaction_id = f"interaction-{step}-{index}"
        content = build_dialogue_content(
            scene_id=scene_id,
            source=source,
            target=target,
            mode=deltas["mode"],
            current_event=current_event,
        )
        interaction_logs.append(
            {
                "id": interaction_id,
                "step": step,
                "scene_id": scene_id,
                "source": source.agent_id,
                "target": target.agent_id,
                "event": current_event,
                "mode": deltas["mode"],
                "content": content,
                "observable_behavior": "talk" if scene_id != "class_group" else "send_message",
                "impact": {
                    "mood": deltas["mood"],
                    "stress": deltas["stress"],
                    "support": deltas["support"],
                    "spread": deltas["spread"],
                },
            }
        )

        message_bus.publish_direct(
            step=step,
            scene_id=scene_id,
            sender=source.agent_id,
            target=target.agent_id,
            topic="interaction",
            content=content,
            payload={"interaction_id": interaction_id, "mode": deltas["mode"]},
        )
        message_bus.broadcast(
            step=step,
            scene_id=scene_id,
            sender=source.agent_id,
            topic="scene_observation",
            content=f"{source.agent_id} -> {target.agent_id}: {deltas['mode']}",
            payload={"interaction_id": interaction_id},
        )

        cause_refs = []
        if current_event:
            cause_refs.append(f"intervention-{step}")
        cause_refs.append(f"state-{step}-{source.agent_id}")

        explanation = (
            f"{source.agent_id} 的状态与 {current_event or '场景互动'} "
            f"共同影响了 {target.agent_id}。"
        )
        causal_chain.append(
            {
                "id": f"cause-{step}-{index}",
                "step": step,
                "scene_id": scene_id,
                "cause_refs": cause_refs,
                "interaction_id": interaction_id,
                "effect_ref": f"state-{step}-{target.agent_id}",
                "explanation": explanation,
            }
        )
        target.memory.causal_trace.append(explanation)
        target.memory.causal_trace = target.memory.causal_trace[-12:]

    return interaction_logs, causal_chain, intervention_logs


def compute_interaction_delta(source, target, current_event: str | None) -> dict:
    source_state = source.mental_state
    target_state = target.mental_state
    mood_gap = source_state.get("mood", 0) - target_state.get("mood", 0)
    stress_gap = source_state.get("stress", 0) - target_state.get("stress", 0)
    support_gap = source_state.get("support", 0) - target_state.get("support", 0)

    spread = max(-2, min(2, round(mood_gap / 3)))
    mood_delta = spread
    stress_delta = max(-2, min(2, round(stress_gap / 4)))
    support_delta = max(-2, min(2, round(support_gap / 4)))
    mode = "peer_sync"

    if current_event:
        event_delta = EVENT_IMPACT_MAP.get(current_event, {})
        mood_delta += event_delta.get("mood", 0)
        stress_delta += event_delta.get("stress", 0)
        support_delta += event_delta.get("support", 0)
        mode = event_delta.get("mode", mode)

    if source_state.get("support", 0) >= 5:
        support_delta += 1
        mood_delta += 1
        mode = "support"
    elif source_state.get("stress", 0) >= 7:
        stress_delta += 1
        mood_delta -= 1
        mode = "pressure"

    if target_state.get("support", 0) <= 1:
        mood_delta -= 1

    return {
        "mood": max(-4, min(4, mood_delta)),
        "stress": max(-4, min(4, stress_delta)),
        "support": max(-4, min(4, support_delta)),
        "spread": spread,
        "mode": mode,
    }


def build_dialogue_content(scene_id: str, source, target, mode: str, current_event: str | None) -> str:
    return generate_dialogue(
        DialogueContext(
            scene_id=scene_id,
            source_id=source.agent_id,
            target_id=target.agent_id,
            mode=mode,
            event=current_event,
            source_state=source.mental_state,
            target_state=target.mental_state,
        )
    )


def describe_event(event_name: str) -> str:
    if event_name == "exam":
        return "考试事件介入，整体压力水平上升。"
    if event_name == "rumor":
        return "谣言事件介入，负面情绪扩散风险上升。"
    if event_name == "peer_support":
        return "支持性事件介入，群体支持感增强。"
    return "外部事件介入。"
