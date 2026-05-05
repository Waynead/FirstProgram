from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np


@dataclass
class PerceptionState:
    scene_id: str = ""
    time_label: str = ""
    schedule_block: str = ""
    runtime_events: list[dict[str, Any]] = field(default_factory=list)
    visible_agents: list[str] = field(default_factory=list)
    inbox: list[dict[str, Any]] = field(default_factory=list)
    allowed_actions: list[str] = field(default_factory=list)
    expected_actions: list[str] = field(default_factory=list)
    current_goal: str = "maintain_balance"
    observations: list[str] = field(default_factory=list)


@dataclass
class PsychologicalState:
    mood_valence: float = 0.0
    stress: float = 0.3
    self_esteem: float = 0.55
    support: float = 0.45
    energy: float = 0.6
    anxiety: float = 0.35
    loneliness: float = 0.25

    def as_dict(self) -> dict[str, float]:
        return {
            "mood_valence": float(self.mood_valence),
            "stress": float(self.stress),
            "self_esteem": float(self.self_esteem),
            "support": float(self.support),
            "energy": float(self.energy),
            "anxiety": float(self.anxiety),
            "loneliness": float(self.loneliness),
        }


@dataclass
class MemoryState:
    short_term_memory: list[dict[str, Any]] = field(default_factory=list)
    long_term_memory: list[dict[str, Any]] = field(default_factory=list)
    recent_event_memory: list[dict[str, Any]] = field(default_factory=list)
    recent_interaction_memory: list[dict[str, Any]] = field(default_factory=list)
    causal_trace: list[str] = field(default_factory=list)

    def remember(self, item: dict[str, Any], kind: str, persistent: bool = False) -> None:
        self.short_term_memory.append(item)
        self.short_term_memory = self.short_term_memory[-20:]
        if kind == "event":
            self.recent_event_memory.append(item)
            self.recent_event_memory = self.recent_event_memory[-12:]
        if kind == "interaction":
            self.recent_interaction_memory.append(item)
            self.recent_interaction_memory = self.recent_interaction_memory[-12:]
        if persistent:
            self.long_term_memory.append(item)
            self.long_term_memory = self.long_term_memory[-32:]


@dataclass
class DecisionState:
    goal: str = "maintain_balance"
    current_plan: str = "observe"
    selected_action: str = "observe"
    selected_target: str | None = None
    action_probabilities: dict[str, float] = field(default_factory=dict)
    expected_actions: list[str] = field(default_factory=list)
    reasoning: str = ""


@dataclass
class ActionState:
    action_name: str = "observe"
    target_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class PHQ9Assessment:
    step: int = -1
    checkpoint: str = ""
    answers: dict[str, str] = field(default_factory=dict)
    profile: dict[str, int] = field(default_factory=dict)
    score: int = 0
    severity: str = "minimal"


