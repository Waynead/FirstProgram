from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from queue import Empty, Queue

import numpy as np
import yaml

from agents.agent import Agent, PsychologicalState
from agents.coordinator import CoordinatorAgent
from events.message_bus import MessageBus
from events.trigger_engine import EventTriggerEngine
from schedules.day_schedule import block_for_step, get_schedule
from sim_logging.behavior_logger import build_behavior_logs
from sim_logging.dialogue_logger import build_dialogue_logs
from sim_logging.mental_logger import build_mental_logs
from psychology.phq9 import compute_phq9_score, compute_phq9_severity
from psychology.update_rules import apply_event_impact
from scenes.layouts import build_agent_pose, build_scene_snapshot
from scenes.scene_manager import SceneManager
from social.interaction_engine_v2 import build_interactions
from social.relation_graph import build_relation_snapshot


NAMES = ["Lin", "Chen", "Yu", "Zhao", "Sun", "Xu", "He", "Tang", "Qian", "Luo", "Wei", "Tang"]
MAJORS = ["AI", "Computer Science", "Software Engineering", "Data Science", "Psychology", "Education"]
BACKGROUND_EVENT_POOL = [
    "family_change",
    "academic_pressure_history",
    "long_term_interpersonal_conflict",
]


class SimulationRuntime:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.config_root = root / "configs"
        self.output_root = root / "data" / "outputs"
        self._inject_queue: Queue[dict] = Queue()

    def inject_event(self, event: dict) -> None:
        """Thread-safe: enqueue an event to be consumed at the next step."""
        self._inject_queue.put(event)

    def run(self, run_id: str, experiment_id: str, steps: int, seed: int, interventions: list[dict] | None = None, injected_events: list[dict] | None = None) -> dict:
        rng = np.random.default_rng(seed)
        experiment = self._load_experiment(experiment_id)
        schedule = get_schedule(experiment.get("day_schedule", "weekday_default"))
        total_steps = min(steps, schedule[-1].end_step + 1) if steps else schedule[-1].end_step + 1

        scene_manager = SceneManager(self.config_root / "scenes")
        event_engine = EventTriggerEngine(experiment.get("runtime_event_plan") or experiment.get("events", []))
        message_bus = MessageBus()
        agents = self._build_agents(experiment.get("agent_count", 8), rng)
        coordinator = CoordinatorAgent(role="class_monitor")
        coordinator_interval = experiment.get("coordinator_interval", 5)
        intervention_map = {item.get("checkpoint_id"): item.get("action", "no_intervention") for item in (interventions or [])}
        triggered_checkpoints: set[str] = set()

        # Pre-load externally injected events (from RunCreateRequest)
        for evt in injected_events or []:
            self._inject_queue.put(evt)

        behavior_logs = []
        dialogue_logs = []
        mental_logs = []
        phq9_assessment_logs = []
        replay_frames = []
        interaction_logs = []
        causal_chain = []
        intervention_logs = []
        checkpoint_logs = []
        scheduler_trace = []

        for step in range(total_steps):
            block = block_for_step(schedule, step)
            scene = scene_manager.scene_for_block(step, block, experiment.get("scene_sequence", []))
            scene_id = scene["id"]
            runtime_events = [self._normalize_runtime_event(event, step, scene_id) for event in event_engine.events_for_step(step)]

            frame_agents = []
            scene_summary = scene_manager.scene_summary(scene)
            scheduler_trace.append(
                {
                    "step": step,
                    "scene_id": scene_id,
                    "time_slot": scene["runtime_context"]["time_slot"],
                    "schedule_block": scene["runtime_context"]["schedule_block"],
                    "runtime_events": runtime_events,
                }
            )
            message_bus.broadcast(
                step=step,
                scene_id=scene_id,
                sender="scheduler",
                topic="scene_phase",
                content=f"enter:{scene_id}:{scene['runtime_context']['time_slot']}",
                payload=scene_summary,
            )

            if block.checkpoint_tag and step == block.start_step and block.checkpoint_tag in experiment.get("assessment_checkpoints", []):
                phq9_assessment_logs.extend(self._run_assessment_batch(step, block.checkpoint_tag, agents))

            # Coordinator intervention (every N steps)
            coordinator_suggestions = {}
            if step % coordinator_interval == 0:
                coordinator.observe(agents)
                intervention = coordinator.decide_intervention(step, scene_id)
                if intervention:
                    target_agent_id = intervention.get("target")
                    if target_agent_id:
                        coordinator_suggestions[target_agent_id] = intervention
                    message_bus.broadcast(
                        step=step, scene_id=scene_id, sender="coordinator",
                        topic="coordinator_intervention",
                        content=intervention.get("reason", ""),
                        payload=intervention,
                    )

            # Dynamic events (state-triggered)
            dynamic_events = event_engine.check_dynamic_events(
                step=step, agents=agents, current_scene_id=scene_id,
                interaction_logs=interaction_logs, coordinator_triggered=bool(coordinator_suggestions),
            )
            runtime_events.extend(self._normalize_runtime_event(e, step, scene_id) for e in dynamic_events)

            # External injection events (from queue)
            while True:
                try:
                    injected = self._inject_queue.get_nowait()
                    injected["step"] = step
                    injected["source"] = "external"
                    runtime_events.append(self._normalize_runtime_event(injected, step, scene_id))
                except Empty:
                    break

            # Update scheduler trace with final runtime_events (including dynamic/injected)
            scheduler_trace[-1]["runtime_events"] = runtime_events

            # Random-order execution: interleaved perceive -> llm_decide -> act
            execution_order = list(rng.permutation(len(agents)))
            for idx in execution_order:
                agent = agents[idx]
                visible_agents = [item.agent_id for item in agents if item.agent_id != agent.agent_id]
                # Build visible agents info for LLM decision prompt
                visible_agents_info = self._build_visible_agents_info(agents, agent)
                inbox = message_bus.consume_for_agent(scene_id, agent.agent_id)
                expected_actions = _expected_actions_for(agent, block, runtime_events)
                agent.perceive(
                    scene_id=scene_id,
                    time_label=block.label,
                    schedule_block=block.block_id,
                    visible_agents=visible_agents,
                    runtime_events=runtime_events,
                    inbox=inbox,
                    allowed_actions=scene.get("allowed_actions", []),
                    expected_actions=expected_actions,
                    current_goal=block.default_goal,
                )
                agent.remember_state(step)
                # Use LLM-driven decision (falls back to formula on failure)
                agent.llm_decide(
                    rng,
                    visible_agents_info=visible_agents_info,
                    coordinator_suggestion=coordinator_suggestions.get(agent.agent_id),
                )
                agent.commit_action()
                # Broadcast this agent's action so later agents can perceive it
                action = scene_manager.select_action(scene, agent)
                message_bus.broadcast(
                    step=step, scene_id=scene_id, sender=agent.agent_id,
                    topic="action", content=f"{agent.agent_id} performs {action}",
                    payload={"reasoning": agent.decision.reasoning, "goal": agent.decision.goal},
                )

            step_interactions, step_causal_chain, step_interventions = build_interactions(
                step=step,
                scene_id=scene_id,
                agents=agents,
                runtime_events=runtime_events,
                message_bus=message_bus,
            )
            interaction_logs.extend(step_interactions)
            causal_chain.extend(step_causal_chain)
            intervention_logs.extend(step_interventions)

            for agent in agents:
                apply_event_impact(agent, runtime_events)
                action = scene_manager.select_action(scene, agent)
                behavior_logs.extend(build_behavior_logs(step, scene_id, agent, action))
                dialogue_logs.extend(build_dialogue_logs(step, scene_id, agent, step_interactions))
                phq9_score = agent.latest_assessment.score if agent.latest_assessment.step >= 0 else compute_phq9_score(agent.mental_state)
                phq9_severity = agent.latest_assessment.severity if agent.latest_assessment.step >= 0 else compute_phq9_severity(phq9_score)
                mental_logs.extend(
                    build_mental_logs(
                        step,
                        agent,
                        phq9_score,
                        phq9_severity,
                        cause_refs=_find_cause_refs(causal_chain, step, agent.agent_id),
                    )
                )
                frame_agents.append(build_agent_pose(scene, agent, action, len(frame_agents), step))

            step_checkpoint_logs, intervention_events = self._evaluate_checkpoints(
                step=step,
                scene_id=scene_id,
                block=block,
                experiment=experiment,
                agents=agents,
                triggered_checkpoints=triggered_checkpoints,
                intervention_map=intervention_map,
            )
            checkpoint_logs.extend(step_checkpoint_logs)
            if intervention_events:
                intervention_logs.extend(intervention_events)
                for event in intervention_events:
                    for agent in agents:
                        apply_event_impact(agent, [event])
                phq9_assessment_logs.extend(self._run_assessment_batch(step, "checkpoint_intervention", agents))

            replay_frames.append(
                {
                    "step": step,
                    "time_label": block.label,
                    "event": runtime_events[0]["event"] if runtime_events else None,
                    "schedule_block": block.block_id,
                    "checkpoint": step_checkpoint_logs[0] if step_checkpoint_logs else None,
                    "scene": build_scene_snapshot(scene),
                    "scene_context": scene["runtime_context"],
                    "agents": frame_agents,
                    "highlights": step_interactions[:3],
                    "messages": message_bus.snapshot(scene_id),
                }
            )
            message_bus.clear_scene(scene_id)

        relation_snapshot = build_relation_snapshot(agents)
        result = {
            "run_id": run_id,
            "experiment_id": experiment_id,
            "steps": total_steps,
            "seed": seed,
            "generated_at": datetime.now().isoformat(),
            "summary": {
                "experiment_id": experiment_id,
                "steps": total_steps,
                "seed": seed,
                "agentCount": len(agents),
                "behaviorCount": len(behavior_logs),
                "dialogueCount": len(dialogue_logs),
                "mentalCount": len(mental_logs),
                "interactionCount": len(interaction_logs),
                "assessmentCount": len(phq9_assessment_logs),
                "checkpointCount": len(checkpoint_logs),
                "sceneSequence": experiment.get("scene_sequence", []),
                "events": _extract_event_names(experiment.get("runtime_event_plan", [])),
            },
            "behavior_logs": behavior_logs,
            "dialogue_logs": dialogue_logs,
            "mental_logs": mental_logs,
            "phq9_assessment_logs": phq9_assessment_logs,
            "interaction_logs": interaction_logs,
            "causal_chain": causal_chain,
            "intervention_logs": intervention_logs,
            "checkpoint_logs": checkpoint_logs,
            "relation_snapshot": relation_snapshot,
            "scheduler_trace": scheduler_trace,
            "replay_frames": replay_frames,
        }
        self._persist_result(result)
        return result

    def _load_experiment(self, experiment_id: str) -> dict:
        path = self.config_root / "experiments" / f"{experiment_id}.yaml"
        with path.open("r", encoding="utf-8") as handle:
            return yaml.safe_load(handle) or {}

    def _build_agents(self, count: int, rng: np.random.Generator) -> list[Agent]:
        traits = np.clip(rng.normal(loc=0.5, scale=0.15, size=(count, 5)), 0.0, 1.0)
        agents: list[Agent] = []
        for index in range(count):
            openness, conscientiousness, extraversion, agreeableness, neuroticism = traits[index]
            background_life_events = _sample_background_events(rng)
            background_penalty = 0.05 * len(background_life_events)
            base_stress = np.clip(0.22 + neuroticism * 0.24 + background_penalty, 0.0, 1.0)
            base_support = np.clip(0.40 + extraversion * 0.16 + agreeableness * 0.10 - background_penalty * 0.4, 0.0, 1.0)
            base_self_esteem = np.clip(0.56 + conscientiousness * 0.10 - neuroticism * 0.18 - background_penalty * 0.3, 0.0, 1.0)
            base_mood = float(np.clip(0.12 + (0.5 - neuroticism) * 0.55 - background_penalty * 0.5, -1.0, 1.0))
            base_energy = np.clip(0.55 + conscientiousness * 0.10 - base_stress * 0.15, 0.0, 1.0)
            base_anxiety = np.clip(base_stress * 0.82 + neuroticism * 0.14, 0.0, 1.0)
            base_loneliness = np.clip(0.42 - base_support * 0.45 + (0.5 - extraversion) * 0.20 + background_penalty * 0.2, 0.0, 1.0)

            psychology = PsychologicalState(
                mood_valence=base_mood,
                stress=float(base_stress),
                self_esteem=float(base_self_esteem),
                support=float(base_support),
                energy=float(base_energy),
                anxiety=float(base_anxiety),
                loneliness=float(base_loneliness),
            )
            personality = {
                "openness": float(openness),
                "conscientiousness": float(conscientiousness),
                "extraversion": float(extraversion),
                "agreeableness": float(agreeableness),
                "neuroticism": float(neuroticism),
            }
            social_links = [f"student-{((index + 1) % count) + 1:02d}", f"student-{((index + 2) % count) + 1:02d}"]
            agent = Agent(
                agent_id=f"student-{index + 1:02d}",
                name=NAMES[index % len(NAMES)],
                grade=int(1 + index % 4),
                major=MAJORS[index % len(MAJORS)],
                background_life_events=background_life_events,
                personality=personality,
                psychology=psychology,
                social_links=social_links,
            )
            agent.run_phq9_assessment(step=0, checkpoint="bootstrap")
            agents.append(agent)
        return agents

    @staticmethod
    def _build_visible_agents_info(all_agents: list[Agent], current_agent: Agent) -> list[dict]:
        """Build visible agents info for LLM decision prompt."""
        info = []
        for agent in all_agents:
            if agent.agent_id == current_agent.agent_id:
                continue
            # Describe how this agent appears to the current agent
            ps = agent.psychology
            if ps.stress > 0.7:
                appearance = "看起来压力很大"
            elif ps.mood_valence < -0.3:
                appearance = "看起来情绪低落"
            elif ps.energy < 0.3:
                appearance = "看起来很疲惫"
            elif ps.mood_valence > 0.2:
                appearance = "看起来心情不错"
            elif ps.loneliness > 0.6:
                appearance = "看起来有些孤单"
            else:
                appearance = "状态正常"
            info.append({
                "agent_id": agent.agent_id,
                "name": agent.name,
                "appearance": appearance,
            })
        return info

    def _normalize_runtime_event(self, event: dict, step: int, scene_id: str) -> dict:
        event_name = event.get("event") or event.get("type") or "runtime_event"
        return {
            "id": event.get("id", f"runtime-{step}-{event_name}"),
            "event": event_name,
            "type": event.get("type", event_name),
            "step": step,
            "scene_id": scene_id,
            "description": event.get("description", "Runtime event triggered."),
            "scope": event.get("scope", "group"),
        }

    def _run_assessment_batch(self, step: int, checkpoint_tag: str, agents: list[Agent]) -> list[dict]:
        rows = []
        for agent in agents:
            assessment = agent.run_phq9_assessment(step=step, checkpoint=checkpoint_tag)
            rows.append(
                {
                    "step": step,
                    "checkpoint": checkpoint_tag,
                    "agent_id": agent.agent_id,
                    "answers": assessment.answers.copy(),
                    "profile": assessment.profile.copy(),
                    "score": assessment.score,
                    "severity": assessment.severity,
                }
            )
        return rows

    def _evaluate_checkpoints(
        self,
        step: int,
        scene_id: str,
        block,
        experiment: dict,
        agents: list[Agent],
        triggered_checkpoints: set[str],
        intervention_map: dict[str, str],
    ) -> tuple[list[dict], list[dict]]:
        checkpoint_logs: list[dict] = []
        intervention_logs: list[dict] = []

        for rule in experiment.get("checkpoint_rules", []):
            checkpoint_id = f"cp-{rule.get('type', 'generic')}-{rule.get('event', rule.get('metric', rule.get('step', step)))}-{step}"
            if checkpoint_id in triggered_checkpoints:
                continue

            triggered = False
            if rule.get("type") == "schedule_boundary":
                triggered = int(rule.get("step", -1)) == step
            elif rule.get("type") == "event":
                triggered = int(rule.get("step", step)) == step
            elif rule.get("type") == "threshold":
                threshold = float(rule.get("threshold", 999))
                max_score = max(agent.latest_assessment.score for agent in agents)
                triggered = max_score >= threshold

            if not triggered:
                continue

            triggered_checkpoints.add(checkpoint_id)
            selected_action = intervention_map.get(checkpoint_id, "no_intervention")
            checkpoint_logs.append(
                {
                    "id": checkpoint_id,
                    "step": step,
                    "scene_id": scene_id,
                    "schedule_block": block.block_id,
                    "reason": rule.get("reason", "Checkpoint triggered"),
                    "available_interventions": rule.get("interventions", ["no_intervention"]),
                    "selected_intervention": selected_action,
                }
            )

            intervention_event = _intervention_to_event(selected_action, step, scene_id)
            if intervention_event:
                intervention_logs.append(intervention_event)

        return checkpoint_logs, intervention_logs

    def _persist_result(self, result: dict) -> None:
        output_dir = self.output_root / result["run_id"]
        output_dir.mkdir(parents=True, exist_ok=True)

        with (output_dir / "summary.json").open("w", encoding="utf-8") as handle:
            json.dump({**result["summary"], "generated_at": result["generated_at"]}, handle, ensure_ascii=False, indent=2)

        for name in (
            "behavior_logs",
            "dialogue_logs",
            "mental_logs",
            "phq9_assessment_logs",
            "interaction_logs",
            "causal_chain",
            "intervention_logs",
            "checkpoint_logs",
            "relation_snapshot",
            "scheduler_trace",
            "replay_frames",
        ):
            with (output_dir / f"{name}.json").open("w", encoding="utf-8") as handle:
                json.dump(result[name], handle, ensure_ascii=False, indent=2)


