"""LLM-driven agent decision, multi-turn dialogue, and interaction impact evaluation.

Reuses the HTTP transport and config loading from dialogue_service.
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any
from urllib import error, request

from llm.dialogue_service import is_remote_available, load_dialogue_config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Generic raw LLM call (returns plain string, not DialogueResult)
# ---------------------------------------------------------------------------

def call_llm_json(system_prompt: str, user_prompt: str, *, max_tokens: int = 512, temperature: float = 0.7) -> dict | None:
    """Call the LLM and parse the response as JSON. Returns None on failure."""
    raw = call_llm_raw(system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature)
    if raw is None:
        return None
    # Try to extract JSON from the response (handle surrounding text and code blocks)
    text = raw.strip()

    # Strategy 1: Find the outermost { ... } block
    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        try:
            return json.loads(text[first_brace:last_brace + 1])
        except json.JSONDecodeError:
            pass

    # Strategy 2: Handle markdown code fences
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        inner = "\n".join(lines).strip()
        first_brace = inner.find("{")
        last_brace = inner.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            try:
                return json.loads(inner[first_brace:last_brace + 1])
            except json.JSONDecodeError:
                pass

    logger.warning("Failed to parse LLM response as JSON: %.200s", text)
    return None


def call_llm_raw(system_prompt: str, user_prompt: str, *, max_tokens: int = 512, temperature: float = 0.7) -> str | None:
    """Call the LLM and return raw text. Returns None on failure."""
    config = load_dialogue_config()
    if not is_remote_available(config, "batch"):
        logger.warning("LLM not available for decision call")
        return None

    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data = json.dumps(payload).encode("utf-8")
    req = request.Request(
        url=f"{config['base_url']}/chat/completions",
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config['api_key']}",
        },
        method="POST",
    )
    try:
        with request.urlopen(req, timeout=config["timeout"]) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        msg = body["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        reasoning = (msg.get("reasoning_content") or "").strip()
        if not content and reasoning:
            content = reasoning
        if not content:
            logger.warning("LLM returned empty content for decision/dialogue call")
            return None
        return content
    except error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        logger.error("LLM HTTP %s: %.300s", exc.code, error_body)
        return None
    except (error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
        logger.error("LLM call failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Agent decision
# ---------------------------------------------------------------------------

_DECISION_SYSTEM_PROMPT = (
    "你是一个中国大学生校园心理模拟中的智能体。你需要根据给定的情境做出行动决策。\n"
    "只返回 JSON，不要输出其他内容。JSON 格式：\n"
    '{"action": "行动名", "target": "目标ID或null", "reason": "决策理由（简短）", "internal_thought": "内心独白"}\n'
    "行动名必须从 allowed_actions 中选择。如果不需要与人互动，target 设为 null。\n"
    "internal_thought 是你的角色此刻的真实内心想法，它会被存入记忆影响后续行为。"
)


def build_decision_prompt(
    agent_id: str,
    name: str,
    personality: dict[str, float],
    psychology: dict[str, float],
    background_events: list[str],
    scene_id: str,
    time_label: str,
    allowed_actions: list[str],
    visible_agents_info: list[dict[str, str]],
    memory_lines: list[str],
    inbox_messages: list[dict[str, Any]],
    current_goal: str,
    coordinator_suggestion: dict[str, Any] | None = None,
) -> str:
    parts = [
        f"【你是谁】",
        f"ID: {agent_id}，名字: {name}",
        f"人格: 外向={personality.get('extraversion', 0.5):.2f}, 宜人={personality.get('agreeableness', 0.5):.2f}, "
        f"神经质={personality.get('neuroticism', 0.5):.2f}, 尽责={personality.get('conscientiousness', 0.5):.2f}",
        f"背景: {', '.join(background_events) if background_events else '无特殊背景'}",
        "",
        f"【当前心理状态】",
        f"情绪={psychology.get('mood_valence', 0):.2f}, 压力={psychology.get('stress', 0.3):.2f}, "
        f"自尊={psychology.get('self_esteem', 0.5):.2f}, 支持感={psychology.get('support', 0.45):.2f}",
        f"精力={psychology.get('energy', 0.6):.2f}, 焦虑={psychology.get('anxiety', 0.35):.2f}, "
        f"孤独感={psychology.get('loneliness', 0.25):.2f}",
        "",
        f"【场景】{scene_id}，时间: {time_label}",
        f"目标: {current_goal}",
        "",
        f"【可选行动】{json.dumps(allowed_actions, ensure_ascii=False)}",
    ]

    if visible_agents_info:
        parts.append("")
        parts.append("【在场的人】")
        for info in visible_agents_info:
            parts.append(f"  - {info['name']} ({info['agent_id']}): {info.get('appearance', '状态正常')}")

    if memory_lines:
        parts.append("")
        parts.append("【近期记忆】")
        for line in memory_lines[-5:]:
            parts.append(f"  - {line}")

    if inbox_messages:
        parts.append("")
        parts.append("【收到的消息】")
        for msg in inbox_messages[-3:]:
            sender = msg.get("sender", "?")
            content = msg.get("content", "")
            parts.append(f"  - {sender}: {content}")

    if coordinator_suggestion:
        parts.append("")
        parts.append(f"【班长/辅导员建议】{coordinator_suggestion.get('content', '')}")
        parts.append("你可以选择听从或忽略这个建议。")

    parts.append("")
    parts.append("请以 JSON 格式返回你的决策。")
    return "\n".join(parts)


def request_agent_decision(prompt: str) -> dict | None:
    """Call LLM to get an agent's decision. Returns dict with action/target/reason/internal_thought or None."""
    result = call_llm_json(_DECISION_SYSTEM_PROMPT, prompt, max_tokens=256, temperature=0.8)
    if result is None:
        return None
    # Validate
    if "action" not in result:
        logger.warning("Decision JSON missing 'action' field: %s", result)
        return None
    return result


