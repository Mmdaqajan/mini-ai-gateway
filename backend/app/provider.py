import time

import httpx
from fastapi import HTTPException

from app.config import get_settings

settings = get_settings()


class ProviderRequestError(HTTPException):
    def __init__(self, message: str, elapsed_ms: float) -> None:
        super().__init__(status_code=502, detail=message)
        self.elapsed_ms = elapsed_ms


def _token_count(value: object) -> int | None:
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


async def forward_to_provider(
    provider_name: str,
    provider_model: str,
    messages: list[dict],
    temperature: float = 0.7,
) -> tuple[dict, float, int | None, int | None, int | None]:
    """
    Forward request to the corresponding AI provider using OpenAI-compatible API.
    Returns: (provider_json_response, response_time_ms, prompt_tokens, completion_tokens, total_tokens)
    """
    start_time = time.perf_counter()

    if provider_name == settings.provider_a_name:
        base_url = settings.provider_a_base_url.rstrip("/")
        api_key = settings.provider_a_api_key
    elif provider_name == settings.provider_b_name:
        base_url = settings.provider_b_base_url.rstrip("/")
        api_key = settings.provider_b_api_key
    else:
        raise ProviderRequestError(
            f"Unknown provider configured: {provider_name}",
            (time.perf_counter() - start_time) * 1000,
        )

    if not api_key:
        raise ProviderRequestError(
            f"Provider '{provider_name}' API key is not configured on the Gateway server.",
            (time.perf_counter() - start_time) * 1000,
        )

    endpoint = f"{base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": provider_model,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
        try:
            response = await client.post(endpoint, json=payload, headers=headers)
        except httpx.RequestError:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            raise ProviderRequestError(
                f"Failed to connect to provider '{provider_name}'.",
                elapsed_ms,
            )

    elapsed_ms = (time.perf_counter() - start_time) * 1000

    if not response.is_success:
        raise ProviderRequestError(
            f"Provider '{provider_name}' returned HTTP {response.status_code}.",
            elapsed_ms,
        )

    try:
        data = response.json()
    except ValueError:
        raise ProviderRequestError(
            f"Provider '{provider_name}' returned an invalid JSON response.",
            elapsed_ms,
        ) from None

    if not isinstance(data, dict):
        raise ProviderRequestError(
            f"Provider '{provider_name}' returned an invalid response.",
            elapsed_ms,
        )

    usage = data.get("usage", {})
    if not isinstance(usage, dict):
        usage = {}
    prompt_tokens = _token_count(usage.get("prompt_tokens"))
    completion_tokens = _token_count(usage.get("completion_tokens"))
    total_tokens = _token_count(usage.get("total_tokens"))

    return data, elapsed_ms, prompt_tokens, completion_tokens, total_tokens
