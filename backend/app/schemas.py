from pydantic import BaseModel


class APIKeyCreateRequest(BaseModel):
    name: str
    user_id: str | None = None


class APIKeyResponse(BaseModel):
    id: int
    user_id: str
    name: str
    key_prefix: str
    is_active: bool
    created_at: str


class APIKeyCreateResponse(APIKeyResponse):
    api_key: str  # Full raw key shown ONLY once


class ModelResponse(BaseModel):
    id: int
    public_name: str
    provider_name: str
    provider_model_name: str
    is_active: bool


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    temperature: float = 0.7
    stream: bool = False


class UsageStatsResponse(BaseModel):
    total_requests: int
    total_tokens_used: int
    active_api_keys_count: int
    frequently_used_models: list[dict]