@dataclass
class Agent:
    agent_id: str
    name: str
    grade: int
    major: str
    background_life_events: list[str]
    personality: dict[str, float]
    psychology: PsychologicalState
    social_links: list[str]
    phq9_profile: dict[str, int] = field(default_factory=dict)
    phq9_answers: dict[str, str] = field(default_factory=dict)
    latest_assessment: PHQ9Assessment = field(default_factory=PHQ9Assessment)
    perception: PerceptionState = field(default_factory=PerceptionState)
    memory: MemoryState = field(default_factory=MemoryState)
    decision: DecisionState = field(default_factory=DecisionState)
    action: ActionState = field(default_factory=ActionState)

    @property
    def mental_state(self) -> dict[str, Any]:
        return {
            **self.psychology.as_dict(),
            "phq9_profile": self.phq9_profile.copy(),
            "phq9_answers": self.phq9_answers.copy(),
            "personality": self.personality.copy(),
            "background_life_events": list(self.background_life_events),
        }

    def update_psychology(
        self,
        mood_valence: float = 0.0,
        stress: float = 0.0,
        self_esteem: float = 0.0,
        support: float = 0.0,
        energy: float = 0.0,
        anxiety: float = 0.0,
        loneliness: float = 0.0,
    ) -> None:
        self.psychology.mood_valence = _clamp_signed(self.psychology.mood_valence + mood_valence)
        self.psychology.stress = _clamp_unit(self.psychology.stress + stress)
        self.psychology.self_esteem = _clamp_unit(self.psychology.self_esteem + self_esteem)
        self.psychology.support = _clamp_unit(self.psychology.support + support)
        self.psychology.energy = _clamp_unit(self.psychology.energy + energy)
        self.psychology.anxiety = _clamp_unit(self.psychology.anxiety + anxiety)
        self.psychology.loneliness = _clamp_unit(self.psychology.loneliness + loneliness)

    def run_phq9_assessment(self, step: int, checkpoint: str) -> PHQ9Assessment:
        from psychology.phq9 import compute_phq9_score, compute_phq9_severity, simulate_phq9_questionnaire

        profile, answers = simulate_phq9_questionnaire(
            mental_state=self.psychology.as_dict(),
            personality=self.personality,
            background_life_events=self.background_life_events,
            runtime_events=[event.get("event", event.get("type", "")) for event in self.perception.runtime_events],
            inbox_load=len(self.perception.inbox),
        )
        self.phq9_profile = profile
        self.phq9_answers = answers
        score = compute_phq9_score({"phq9_profile": profile})
        severity = compute_phq9_severity(score)
        self.latest_assessment = PHQ9Assessment(
            step=step,
            checkpoint=checkpoint,
            answers=answers,
            profile=profile,
            score=score,
            severity=severity,
        )
        return self.latest_assessment

    def perceive(
        self,
        scene_id: str,
        time_label: str,
        schedule_block: str,
        visible_agents: list[str],
        runtime_events: list[dict[str, Any]],
        inbox: list[dict[str, Any]],
        allowed_actions: list[str],
        expected_actions: list[str],
        current_goal: str,
    ) -> None:
        self.perception.scene_id = scene_id
        self.perception.time_label = time_label
        self.perception.schedule_block = schedule_block
        self.perception.visible_agents = visible_agents
        self.perception.runtime_events = runtime_events
        self.perception.inbox = inbox
        self.perception.allowed_actions = allowed_actions
        self.perception.expected_actions = expected_actions
        self.perception.current_goal = current_goal
        self.perception.observations = [
            f"time:{time_label}",
            f"scene:{scene_id}",
            f"block:{schedule_block}",
            f"events:{','.join(event.get('event', event.get('type', 'none')) for event in runtime_events) or 'none'}",
            f"visible:{','.join(visible_agents[:4])}",
            f"inbox:{len(inbox)}",
        ]

    def remember_state(self, step: int) -> None:
        state_item = {
            "step": step,
            "scene_id": self.perception.scene_id,
            "time_label": self.perception.time_label,
            "schedule_block": self.perception.schedule_block,
            "psychology": self.psychology.as_dict(),
            "goal": self.perception.current_goal,
        }
        self.memory.remember(state_item, kind="state", persistent=False)
        for event in self.perception.runtime_events:
            self.memory.remember(
                {
                    "step": step,
                    "scene_id": self.perception.scene_id,
                    "event": event.get("event", event.get("type", "")),
                    "description": event.get("description", ""),
                },
                kind="event",
                persistent=event.get("scope") in {"group", "digital"},
            )

    def decide(self, rng: np.random.Generator) -> None:
        action_probabilities = score_actions(self)
        if action_probabilities:
            actions = np.array(list(action_probabilities.keys()))
            probabilities = np.array(list(action_probabilities.values()), dtype=float)
            selected_action = str(rng.choice(actions, p=probabilities))
        else:
            selected_action = "observe"

        self.decision.goal = self.perception.current_goal
        self.decision.current_plan = f"{self.perception.schedule_block}:{selected_action}"
        self.decision.selected_action = selected_action
        self.decision.selected_target = self._select_target(selected_action)
        self.decision.action_probabilities = action_probabilities
        self.decision.expected_actions = list(self.perception.expected_actions)
        self.decision.reasoning = (
            f"time={self.perception.time_label}, scene={self.perception.scene_id}, "
            f"goal={self.decision.goal}, stress={self.psychology.stress:.2f}, "
            f"energy={self.psychology.energy:.2f}, self_esteem={self.psychology.self_esteem:.2f}, "
            f"ext={self.personality.get('extraversion', 0.5):.2f}, neu={self.personality.get('neuroticism', 0.5):.2f}"
        )

    def llm_decide(self, rng: np.random.Generator, visible_agents_info: list[dict] | None = None,
                   coordinator_suggestion: dict | None = None) -> None:
        """Make decision via LLM. Falls back to formula-based decide() on failure."""
        from llm.llm_decision_service import build_decision_prompt, request_agent_decision

        # Collect memory lines
        memory_lines = []
        for item in self.memory.short_term_memory[-5:]:
            content = item.get("content")
            if content:
                memory_lines.append(content)
            event = item.get("event")
            if event:
                memory_lines.append(f"[事件] {event}")
            thought = item.get("internal_thought")
            if thought:
                memory_lines.append(f"[内心] {thought}")

        # Build inbox messages (filter for suggestions and interactions)
        inbox_messages = [
            msg for msg in self.perception.inbox
            if msg.get("topic") in {"interaction", "suggestion", "coordinator_intervention"}
        ]

        prompt = build_decision_prompt(
            agent_id=self.agent_id,
            name=self.name,
            personality=self.personality,
            psychology=self.psychology.as_dict(),
            background_events=self.background_life_events,
            scene_id=self.perception.scene_id,
            time_label=self.perception.time_label,
            allowed_actions=self.perception.allowed_actions,
            visible_agents_info=visible_agents_info or [],
            memory_lines=memory_lines,
            inbox_messages=inbox_messages,
            current_goal=self.perception.current_goal,
            coordinator_suggestion=coordinator_suggestion,
        )

        result = request_agent_decision(prompt)

        if result and result.get("action") in set(self.perception.allowed_actions):
            selected_action = result["action"]
            target = result.get("target")
            reason = result.get("reason", "")
            internal_thought = result.get("internal_thought", "")

            self.decision.goal = self.perception.current_goal
            self.decision.current_plan = f"{self.perception.schedule_block}:{selected_action}"
            self.decision.selected_action = selected_action
            self.decision.selected_target = target
            self.decision.reasoning = reason

            # Store internal thought in memory for future decisions
            if internal_thought:
                self.memory.remember(
                    {"step": -1, "internal_thought": internal_thought, "action": selected_action},
                    kind="interaction",
                    persistent=False,
                )
        else:
            # Fallback to formula-based decision
            self.decide(rng)
            if result is None:
                self.decision.reasoning = f"[LLM fallback] {self.decision.reasoning}"

    def commit_action(self, payload: dict[str, Any] | None = None) -> None:
        self.action = ActionState(
            action_name=self.decision.selected_action,
            target_id=self.decision.selected_target,
            payload=payload or {},
        )

    def _select_target(self, action_name: str) -> str | None:
        if action_name in {"support_reply", "comfort", "private_chat", "group_talk", "send_message", "rumor_reply"}:
            if self.perception.inbox:
                return self.perception.inbox[-1].get("sender")
            if self.social_links:
                return self.social_links[0]
        return None


