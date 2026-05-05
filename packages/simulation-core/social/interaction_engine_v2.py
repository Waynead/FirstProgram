from __future__ import annotations

from llm.dialogue_service import DialogueContext, generate_dialogue_result


EVENT_IMPACT_MAP = {
    "exam_failure": {"mood_valence": -0.08, "stress": 0.10, "support": -0.02, "mode": "pressure"},
    "dorm_conflict": {"mood_valence": -0.12, "stress": 0.12, "support": -0.08, "mode": "pressure"},
    "friend_comfort": {"mood_valence": 0.10, "stress": -0.08, "support": 0.12, "mode": "support"},
    "rumor_spread": {"mood_valence": -0.12, "stress": 0.11, "support": -0.08, "mode": "rumor"},
    "group_broadcast": {"mood_valence": 0.05, "stress": -0.03, "support": 0.05, "mode": "support"},
    "counselor_talk": {"mood_valence": 0.06, "stress": -0.06, "support": 0.06, "mode": "support"},
}

ACTION_TARGETING = {
    "comfort": {"count": 1, "prefer_social": True},
    "support_reply": {"count": 2, "prefer_social": True},
    "private_chat": {"count": 1, "prefer_social": True},
    "group_talk": {"count": 2, "prefer_social": True},
    "send_message": {"count": 2, "prefer_social": False},
    "rumor_reply": {"count": 3, "prefer_social": False},
    "conflict": {"count": 1, "prefer_social": True},
    "withdraw": {"count": 0, "prefer_social": False},
    "rest": {"count": 0, "prefer_social": False},
    "study": {"count": 0, "prefer_social": False},
    "observe": {"count": 1, "prefer_social": False},
    "listen": {"count": 1, "prefer_social": False},
    "ask_question": {"count": 1, "prefer_social": False},
}


def build_interactions(
    step: int,
    scene_id: str,
    agents: list,
    runtime_events: list[dict],
    message_bus,
) -> tuple[list[dict], list[dict], list[dict]]:
    interaction_logs: list[dict] = []
    causal_chain: list[dict] = []
    intervention_logs: list[dict] = []

    current_event = runtime_events[0] if runtime_events else None
    if current_event:
        intervention_logs.append(
            {
                "id": current_event["id"],
                "step": step,
                "scene_id": scene_id,
                "event": current_event["event"],
                "mode": EVENT_IMPACT_MAP.get(current_event["event"], {}).get("mode", "external"),
                "description": current_event["description"],
            }
        )

    for index, source in enumerate(agents):
        recipients = _resolve_targets(agents, source, index, current_event)
        if not recipients:
            continue

        for offset, target in enumerate(recipients):
            deltas = compute_interaction_delta(source, target, current_event)
            target.update_psychology(
                mood_valence=deltas["mood_valence"],
                stress=deltas["stress"],
                self_esteem=deltas["self_esteem"],
                support=deltas["support"],
                energy=deltas["energy"],
                anxiety=deltas["anxiety"],
                loneliness=deltas["loneliness"],
            )

            dialogue_result = build_dialogue_content(
                scene_id=scene_id,
                source=source,
                target=target,
                mode=deltas["mode"],
                current_event=current_event,
                relationship_hint=deltas["relationship_hint"],
            )
            interaction_id = f"interaction-{step}-{index}-{offset}"
            content = dialogue_result.reply

            interaction_logs.append(
                {
                    "id": interaction_id,
                    "step": step,
                    "scene_id": scene_id,
                    "source": source.agent_id,
                    "target": target.agent_id,
                    "event": current_event["event"] if current_event else None,
                    "mode": deltas["mode"],
                    "content": content,
                    "observable_behavior": source.action.action_name,
                    "provider": dialogue_result.provider,
                    "model": dialogue_result.model,
                    "generation_mode": dialogue_result.mode,
                    "used_fallback": dialogue_result.used_fallback,
                    "cache_hit": dialogue_result.cache_hit,
                    "elapsed_ms": dialogue_result.elapsed_ms,
                    "prompt_digest": dialogue_result.prompt_digest,
                    "impact": {
                        "mood": round(deltas["mood_valence"] * 10),
                        "stress": round(deltas["stress"] * 10),
                        "support": round(deltas["support"] * 10),
                        "spread": round(deltas["spread_strength"] * 10),
                        "self_esteem": round(deltas["self_esteem"] * 10),
                    },
                }
            )

            source.memory.remember(
                {
                    "step": step,
                    "target": target.agent_id,
                    "content": content,
                    "mode": deltas["mode"],
                    "action": source.action.action_name,
                },
                kind="interaction",
                persistent=deltas["mode"] in {"pressure", "support", "rumor"},
            )
            target.memory.remember(
                {
                    "step": step,
                    "source": source.agent_id,
                    "content": content,
                    "mode": deltas["mode"],
                    "action": source.action.action_name,
                },
                kind="interaction",
                persistent=deltas["mode"] in {"pressure", "support", "rumor"},
            )

            message_bus.publish_direct(
                step=step,
                scene_id=scene_id,
                sender=source.agent_id,
                target=target.agent_id,
                topic="interaction",
                content=content,
                payload={"interaction_id": interaction_id, "mode": deltas["mode"], "spread_strength": deltas["spread_strength"]},
            )
            message_bus.broadcast(
                step=step,
                scene_id=scene_id,
                sender=source.agent_id,
                topic="scene_observation",
                content=f"{source.agent_id}->{target.agent_id}:{deltas['mode']}",
                payload={"interaction_id": interaction_id, "primary_action": source.action.action_name},
            )

            cause_refs = [f"state-{step}-{source.agent_id}"]
            if current_event:
                cause_refs.insert(0, current_event["id"])
            causal_chain.append(
                {
                    "id": f"cause-{step}-{index}-{offset}",
                    "step": step,
                    "scene_id": scene_id,
                    "cause_refs": cause_refs,
                    "interaction_id": interaction_id,
                    "effect_ref": f"state-{step}-{target.agent_id}",
                    "explanation": (
                        f"{source.agent_id} used {source.action.action_name} toward {target.agent_id}; "
                        f"mode={deltas['mode']}, trust={deltas['trust']}, adaptation={deltas['adaptation_factor']}."
                    ),
                }
            )

    return interaction_logs, causal_chain, intervention_logs