# ---------------------------------------------------------------------------
# Multi-turn dialogue
# ---------------------------------------------------------------------------

_DIALOGUE_SYSTEM_PROMPT = (
    "你正在扮演中国大学校园模拟中的一个学生角色。\n"
    "请用自然的口语化中文回复，不要解释规则，不要提自己是AI。\n"
    "回复要像真实大学生之间的对话，简短自然。"
)


def build_dialogue_turn_prompt(
    speaker_id: str,
    speaker_name: str,
    speaker_personality: dict[str, float],
    speaker_psychology: dict[str, float],
    listener_id: str,
    listener_name: str,
    scene_id: str,
    mode: str,
    conversation_history: list[dict[str, str]],
    trigger_description: str,
) -> str:
    parts = [
        f"你是 {speaker_name} ({speaker_id})。",
        f"人格: 外向={speaker_personality.get('extraversion', 0.5):.2f}, "
        f"宜人={speaker_personality.get('agreeableness', 0.5):.2f}",
        f"当前状态: 压力={speaker_psychology.get('stress', 0.3):.2f}, "
        f"情绪={speaker_psychology.get('mood_valence', 0):.2f}",
        "",
        f"你在 {scene_id}，正在和 {listener_name} ({listener_id}) 对话。",
        f"互动类型: {mode}",
        f"触发原因: {trigger_description}",
    ]

    if conversation_history:
        parts.append("")
        parts.append("【对话记录】")
        for turn in conversation_history:
            parts.append(f"  {turn['speaker']}: {turn['content']}")

    parts.append("")
    parts.append("请用一句口语化中文回复（10-40字）。只输出对话内容，不要输出其他。")
    return "\n".join(parts)


def request_dialogue_turn(prompt: str) -> str | None:
    """Generate one turn of dialogue. Returns the text or None."""
    return call_llm_raw(_DIALOGUE_SYSTEM_PROMPT, prompt, max_tokens=128, temperature=0.9)


# ---------------------------------------------------------------------------
# Interaction impact evaluation
# ---------------------------------------------------------------------------

_EVALUATION_SYSTEM_PROMPT = (
    "你是一个校园心理模拟的影响评估器。\n"
    "根据对话内容和双方状态，评估这次对话对双方心理状态的影响。\n"
    "只返回 JSON，格式：\n"
    '{"impact_on_speaker": {"stress": 0.0, "mood_valence": 0.0, "self_esteem": 0.0, "support": 0.0, "anxiety": 0.0, "loneliness": 0.0},\n'
    ' "impact_on_listener": {"stress": 0.0, "mood_valence": 0.0, "self_esteem": 0.0, "support": 0.0, "anxiety": 0.0, "loneliness": 0.0},\n'
    ' "relationship_change": 0.0,\n'
    ' "summary": "一句话总结这次交互"}\n'
    "数值范围 [-0.15, 0.15]。正值表示改善，负值表示恶化。"
)


