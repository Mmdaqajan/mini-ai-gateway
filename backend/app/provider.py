import time
import httpx
from fastapi import HTTPException
from app.config import get_settings

settings = get_settings()


async def forward_to_provider(
    provider_name: str,
    provider_model: str,
    messages: list[dict],
    temperature: float = 0.7,
) -> tuple[dict, float, int, int, int]:
    """
    Forward request to the corresponding AI provider using OpenAI-compatible API.
    Returns: (provider_json_response, response_time_ms, prompt_tokens, completion_tokens, total_tokens)
    """
    # Determine base url and api key based on provider name
    if provider_name == settings.provider_a_name:
        base_url = settings.provider_a_base_url.rstrip("/")
        api_key = settings.provider_a_api_key
    elif provider_name == settings.provider_b_name:
        base_url = settings.provider_b_base_url.rstrip("/")
        api_key = settings.provider_b_api_key
    else:
        raise HTTPException(status_code=500, detail=f"Unknown provider configured: {provider_name}")

    if not api_key:
        raise HTTPException(
            status_code=502,
            detail=f"Provider '{provider_name}' API key is not configured on the Gateway server.",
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

    start_time = time.perf_counter()
    async with httpx.AsyncClient(timeout=settings.provider_timeout_seconds) as client:
        try:
            response = await client.post(endpoint, json=payload, headers=headers)
        except httpx.RequestError as exc:
            elapsed_ms = (time.perf_counter() - start_time) * 1000
            raise HTTPException(
                status_code=502,
                detail=f"Failed to connect to provider '{provider_name}': {str(exc)}",
            )

    elapsed_ms = (time.perf_counter() - start_time) * 1000

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"Provider error ({response.status_code}): {response.text}",
        )

    data = response.json()

    # Extract actual token usage from provider response
    usage = data.get("usage", {})
    prompt_tokens = usage.get("prompt_tokens")
    completion_tokens = usage.get("completion_tokens")
    total_tokens = usage.get("total_tokens")

    return data, elapsed_ms, prompt_tokens, completion_tokens, total_tokens