def compute_interaction_delta(source, target, current_event: dict | None) -> dict:
    source_state = source.psychology
    target_state = target.psychology
    base_mode = infer_interaction_mode(source, current_event)
    pair_counts = _recent_pair_mode_count(target, source.agent_id, base_mode)
    trust = _trust_score(source, target)

    if base_mode == "support":
        adaptation_factor = max(0.52, 1 - 0.17 * pair_counts)
    elif base_mode == "rumor":
        adaptation_factor = min(1.95, 1 + 0.15 * pair_counts + target_state.loneliness * 0.5)
    elif base_mode == "pressure":
        adaptation_factor = min(1.85, 1 + 0.12 * pair_counts + target_state.stress * 0.45)
    else:
        adaptation_factor = max(0.7, 1 - 0.08 * pair_counts + trust * 0.12)

    if base_mode == "support":
        mood_valence = 0.08 + 0.05 * trust
        stress = -0.06 - 0.03 * trust
        self_esteem = 0.05 + 0.03 * trust
        support = 0.08 + 0.05 * trust
        energy = 0.03
        anxiety = -0.04 - 0.02 * trust
        loneliness = -0.05 - 0.03 * trust
    elif base_mode == "pressure":
        mood_valence = -0.06 - 0.04 * (1 - trust)
        stress = 0.08 + 0.05 * (1 - trust)
        self_esteem = -0.04 - 0.03 * (1 - trust)
        support = -0.01 - 0.02 * (1 - trust)
        energy = -0.03
        anxiety = 0.06 + 0.04 * (1 - trust)
        loneliness = 0.03 + 0.03 * (1 - trust)
    elif base_mode == "rumor":
        mood_valence = -0.08 - 0.05 * (1 - trust)
        stress = 0.08 + 0.03 * (1 - trust)
        self_esteem = -0.05
        support = -0.05 - 0.03 * (1 - trust)
        energy = -0.02
        anxiety = 0.06 + 0.03 * (1 - trust)
        loneliness = 0.05 + 0.04 * (1 - trust)
    else:
        mood_valence = 0.03
        stress = -0.01
        self_esteem = 0.02
        support = 0.03
        energy = 0.01
        anxiety = -0.01
        loneliness = -0.01

    if current_event:
        event_delta = EVENT_IMPACT_MAP.get(current_event["event"], {})
        mood_valence += event_delta.get("mood_valence", 0.0) * 0.35
        stress += event_delta.get("stress", 0.0) * 0.35
        support += event_delta.get("support", 0.0) * 0.35

    return {
        "mood_valence": _cap_signed(mood_valence * adaptation_factor),
        "stress": _cap_unit(stress * adaptation_factor),
        "self_esteem": _cap_unit(self_esteem * adaptation_factor),
        "support": _cap_unit(support * adaptation_factor),
        "energy": _cap_unit(energy),
        "anxiety": _cap_unit(anxiety * adaptation_factor),
        "loneliness": _cap_unit(loneliness * adaptation_factor),
        "mode": base_mode,
        "trust": round(trust, 2),
        "adaptation_factor": round(adaptation_factor, 2),
        "spread_strength": round(max(0.05, adaptation_factor * (0.4 + trust * 0.4)), 2),
        "relationship_hint": _relationship_hint(source, target, trust),
    }


