from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.llm import (
    LlmProviderCreateRequest,
    LlmProviderListResponse,
    LlmProviderResponse,
    LlmProviderUpdateRequest,
)
from app.services.llm_provider_service import (
    activate_llm_provider,
    create_llm_provider,
    delete_llm_provider,
    list_llm_providers,
    update_llm_provider,
)


router = APIRouter()


@router.get("/llm/providers", response_model=LlmProviderListResponse)
def get_llm_providers() -> LlmProviderListResponse:
    return list_llm_providers()


@router.post("/llm/providers", response_model=LlmProviderResponse)
def create_provider(payload: LlmProviderCreateRequest) -> LlmProviderResponse:
    try:
        return create_llm_provider(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.put("/llm/providers/{provider_id}", response_model=LlmProviderResponse)
def update_provider(provider_id: str, payload: LlmProviderUpdateRequest) -> LlmProviderResponse:
    try:
        return update_llm_provider(provider_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/llm/providers/{provider_id}/activate", response_model=LlmProviderListResponse)
def activate_provider(provider_id: str) -> LlmProviderListResponse:
    try:
        return activate_llm_provider(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete("/llm/providers/{provider_id}", response_model=LlmProviderListResponse)
def remove_provider(provider_id: str) -> LlmProviderListResponse:
    try:
        return delete_llm_provider(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

