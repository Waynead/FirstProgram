from __future__ import annotations

import hashlib
import json
import os
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import logging
from urllib import error, request

logger = logging.getLogger(__name__)

_CACHE_LIMIT = 160
_REPLY_CACHE: OrderedDict[str, "DialogueResult"] = OrderedDict()
ROOT = Path(__file__).resolve().parents[3]
LLM_CONFIG_FILE = ROOT / "configs" / "llm" / "providers.json"


@dataclass
class DialogueContext:
    scene_id: str
    source_id: str
    target_id: str
    mode: str
    event: str | None = None
    user_message: str | None = None
    source_state: dict[str, Any] | None = None
    target_state: dict[str, Any] | None = None
    memory: list[str] | None = None
    source_goal: str | None = None
    source_plan: str | None = None
    relationship_hint: str | None = None
    batch_label: str = "interactive"


@dataclass
class DialogueResult:
    reply: str
    provider: str
    model: str
    mode: str
    used_fallback: bool
    cache_hit: bool
    elapsed_ms: int
    prompt_digest: str


def generate_dialogue(context: DialogueContext, allow_remote: bool = True) -> str:
    return generate_dialogue_result(context, allow_remote=allow_remote).reply


def generate_dialogue_result(context: DialogueContext, allow_remote: bool = True) -> DialogueResult:
    config = load_dialogue_config()
    mode = resolve_generation_mode(context)
    system_prompt = build_system_prompt(mode)
    user_prompt = build_prompt(context, mode)
    prompt_digest = hashlib.sha1(
        f"{config['model']}|{system_prompt}|{user_prompt}".encode("utf-8")
    ).hexdigest()
    cache_key = build_cache_key(config["model"], mode, context, prompt_digest)
    cached = cache_get(cache_key)
    if cached:
        return DialogueResult(
            reply=cached.reply,
            provider=cached.provider,
            model=cached.model,
            mode=cached.mode,
            used_fallback=cached.used_fallback,
            cache_hit=True,
            elapsed_ms=0,
            prompt_digest=cached.prompt_digest,
        )

    started = time.perf_counter()
    if allow_remote and is_remote_available(config, mode):
        remote = call_remote_llm(config, system_prompt, user_prompt, mode, prompt_digest)
        if remote:
            remote.elapsed_ms = int((time.perf_counter() - started) * 1000)
            cache_set(cache_key, remote)
            return remote
        logger.warning("Remote LLM call returned None, using fallback (model=%s, mode=%s)", config["model"], mode)
    else:
        logger.warning("Remote LLM not available (allow_remote=%s, enabled=%s, model=%s, mode=%s)",
                        allow_remote, config.get("enabled"), config.get("model"), mode)

    fallback = generate_fallback_reply(context, mode, prompt_digest)
    fallback.elapsed_ms = int((time.perf_counter() - started) * 1000)
    cache_set(cache_key, fallback)
    return fallback


