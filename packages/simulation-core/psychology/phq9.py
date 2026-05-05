from __future__ import annotations

from typing import Any

import numpy as np


PHQ9_ITEMS = [
    "interest_loss",
    "depressed_mood",
    "sleep_problem",
    "fatigue",
    "appetite_change",
    "low_self_worth",
    "concentration_issue",
    "psychomotor_change",
    "self_harm_risk",
]

PHQ9_OPTIONS = {0: "A", 1: "B", 2: "C", 3: "D"}
PHQ9_OPTION_SCORES = {"A": 0, "B": 1, "C": 2, "D": 3}

PHQ9_LABELS = {
    "interest_loss": "Interest loss",
    "depressed_mood": "Depressed mood",
    "sleep_problem": "Sleep problem",
    "fatigue": "Fatigue",
    "appetite_change": "Appetite change",
    "low_self_worth": "Low self-worth",
    "concentration_issue": "Concentration issue",
    "psychomotor_change": "Psychomotor change",
    "self_harm_risk": "Self-harm risk",
}


def simulate_phq9_questionnaire(
    mental_state: dict[str, Any],
    personality: dict[str, float],
    background_life_events: list[str],
    runtime_events: list[str],
    inbox_load: int = 0,
) -> tuple[dict[str, int], dict[str, str]]:
    event_load = _event_load(background_life_events, runtime_events)
    logits = {
        "interest_loss": 0.7 * (1 - _unit_from_mood(mental_state["mood_valence"])) + 0.35 * mental_state["loneliness"],
        "depressed_mood": 0.8 * (1 - _unit_from_mood(mental_state["mood_valence"])) + 0.4 * personality.get("neuroticism", 0.5),
        "sleep_problem": 0.75 * mental_state["stress"] + 0.35 * mental_state["anxiety"] + 0.2 * event_load,
        "fatigue": 0.65 * (1 - mental_state["energy"]) + 0.35 * mental_state["stress"],
        "appetite_change": 0.45 * mental_state["stress"] + 0.35 * mental_state["anxiety"] + 0.15 * event_load,
        "low_self_worth": 0.8 * (1 - mental_state["self_esteem"]) + 0.25 * personality.get("neuroticism", 0.5),
        "concentration_issue": 0.65 * mental_state["stress"] + 0.4 * (1 - mental_state["energy"]) + 0.1 * inbox_load,
        "psychomotor_change": 0.55 * mental_state["anxiety"] + 0.35 * mental_state["stress"],
        "self_harm_risk": (
            0.75 * (1 - mental_state["self_esteem"])
            + 0.55 * (1 - _unit_from_mood(mental_state["mood_valence"]))
            + 0.35 * mental_state["loneliness"]
            + 0.2 * event_load
            - 0.25 * mental_state["support"]
        ),
    }
    profile: dict[str, int] = {}
    answers: dict[str, str] = {}
    for item, raw_logit in logits.items():
        score = score_from_latent(raw_logit)
        profile[item] = score
        answers[item] = PHQ9_OPTIONS[score]
    return profile, answers


def score_from_latent(latent: float) -> int:
    if latent < 0.28:
        return 0
    if latent < 0.5:
        return 1
    if latent < 0.72:
        return 2
    return 3


def compute_phq9_score(data: dict[str, Any]) -> int:
    profile = extract_phq9_profile(data)
    return int(sum(profile.values()))


def compute_phq9_severity(score: int) -> str:
    if score <= 4:
        return "minimal"
    if score <= 9:
        return "mild"
    if score <= 14:
        return "moderate"
    if score <= 19:
        return "moderately_severe"
    return "severe"


def extract_phq9_profile(data: dict[str, Any]) -> dict[str, int]:
    nested = data.get("phq9_profile")
    if isinstance(nested, dict):
        return {key: max(0, min(3, int(nested.get(key, 0)))) for key in PHQ9_ITEMS}
    profile, _ = simulate_phq9_questionnaire(
        mental_state=data,
        personality=data.get("personality", {}),
        background_life_events=data.get("background_life_events", []),
        runtime_events=data.get("runtime_events", []),
        inbox_load=int(data.get("inbox_load", 0)),
    )
    return profile


def phq9_breakdown(profile: dict[str, int]) -> list[dict[str, int | str]]:
    return [{"key": key, "label": PHQ9_LABELS[key], "score": profile.get(key, 0)} for key in PHQ9_ITEMS]


def _unit_from_mood(value: float) -> float:
    return float(np.clip((value + 1.0) / 2.0, 0.0, 1.0))


def _event_load(background_life_events: list[str], runtime_events: list[str]) -> float:
    background_weight = min(1.0, len(background_life_events) * 0.12)
    runtime_weight = min(1.0, len(runtime_events) * 0.2)
    return float(np.clip(background_weight + runtime_weight, 0.0, 1.3))