def build_dialogue_content(scene_id: str, source, target, mode: str, current_event: dict | None, relationship_hint: str):
    memory_lines = []
    for item in source.memory.short_term_memory[-3:] + source.memory.recent_event_memory[-2:]:
        content = item.get("content")
        if content:
            memory_lines.append(f"speaker_memory:{content}")
    for item in target.memory.short_term_memory[-3:] + target.memory.long_term_memory[-2:]:
        content = item.get("content")
        if content:
            memory_lines.append(f"listener_memory:{content}")
    memory_lines.extend(
        [
            f"goal:{source.decision.goal}",
            f"plan:{source.decision.current_plan}",
            f"speaker_recent_action:{source.action.action_name}",
            f"listener_recent_action:{target.action.action_name}",
            f"speaker_trait:ext={source.personality.get('extraversion', 0.5):.2f},agr={source.personality.get('agreeableness', 0.5):.2f},neu={source.personality.get('neuroticism', 0.5):.2f}",
            f"listener_trait:ext={target.personality.get('extraversion', 0.5):.2f},agr={target.personality.get('agreeableness', 0.5):.2f},neu={target.personality.get('neuroticism', 0.5):.2f}",
        ]
    )
    user_message = (
        f"{source.agent_id} is speaking to {target.agent_id} in {scene_id}. "
        f"The intended interaction is {mode}. "
        f"The speaker just chose action {source.action.action_name}. "
        f"The current goal is {source.decision.goal or 'keep the interaction going'}. "
    )
    if current_event:
        user_message += f"Runtime event: {current_event['event']}. Detail: {current_event['description']}. "
    user_message += (
        f"Relationship hint: {relationship_hint}. "
        "Reply like a real student in this moment, not like a counselor."
    )
    return generate_dialogue_result(
        DialogueContext(
            scene_id=scene_id,
            source_id=source.agent_id,
            target_id=target.agent_id,
            mode=mode,
            event=current_event["event"] if current_event else None,
            user_message=user_message,
            source_state=source.mental_state,
            target_state=target.mental_state,
            memory=memory_lines,
            source_goal=source.decision.goal,
            source_plan=source.decision.current_plan,
            relationship_hint=relationship_hint,
            batch_label="batch",
        ),
        allow_remote=True,
    )


def infer_interaction_mode(source, current_event: dict | None) -> str:
    if current_event:
        return EVENT_IMPACT_MAP.get(current_event["event"], {}).get("mode", "peer_sync")
    action_name = source.action.action_name
    if action_name in {"comfort", "support_reply"}:
        return "support"
    if action_name in {"conflict", "withdraw", "rest", "sit_alone"}:
        return "pressure"
    if action_name in {"send_message", "rumor_reply"} and source.psychology.stress > 0.6:
        return "rumor"
    return "peer_sync"


def _resolve_targets(agents: list, source, index: int, current_event: dict | None) -> list:
    config = ACTION_TARGETING.get(source.action.action_name, {"count": 1, "prefer_social": False})
    count = config["count"]
    if count <= 0:
        if current_event and current_event["event"] in {"rumor_spread", "group_broadcast"}:
            count = 2
        else:
            return []

    candidates = [candidate for candidate in agents if candidate.agent_id != source.agent_id]
    candidates.sort(key=lambda candidate: _target_rank(source, candidate, config["prefer_social"], current_event))

    explicit_target = source.action.target_id or source.decision.selected_target
    ordered_targets = []
    if explicit_target:
        match = next((candidate for candidate in candidates if candidate.agent_id == explicit_target), None)
        if match:
            ordered_targets.append(match)
            candidates = [candidate for candidate in candidates if candidate.agent_id != explicit_target]

    ordered_targets.extend(candidates[: max(0, count - len(ordered_targets))])

    if not ordered_targets and candidates:
        ordered_targets.append(candidates[index % len(candidates)])
    return ordered_targets


def _target_rank(source, candidate, prefer_social: bool, current_event: dict | None) -> float:
    rank = 1.0
    if prefer_social and candidate.agent_id in source.social_links:
        rank -= 0.55
    if candidate.agent_id in source.perception.visible_agents:
        rank -= 0.1
    rank -= candidate.psychology.support * 0.08
    rank -= candidate.psychology.stress * 0.05
    if current_event and current_event["event"] in {"rumor_spread", "group_broadcast"}:
        rank -= 0.08 * len(candidate.social_links)
    return rank


def _recent_pair_mode_count(target, source_id: str, mode: str) -> int:
    count = 0
    for item in target.memory.recent_interaction_memory[-10:]:
        same_source = item.get("source") == source_id or item.get("target") == source_id
        if same_source and item.get("mode") == mode:
            count += 1
    return count


def _trust_score(source, target) -> float:
    trust = 0.28
    if target.agent_id in source.social_links or source.agent_id in target.social_links:
        trust += 0.24
    trust += min(0.18, _recent_pair_mode_count(target, source.agent_id, "support") * 0.05)
    trust += source.personality.get("agreeableness", 0.5) * 0.08
    trust -= source.personality.get("neuroticism", 0.5) * 0.03
    return min(0.95, max(0.1, trust))


def _relationship_hint(source, target, trust: float) -> str:
    if target.agent_id in source.social_links:
        return f"{target.agent_id} is a familiar peer of {source.agent_id}, trust={trust:.2f}"
    return f"{source.agent_id} and {target.agent_id} are ordinary peers in the same scene, trust={trust:.2f}"


def _cap_unit(value: float) -> float:
    return max(-0.2, min(0.2, value))


def _cap_signed(value: float) -> float:
    return max(-0.25, min(0.25, value))