def load_dialogue_config() -> dict[str, Any]:
    frontend_profile = load_active_provider_profile()
    api_key = frontend_profile.get("api_key", "").strip() if frontend_profile else ""
    base_url = frontend_profile.get("base_url", "").strip() if frontend_profile else ""
    model = frontend_profile.get("model", "").strip() if frontend_profile else ""
    batch_enabled = bool(frontend_profile.get("batch_enabled", True)) if frontend_profile else True
    interactive_enabled = bool(frontend_profile.get("interactive_enabled", True)) if frontend_profile else True

    if not api_key:
        api_key = os.getenv("CAMPUS_LLM_API_KEY", "").strip() or os.getenv("DASHSCOPE_API_KEY", "").strip()
    if not base_url:
        base_url = (
            os.getenv("CAMPUS_LLM_BASE_URL", "").strip()
            or os.getenv("DASHSCOPE_BASE_URL", "").strip()
            or "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
    if not model:
        model = os.getenv("CAMPUS_LLM_MODEL", "").strip() or os.getenv("DASHSCOPE_MODEL", "").strip() or "qwen-plus"
    if not frontend_profile:
        batch_enabled = os.getenv("CAMPUS_LLM_BATCH_ENABLED", "1").strip().lower() not in {"0", "false", "no"}
        interactive_enabled = os.getenv("CAMPUS_LLM_INTERACTIVE_ENABLED", "1").strip().lower() not in {"0", "false", "no"}

    return {
        "enabled": bool(api_key),
        "api_key": api_key,
        "base_url": base_url.rstrip("/"),
        "model": model,
        "timeout": float(os.getenv("CAMPUS_LLM_TIMEOUT", "20")),
        "max_tokens_interactive": int(os.getenv("CAMPUS_LLM_MAX_TOKENS_INTERACTIVE", "4096")),
        "max_tokens_batch": int(os.getenv("CAMPUS_LLM_MAX_TOKENS_BATCH", "10000")),
        "temperature_interactive": float(os.getenv("CAMPUS_LLM_TEMPERATURE_INTERACTIVE", "0.9")),
        "temperature_batch": float(os.getenv("CAMPUS_LLM_TEMPERATURE_BATCH", "0.78")),
        "batch_enabled": batch_enabled,
        "interactive_enabled": interactive_enabled,
        "provider_source": "frontend_profile" if frontend_profile else "environment",
        "provider_id": frontend_profile.get("id") if frontend_profile else None,
    }


def resolve_generation_mode(context: DialogueContext) -> str:
    return "batch" if context.batch_label == "batch" else "interactive"


def is_remote_available(config: dict[str, Any], mode: str) -> bool:
    if not config["enabled"]:
        return False
    if mode == "batch" and not config["batch_enabled"]:
        return False
    if mode == "interactive" and not config.get("interactive_enabled", True):
        return False
    return True


def build_system_prompt(mode: str) -> str:
    base = (
        "You are roleplaying a normal Chinese college student in a campus psychological simulation. "
        "Reply in natural colloquial Chinese only. "
        "Do not explain rules, do not mention being an AI, and do not sound like a counselor or therapist. "
        "Do not produce caring stock phrases like a support bot. "
        "The reply should sound like real student-to-student talk under pressure, rumor spread, awkwardness, restraint, or avoidance. "
        "Keep the language grounded in everyday campus life."
    )
    if mode == "interactive":
        return (
            base
            + " This is realtime interaction mode, so you may reply in one or two short sentences, "
            + "but still keep it concise and in-character."
        )
    return (
        base
        + " This is batch experiment mode, so respond with one concise line, "
        + "short, believable, and varied across different characters."
    )


def build_prompt(context: DialogueContext, mode: str) -> str:
    source_state = context.source_state or {}
    target_state = context.target_state or {}
    return "\n".join(
        [
            "[ROLE CARD]",
            build_role_card("Speaker", context.source_id, source_state),
            build_role_card("Listener", context.target_id, target_state),
            "",
            "[SCENE]",
            build_scene_card(context.scene_id, context.event),
            "",
            "[GOAL AND RELATION]",
            f"Speaker goal: {context.source_goal or 'keep the interaction going naturally'}",
            f"Speaker plan: {context.source_plan or context.mode}",
            f"Interaction mode: {context.mode}",
            f"Relationship hint: {context.relationship_hint or 'ordinary classmates in the same scene'}",
            "",
            "[RECENT MEMORY]",
            build_memory_block(context.memory or [], mode),
            "",
            "[CURRENT INPUT]",
            context.user_message or "A short peer interaction was triggered by the simulation.",
            "",
            "[OUTPUT RULE]",
            build_output_rule(mode),
        ]
    )


def build_role_card(role_name: str, agent_id: str, state: dict[str, Any]) -> str:
    personality = state.get("personality") or {}
    background_events = state.get("background_life_events") or []
    psychology_summary = describe_psychology(state)
    style_summary = describe_speaking_style(personality, state)
    persona_summary = describe_personality(personality)
    background_summary = describe_background(background_events)
    return (
        f"{role_name}: {agent_id}\n"
        f"- Background: {background_summary}\n"
        f"- Personality: {persona_summary}\n"
        f"- Current state: {psychology_summary}\n"
        f"- Speaking style: {style_summary}"
    )


def build_scene_card(scene_id: str, event: str | None) -> str:
    scene_text = {
        "classroom": "Classroom scene. Keep the voice low, restrained, and brief like a between-class exchange.",
        "dormitory": "Dormitory scene. More private and direct, easier to show real emotion.",
        "cafeteria": "Cafeteria scene. Casual, fragmented, offhand student talk.",
        "courtyard": "Outdoor scene. Slightly more relaxed than indoors, but still normal campus conversation.",
        "class_group": "Class group chat scene. Message-like, shorter, easier to follow the crowd or misread tone.",
    }.get(scene_id, f"Scene: {scene_id}.")
    if not event:
        return scene_text
    event_text = {
        "exam_failure": "The background involves academic frustration, so the atmosphere is tighter and more pressed.",
        "friend_comfort": "The background involves peer comfort, but keep it natural and not overly warm or therapeutic.",
        "dorm_conflict": "The background involves dorm conflict, so defensiveness and awkwardness are more likely.",
        "rumor_spread": "The background involves rumor spread, so uncertainty, follow-the-crowd reactions, and emotional bias are likely.",
        "group_broadcast": "The background involves a group-facing broadcast, so the tone is more public-facing.",
        "counselor_talk": "The background involves counselor talk, so students may be more guarded and less fully open.",
    }.get(event, f"Current event: {event}.")
    return f"{scene_text}\n{event_text}"


def build_memory_block(memory: list[str], mode: str) -> str:
    cleaned = [str(item).strip() for item in memory if str(item).strip()]
    if not cleaned:
        return "No especially relevant recent memory."
    limit = 4 if mode == "interactive" else 3
    return " | ".join(line[:80] for line in cleaned[-limit:])


def build_output_rule(mode: str) -> str:
    if mode == "interactive":
        return (
            "Reply in colloquial Chinese only. Keep it within one or two short sentences, "
            "roughly 10 to 40 Chinese characters total."
        )
    return (
        "Reply in colloquial Chinese only. Keep it to one short line, "
        "roughly 8 to 28 Chinese characters total."
    )


def call_remote_llm(
    config: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
    mode: str,
    prompt_digest: str,
) -> DialogueResult | None:
    payload = {
        "model": config["model"],
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": config["temperature_interactive"] if mode == "interactive" else config["temperature_batch"],
        "max_tokens": config["max_tokens_interactive"] if mode == "interactive" else config["max_tokens_batch"],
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
    started = time.perf_counter()
    try:
        with request.urlopen(req, timeout=config["timeout"]) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        msg = body["choices"][0]["message"]
        content = (msg.get("content") or "").strip()
        reasoning = (msg.get("reasoning_content") or "").strip()
        if not content and reasoning:
            logger.info(
                "Model %s returned empty content but has reasoning_content (%d chars), using reasoning as reply",
                config["model"], len(reasoning),
            )
            content = reasoning
        if not content and not reasoning:
            logger.warning(
                "Model %s returned completely empty response (finish_reason=%s)",
                config["model"], body["choices"][0].get("finish_reason"),
            )
        reply = normalize_model_reply(content, mode)
        return DialogueResult(
            reply=reply,
            provider="remote",
            model=config["model"],
            mode=mode,
            used_fallback=False,
            cache_hit=False,
            elapsed_ms=int((time.perf_counter() - started) * 1000),
            prompt_digest=prompt_digest[:12],
        )
    except error.HTTPError as exc:
        error_body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        logger.error(
            "LLM API HTTP %s from %s (model=%s): %s — body: %.500s",
            exc.code, config["base_url"], config["model"], exc.reason, error_body,
        )
        return None
    except error.URLError as exc:
        logger.error(
            "LLM API connection failed to %s (model=%s): %s",
            config["base_url"], config["model"], exc.reason,
        )
        return None
    except (KeyError, IndexError, json.JSONDecodeError) as exc:
        logger.error(
            "LLM API unexpected response format from %s (model=%s): %s",
            config["base_url"], config["model"], exc,
        )
        return None
    except TimeoutError:
        logger.error(
            "LLM API timeout (>%ss) from %s (model=%s)",
            config["timeout"], config["base_url"], config["model"],
        )
        return None


def generate_fallback_reply(context: DialogueContext, mode: str, prompt_digest: str) -> DialogueResult:
    target_state = context.target_state or {}
    style = speaking_style_tags(target_state.get("personality") or {}, target_state)
    event = context.event or "none"
    scene = context.scene_id
    trust = extract_trust(context.relationship_hint)

    openers = {
        "support": ["行，你继续说。", "你先把重点说完。", "我在听。", "你先别急，往下说。"],
        "pressure": ["这会儿说这个更堵。", "你一提这个我也跟着紧。", "现在讲这个真挺压的。", "这一下又把人往下拽了。"],
        "rumor": ["这话现在别乱接。", "这消息越传越歪。", "我感觉这事现在挺乱。", "这会儿跟风最容易出事。"],
        "peer_sync": ["听着你还是没缓过来。", "你现在这劲儿还绷着。", "感觉你这会儿还是卡着。", "你现在不像是真过去了。"],
    }
    scene_flavor = {
        "classroom": ["先小声说一句。", "这会儿在教室里我不想说太满。", "课间就先说这么多。"],
        "dormitory": ["回宿舍再摊开点也行。", "宿舍里说这个更真一点。", "这话在宿舍里更容易说开。"],
        "cafeteria": ["吃饭这会儿先点到这儿。", "食堂里我先随口说一句。", "边吃边说就先别扯太开。"],
        "courtyard": ["在外面说还没那么闷。", "操场上聊这个至少没那么压。", "这会儿在外面还能松一点。"],
        "class_group": ["群里我不想说太直。", "这话放群里容易被带偏。", "群里现在不适合说太细。"],
    }

    mode_key = context.mode if context.mode in openers else "peer_sync"
    first = deterministic_pick(openers[mode_key], prompt_digest)
    tail = deterministic_pick(scene_flavor.get(scene, ["。"]), prompt_digest + "-scene")

    if style["reserved"] and mode == "batch":
        first = first.replace("我在听。", "我先看着。")
    if style["tense"] and event in {"exam_failure", "dorm_conflict"}:
        first = first.replace("你先别急，往下说。", "你先别再往上顶了。")
    if style["warm"] and trust > 0.55 and mode_key == "support":
        first = first.replace("行，你继续说。", "行，你往下说。")

    reply = normalize_model_reply(f"{first}{tail}", mode)
    return DialogueResult(
        reply=reply,
        provider="fallback",
        model="fallback",
        mode=mode,
        used_fallback=True,
        cache_hit=False,
        elapsed_ms=0,
        prompt_digest=prompt_digest[:12],
    )


def describe_background(background_events: list[str]) -> str:
    if not background_events:
        return "No major long-term vulnerability signal."
    mapping = {
        "family_change": "family changes increase emotional load",
        "academic_pressure_history": "long-term academic pressure remains sensitive",
        "long_term_interpersonal_conflict": "long-term interpersonal conflict makes social tension sharper",
    }
    return "; ".join(mapping.get(item, item) for item in background_events)


def describe_personality(personality: dict[str, Any]) -> str:
    extraversion = float(personality.get("extraversion", 0.5))
    agreeableness = float(personality.get("agreeableness", 0.5))
    conscientiousness = float(personality.get("conscientiousness", 0.5))
    neuroticism = float(personality.get("neuroticism", 0.5))
    openness = float(personality.get("openness", 0.5))

    traits: list[str] = []
    traits.append("more outgoing" if extraversion >= 0.62 else "more reserved" if extraversion <= 0.38 else "moderately outgoing")
    traits.append("high agreeableness" if agreeableness >= 0.62 else "low agreeableness" if agreeableness <= 0.38 else "moderate agreeableness")
    traits.append("high conscientiousness" if conscientiousness >= 0.62 else "average conscientiousness")
    traits.append("high neuroticism" if neuroticism >= 0.62 else "low neuroticism" if neuroticism <= 0.38 else "moderate neuroticism")
    if openness >= 0.62:
        traits.append("expression is more flexible")
    elif openness <= 0.38:
        traits.append("expression is more conservative")
    return ", ".join(traits)


def describe_psychology(state: dict[str, Any]) -> str:
    stress = float(state.get("stress", 0.0))
    support = float(state.get("support", 0.0))
    self_esteem = float(state.get("self_esteem", 0.5))
    energy = float(state.get("energy", 0.5))
    anxiety = float(state.get("anxiety", 0.0))
    loneliness = float(state.get("loneliness", 0.0))
    mood = float(state.get("mood_valence", 0.0))

    parts: list[str] = []
    parts.append("low mood" if mood < -0.25 else "mood relatively steady" if mood > 0.2 else "mood somewhat pressed")
    parts.append("high stress" if stress > 0.68 else "moderate stress" if stress > 0.42 else "low stress")
    parts.append("self-esteem feels hit" if self_esteem < 0.35 else "self-esteem still holding")
    parts.append("weak support" if support < 0.32 else "ordinary support" if support < 0.58 else "good support")
    parts.append("low energy" if energy < 0.38 else "energy acceptable")
    parts.append("clear anxiety" if anxiety > 0.65 else "anxiety manageable")
    parts.append("high loneliness" if loneliness > 0.62 else "loneliness not dominant")
    return ", ".join(parts)


def describe_speaking_style(personality: dict[str, Any], state: dict[str, Any]) -> str:
    tags = speaking_style_tags(personality, state)
    parts: list[str] = []
    if tags["reserved"]:
        parts.append("keeps words short and held back")
    else:
        parts.append("more willing to engage")
    if tags["tense"]:
        parts.append("tone sounds tight")
    if tags["warm"]:
        parts.append("still leaves some room for the other person")
    if tags["self_doubting"]:
        parts.append("easily turns blame inward")
    if tags["guarded"]:
        parts.append("keeps a defensive edge")
    return ", ".join(parts)


def speaking_style_tags(personality: dict[str, Any], state: dict[str, Any]) -> dict[str, bool]:
    extraversion = float(personality.get("extraversion", 0.5))
    agreeableness = float(personality.get("agreeableness", 0.5))
    neuroticism = float(personality.get("neuroticism", 0.5))
    conscientiousness = float(personality.get("conscientiousness", 0.5))
    support = float(state.get("support", 0.0))
    stress = float(state.get("stress", 0.0))
    self_esteem = float(state.get("self_esteem", 0.5))
    anxiety = float(state.get("anxiety", 0.0))
    loneliness = float(state.get("loneliness", 0.0))
    return {
        "reserved": extraversion < 0.45 or loneliness > 0.62 or conscientiousness > 0.68,
        "tense": stress > 0.62 or anxiety > 0.58 or neuroticism > 0.64,
        "warm": agreeableness > 0.58 and support > 0.42,
        "self_doubting": self_esteem < 0.38 or neuroticism > 0.68,
        "guarded": loneliness > 0.58 and support < 0.35,
    }


def normalize_model_reply(content: str, mode: str) -> str:
    text = content.replace("\n", " ").strip().strip("\"'“”")
    max_len = 40 if mode == "interactive" else 28
    if len(text) > max_len:
        text = text[:max_len].rstrip("，。！？；、…") + "。"
    return text or "我先不往下说了。"


def build_cache_key(model: str, mode: str, context: DialogueContext, prompt_digest: str) -> str:
    payload = json.dumps(
        {
            "model": model,
            "mode": mode,
            "scene_id": context.scene_id,
            "source_id": context.source_id,
            "target_id": context.target_id,
            "interaction_mode": context.mode,
            "event": context.event,
            "user_message": context.user_message,
            "source_state": compact_state(context.source_state or {}),
            "target_state": compact_state(context.target_state or {}),
            "memory": (context.memory or [])[-4:],
            "source_goal": context.source_goal,
            "source_plan": context.source_plan,
            "relationship_hint": context.relationship_hint,
            "prompt_digest": prompt_digest[:12],
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()


def cache_get(cache_key: str) -> DialogueResult | None:
    result = _REPLY_CACHE.get(cache_key)
    if result is None:
        return None
    _REPLY_CACHE.move_to_end(cache_key)
    return result


def cache_set(cache_key: str, result: DialogueResult) -> None:
    _REPLY_CACHE[cache_key] = result
    _REPLY_CACHE.move_to_end(cache_key)
    while len(_REPLY_CACHE) > _CACHE_LIMIT:
        _REPLY_CACHE.popitem(last=False)


def compact_state(state: dict[str, Any]) -> dict[str, Any]:
    keys = ("mood_valence", "stress", "self_esteem", "support", "energy", "anxiety", "loneliness")
    return {key: round(float(state.get(key, 0.0)), 2) for key in keys if key in state}


def deterministic_pick(options: list[str], seed: str) -> str:
    if not options:
        return ""
    index = int(hashlib.sha1(seed.encode("utf-8")).hexdigest()[:8], 16) % len(options)
    return options[index]


def extract_trust(relationship_hint: str | None) -> float:
    if not relationship_hint or "trust=" not in relationship_hint:
        return 0.3
    raw = relationship_hint.split("trust=", 1)[1].strip()
    try:
        return float(raw)
    except ValueError:
        return 0.3


def load_active_provider_profile() -> dict[str, Any] | None:
    if not LLM_CONFIG_FILE.exists():
        return None
    try:
        with LLM_CONFIG_FILE.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return None
    active_provider_id = payload.get("active_provider_id")
    for item in payload.get("providers", []):
        if item.get("id") == active_provider_id:
            return item
    return None
