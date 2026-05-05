from __future__ import annotations

from pydantic import BaseModel, Field


class LlmProviderBase(BaseModel):
    label: str = Field(..., min_length=1, max_length=80)
    provider_type: str = Field(default="custom", min_length=1, max_length=40)
    base_url: str = Field(..., min_length=1, max_length=240)
    model: str = Field(..., min_length=1, max_length=80)
    batch_enabled: bool = True
    interactive_enabled: bool = True


class LlmProviderCreateRequest(LlmProviderBase):
    api_key: str = Field(..., min_length=1, max_length=240)


class LlmProviderUpdateRequest(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=80)
    provider_type: str | None = Field(default=None, min_length=1, max_length=40)
    base_url: str | None = Field(default=None, min_length=1, max_length=240)
    model: str | None = Field(default=None, min_length=1, max_length=80)
    batch_enabled: bool | None = None
    interactive_enabled: bool | None = None
    api_key: str | None = Field(default=None, max_length=240)


class LlmProviderResponse(LlmProviderBase):
    id: str
    api_key_masked: str
    is_active: bool = False
    created_at: str
    updated_at: str


class LlmProviderListResponse(BaseModel):
    active_provider_id: str | None
    providers: list[LlmProviderResponse]