def build_evaluation_prompt(
    conversation: list[dict[str, str]],
    speaker_id: str,
    speaker_psychology: dict[str, float],
    speaker_personality: dict[str, float],
    listener_id: str,
    listener_psychology: dict[str, float],
    listener_personality: dict[str, float],
    mode: str,
) -> str:
    conv_text = "\n".join(f"  {t['speaker']}: {t['content']}" for t in conversation)
    return (
        f"【对话内容】\n{conv_text}\n\n"
        f"【说话者 {speaker_id}】\n"
        f"  心理: 压力={speaker_psychology.get('stress', 0.3):.2f}, "
        f"情绪={speaker_psychology.get('mood_valence', 0):.2f}, "
        f"支持感={speaker_psychology.get('support', 0.45):.2f}\n"
        f"  人格: 外向={speaker_personality.get('extraversion', 0.5):.2f}, "
        f"宜人={speaker_personality.get('agreeableness', 0.5):.2f}\n\n"
        f"【听者 {listener_id}】\n"
        f"  心理: 压力={listener_psychology.get('stress', 0.3):.2f}, "
        f"情绪={listener_psychology.get('mood_valence', 0):.2f}, "
        f"支持感={listener_psychology.get('support', 0.45):.2f}\n"
        f"  人格: 外向={listener_personality.get('extraversion', 0.5):.2f}, "
        f"宜人={listener_personality.get('agreeableness', 0.5):.2f}\n\n"
        f"互动类型: {mode}\n\n"
        f"请评估这次对话对双方心理状态的影响。"
    )


def request_interaction_evaluation(prompt: str) -> dict | None:
    """Evaluate interaction impact via LLM. Returns dict with impact dicts or None."""
    result = call_llm_json(_EVALUATION_SYSTEM_PROMPT, prompt, max_tokens=256, temperature=0.5)
    if result is None:
        return None
    if "impact_on_speaker" not in result or "impact_on_listener" not in result:
        logger.warning("Evaluation JSON missing impact fields: %s", result)
        return None
    return result


# ---------------------------------------------------------------------------
# Coordinator decision
# ---------------------------------------------------------------------------

_COORDINATOR_SYSTEM_PROMPT = (
    "你是大学班级的班长。你需要观察全班同学的状态，决定是否需要干预。\n"
    "只返回 JSON，格式：\n"
    '{"should_intervene": true/false, "intervention_type": "pair_care/group_activity/notify_counselor/none",\n'
    ' "source": "建议谁去行动的agent_id", "target": "被关注的agent_id",\n'
    ' "reason": "简短的干预理由", "broadcast_message": "给全班的广播消息或null"}\n'
    "如果不需要干预，should_intervene 设为 false。"
)


def build_coordinator_prompt(
    all_agents_info: list[dict[str, Any]],
    step: int,
    scene_id: str,
    recent_interactions: list[dict],
    coordinator_memory: list[str],
) -> str:
    parts = [
        f"【当前步骤】{step}，场景: {scene_id}",
        "",
        "【全班状态】",
    ]
    for info in all_agents_info:
        ps = info["psychology"]
        risk_flags = []
        if ps["stress"] > 0.7:
            risk_flags.append("高压力")
        if ps["loneliness"] > 0.65:
            risk_flags.append("高孤独")
        if ps["self_esteem"] < 0.35:
            risk_flags.append("低自尊")
        if ps["anxiety"] > 0.65:
            risk_flags.append("高焦虑")
        risk_str = f" ⚠️[{', '.join(risk_flags)}]" if risk_flags else ""
        parts.append(
            f"  {info['name']} ({info['agent_id']}): "
            f"压力={ps['stress']:.2f}, 情绪={ps['mood_valence']:.2f}, "
            f"支持={ps['support']:.2f}, 孤独={ps['loneliness']:.2f}{risk_str}"
        )

    if recent_interactions:
        parts.append("")
        parts.append("【近期互动】")
        for item in recent_interactions[-5:]:
            parts.append(f"  {item.get('source')} -> {item.get('target')}: {item.get('mode')} - {item.get('content', '')[:40]}")

    if coordinator_memory:
        parts.append("")
        parts.append("【班长记忆】")
        for line in coordinator_memory[-3:]:
            parts.append(f"  - {line}")

    parts.append("")
    parts.append("请决定是否需要干预以及如何干预。")
    return "\n".join(parts)


def request_coordinator_decision(prompt: str) -> dict | None:
    """Get coordinator's intervention decision. Returns dict or None (no intervention needed)."""
    result = call_llm_json(_COORDINATOR_SYSTEM_PROMPT, prompt, max_tokens=256, temperature=0.6)
    if result is None:
        return None
    return result