def _extract_event_names(event_plan) -> list[str]:
    """Extract event names from either list or dict format of runtime_event_plan."""
    if isinstance(event_plan, dict):
        names = []
        for item in event_plan.get("fixed", []):
            if isinstance(item, dict):
                names.append(item.get("event", item.get("type", "event")))
        for item in event_plan.get("dynamic_rules", []):
            if isinstance(item, dict):
                names.append(item.get("event", item.get("id", "event")))
        return names
    if isinstance(event_plan, list):
        return [e.get("event", e.get("type", "event")) if isinstance(e, dict) else str(e) for e in event_plan]
    return []


def _sample_background_events(rng: np.random.Generator) -> list[str]:
    count = int(rng.integers(0, 3))
    if count == 0:
        return []
    return [str(item) for item in rng.choice(BACKGROUND_EVENT_POOL, size=count, replace=False)]


def _expected_actions_for(agent: Agent, block, runtime_events: list[dict]) -> list[str]:
    scene_id = block.scene_id
    state = agent.psychology
    traits = agent.personality
    event_names = {event.get("event", "") for event in runtime_events}

    if scene_id == "classroom":
        actions = ["attend_class", "listen"]
        if traits.get("extraversion", 0.5) > 0.58 and state.self_esteem > 0.45:
            actions.append("ask_question")
        if state.stress > 0.72:
            actions.append("withdraw")
        return actions

    if scene_id == "cafeteria":
        actions = ["line_up", "eat"]
        if traits.get("extraversion", 0.5) > 0.52:
            actions.append("sit_chat")
        return actions

    if scene_id == "courtyard":
        actions = ["walk"]
        if state.energy > 0.58:
            actions.append("exercise")
        if state.stress > 0.62:
            actions.append("sit_alone")
        else:
            actions.append("group_talk")
        return actions

    if scene_id == "class_group":
        actions = ["read_message", "lurk"]
        if "rumor_spread" in event_names:
            actions.append("rumor_reply")
        if "friend_comfort" in event_names or state.support > 0.6:
            actions.append("support_reply")
        if traits.get("extraversion", 0.5) > 0.52:
            actions.append("send_message")
        return actions

    if scene_id == "dormitory":
        actions = ["rest", "study"]
        if state.stress > 0.7:
            actions.append("withdraw")
        if state.support > 0.52:
            actions.append("comfort")
        if traits.get("extraversion", 0.5) > 0.48:
            actions.append("private_chat")
        if "dorm_conflict" in event_names:
            actions.append("conflict")
        return actions

    return list(block.allowed_actions)


def _intervention_to_event(action: str, step: int, scene_id: str) -> dict | None:
    if action == "no_intervention":
        return None
    mapping = {
        "friend_support": ("friend_comfort", "Peer support was manually inserted at the checkpoint."),
        "counselor_talk": ("counselor_talk", "A counselor intervention was inserted at the checkpoint."),
        "group_broadcast": ("group_broadcast", "A positive group broadcast was inserted at the checkpoint."),
        "scene_switch": ("scene_switch", "A calming scene-switch intervention was inserted at the checkpoint."),
    }
    event_name, description = mapping.get(action, (action, "Manual checkpoint intervention inserted."))
    return {
        "id": f"intervention-{step}-{event_name}",
        "step": step,
        "scene_id": scene_id,
        "event": event_name,
        "mode": "checkpoint_intervention",
        "description": description,
    }


def _find_cause_refs(causal_chain: list[dict], step: int, agent_id: str) -> list[str]:
    refs = []
    effect_ref = f"state-{step}-{agent_id}"
    for item in causal_chain:
        if item["effect_ref"] == effect_ref:
            refs.extend(item["cause_refs"])
            refs.append(item["interaction_id"])
    return refs
