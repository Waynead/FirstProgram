from __future__ import annotations

import json
import secrets
from datetime import datetime
from pathlib import Path

from app.schemas.llm import (
    LlmProviderCreateRequest,
    LlmProviderListResponse,
    LlmProviderResponse,
    LlmProviderUpdateRequest,
)


ROOT = Path(__file__).resolve().parents[4]
LLM_DIR = ROOT / "configs" / "llm"
LLM_FILE = LLM_DIR / "providers.json"


def list_llm_providers() -> LlmProviderListResponse:
    payload = _load_payload()
    active_provider_id = payload.get("active_provider_id")
    providers = [_to_response(item, active_provider_id) for item in payload.get("providers", [])]
    return LlmProviderListResponse(active_provider_id=active_provider_id, providers=providers)


def create_llm_provider(data: LlmProviderCreateRequest) -> LlmProviderResponse:
    payload = _load_payload()
    now = datetime.now().isoformat()
    provider_id = _slugify(data.label) or f"provider-{secrets.token_hex(4)}"
    provider_id = _deduplicate_id(provider_id, payload.get("providers", []))
    record = {
        "id": provider_id,
        "label": data.label.strip(),
        "provider_type": data.provider_type.strip(),
        "base_url": data.base_url.strip().rstrip("/"),
        "model": data.model.strip(),
        "api_key": data.api_key.strip(),
        "batch_enabled": bool(data.batch_enabled),
        "interactive_enabled": bool(data.interactive_enabled),
        "created_at": now,
        "updated_at": now,
    }
    payload.setdefault("providers", []).append(record)
    if not payload.get("active_provider_id"):
        payload["active_provider_id"] = provider_id
    _save_payload(payload)
    return _to_response(record, payload.get("active_provider_id"))


def update_llm_provider(provider_id: str, data: LlmProviderUpdateRequest) -> LlmProviderResponse:
    payload = _load_payload()
    provider = _find_provider(payload, provider_id)
    updates = data.model_dump(exclude_unset=True)
    if "label" in updates and updates["label"] is not None:
        provider["label"] = updates["label"].strip()
    if "provider_type" in updates and updates["provider_type"] is not None:
        provider["provider_type"] = updates["provider_type"].strip()
    if "base_url" in updates and updates["base_url"] is not None:
        provider["base_url"] = updates["base_url"].strip().rstrip("/")
    if "model" in updates and updates["model"] is not None:
        provider["model"] = updates["model"].strip()
    if "batch_enabled" in updates and updates["batch_enabled"] is not None:
        provider["batch_enabled"] = bool(updates["batch_enabled"])
    if "interactive_enabled" in updates and updates["interactive_enabled"] is not None:
        provider["interactive_enabled"] = bool(updates["interactive_enabled"])
    if "api_key" in updates and updates["api_key"]:
        provider["api_key"] = updates["api_key"].strip()
    provider["updated_at"] = datetime.now().isoformat()
    _save_payload(payload)
    return _to_response(provider, payload.get("active_provider_id"))


def activate_llm_provider(provider_id: str) -> LlmProviderListResponse:
    payload = _load_payload()
    _find_provider(payload, provider_id)
    payload["active_provider_id"] = provider_id
    _save_payload(payload)
    return list_llm_providers()


def delete_llm_provider(provider_id: str) -> LlmProviderListResponse:
    payload = _load_payload()
    providers = payload.get("providers", [])
    remaining = [item for item in providers if item.get("id") != provider_id]
    if len(remaining) == len(providers):
        raise ValueError(f"Provider {provider_id} not found")
    payload["providers"] = remaining
    if payload.get("active_provider_id") == provider_id:
        payload["active_provider_id"] = remaining[0]["id"] if remaining else None
    _save_payload(payload)
    return list_llm_providers()


def _load_payload() -> dict:
    if not LLM_FILE.exists():
        return {"active_provider_id": None, "providers": []}
    with LLM_FILE.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _save_payload(payload: dict) -> None:
    LLM_DIR.mkdir(parents=True, exist_ok=True)
    with LLM_FILE.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)


def _find_provider(payload: dict, provider_id: str) -> dict:
    for item in payload.get("providers", []):
        if item.get("id") == provider_id:
            return item
    raise ValueError(f"Provider {provider_id} not found")


def _to_response(record: dict, active_provider_id: str | None) -> LlmProviderResponse:
    return LlmProviderResponse(
        id=record["id"],
        label=record["label"],
        provider_type=record.get("provider_type", "custom"),
        base_url=record["base_url"],
        model=record["model"],
        batch_enabled=bool(record.get("batch_enabled", True)),
        interactive_enabled=bool(record.get("interactive_enabled", True)),
        api_key_masked=_mask_key(record.get("api_key", "")),
        is_active=record["id"] == active_provider_id,
        created_at=record.get("created_at", ""),
        updated_at=record.get("updated_at", ""),
    )


def _mask_key(api_key: str) -> str:
    if not api_key:
        return ""
    if len(api_key) <= 8:
        return "*" * len(api_key)
    return f"{api_key[:4]}{'*' * (len(api_key) - 8)}{api_key[-4:]}"


def _slugify(label: str) -> str:
    text = "".join(ch.lower() if ch.isalnum() else "-" for ch in label.strip())
    while "--" in text:
        text = text.replace("--", "-")
    return text.strip("-")


def _deduplicate_id(provider_id: str, providers: list[dict]) -> str:
    existing = {item.get("id") for item in providers}
    if provider_id not in existing:
        return provider_id
    suffix = 2
    while f"{provider_id}-{suffix}" in existing:
        suffix += 1
    return f"{provider_id}-{suffix}"