def score_actions(agent: Agent) -> dict[str, float]:
    allowed_actions = list(agent.perception.allowed_actions)
    if not allowed_actions:
        return {"observe": 1.0}

    traits = agent.personality
    state = agent.psychology
    expected = set(agent.perception.expected_actions)
    event_names = {event.get("event", event.get("type", "")) for event in agent.perception.runtime_events}
    scores: dict[str, float] = {}

    for action in allowed_actions:
        score = 0.25

        if action in expected:
            score += 1.15 + 0.45 * traits.get("conscientiousness", 0.5)

        if action in {"attend_class", "listen", "study", "line_up", "eat"}:
            score += 0.9 * traits.get("conscientiousness", 0.5)
            score += 0.2 * state.self_esteem

        if action in {"ask_question", "group_talk", "sit_chat", "send_message"}:
            score += 0.85 * traits.get("extraversion", 0.5)
            score += 0.35 * state.support

        if action in {"comfort", "support_reply"}:
            score += 0.95 * traits.get("agreeableness", 0.5)
            score += 0.4 * state.support

        if action in {"withdraw", "sit_alone", "lurk"}:
            score += 0.95 * traits.get("neuroticism", 0.5)
            score += 0.9 * state.stress
            score += 0.5 * state.loneliness
            score -= 0.45 * traits.get("extraversion", 0.5)

        if action in {"rest", "relax", "leave"}:
            score += 1.0 * (1 - state.energy) + 0.5 * state.stress

        if action == "exercise":
            score += 0.5 * traits.get("extraversion", 0.5) + 0.45 * state.energy - 0.3 * state.stress

        if action in {"private_chat", "comfort"}:
            score += 0.4 * len(agent.social_links)

        if action == "rumor_reply":
            score += 0.35 * state.stress + (0.25 if "rumor_spread" in event_names else 0.0)
            score -= 0.2 * traits.get("agreeableness", 0.5)

        if action in {"support_reply", "comfort"} and "friend_comfort" in event_names:
            score += 0.45
        if action in {"withdraw", "rest"} and "exam_failure" in event_names:
            score += 0.55
        if action in {"withdraw", "private_chat"} and "dorm_conflict" in event_names:
            score += 0.45

        if action in {"ask_question", "group_talk"} and state.self_esteem < 0.35:
            score -= 0.5
        if action in {"send_message", "support_reply"} and state.support > 0.6:
            score += 0.25

        scores[action] = max(0.01, score)

    values = np.array(list(scores.values()), dtype=float)
    stabilized = values - np.max(values)
    probabilities = np.exp(stabilized)
    probabilities = probabilities / probabilities.sum()
    return {action: float(prob) for action, prob in zip(scores.keys(), probabilities)}


def _clamp_unit(value: float) -> float:
    return float(max(0.0, min(1.0, value)))


def _clamp_signed(value: float) -> float:
    return float(max(-1.0, min(1.0, value)))
