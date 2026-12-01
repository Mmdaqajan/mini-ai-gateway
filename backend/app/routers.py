from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import AIModel, ApiKey, UsageLog
from app.provider import ProviderRequestError, forward_to_provider
from app.schemas import (
    APIKeyCreateRequest,
    APIKeyCreateResponse,
    APIKeyResponse,
    ChatCompletionRequest,
    ModelResponse,
)
from app.security import generate_api_key, hash_api_key

router = APIRouter()
settings = get_settings()


@router.post("/apikeys", response_model=APIKeyCreateResponse, status_code=status.HTTP_201_CREATED)
def create_api_key(payload: APIKeyCreateRequest, db: Session = Depends(get_db)):
    user_id = payload.user_id or settings.default_user_id
    raw_key, key_prefix, key_hash = generate_api_key()

    api_key_obj = ApiKey(
        user_id=user_id,
        name=payload.name,
        key_prefix=key_prefix,
        key_hash=key_hash,
        is_active=True,
    )
    db.add(api_key_obj)
    db.commit()
    db.refresh(api_key_obj)

    return APIKeyCreateResponse(
        id=api_key_obj.id,
        user_id=api_key_obj.user_id,
        name=api_key_obj.name,
        key_prefix=api_key_obj.key_prefix,
        is_active=api_key_obj.is_active,
        created_at=api_key_obj.created_at.isoformat(),
        api_key=raw_key,
    )


@router.get("/apikeys", response_model=list[APIKeyResponse])
def list_api_keys(db: Session = Depends(get_db)):
    keys = db.scalars(select(ApiKey).order_by(ApiKey.created_at.desc())).all()
    return [
        APIKeyResponse(
            id=k.id,
            user_id=k.user_id,
            name=k.name,
            key_prefix=k.key_prefix,
            is_active=k.is_active,
            created_at=k.created_at.isoformat(),
        )
        for k in keys
    ]


@router.patch("/apikeys/{key_id}/deactivate", response_model=APIKeyResponse)
def deactivate_api_key(key_id: int, db: Session = Depends(get_db)):
    api_key_obj = db.get(ApiKey, key_id)
    if not api_key_obj:
        raise HTTPException(status_code=404, detail="API Key not found")

    api_key_obj.is_active = False
    db.commit()
    db.refresh(api_key_obj)

    return APIKeyResponse(
        id=api_key_obj.id,
        user_id=api_key_obj.user_id,
        name=api_key_obj.name,
        key_prefix=api_key_obj.key_prefix,
        is_active=api_key_obj.is_active,
        created_at=api_key_obj.created_at.isoformat(),
    )


@router.get("/models", response_model=list[ModelResponse])
def list_models(db: Session = Depends(get_db)):
    models = db.scalars(select(AIModel).order_by(AIModel.id)).all()
    return [
        ModelResponse(
            id=m.id,
            public_name=m.public_name,
            provider_name=m.provider_name,
            provider_model_name=m.provider_model_name,
            is_active=m.is_active,
        )
        for m in models
    ]


@router.post("/v1/chat/completions")
async def chat_completions(
    payload: ChatCompletionRequest,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    scheme, separator, raw_key = (authorization or "").partition(" ")
    if not separator or scheme.lower() != "bearer" or not raw_key.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
        )

    raw_key = raw_key.strip()
    key_hash = hash_api_key(raw_key)

    api_key_obj = db.scalar(select(ApiKey).where(ApiKey.key_hash == key_hash))
    if not api_key_obj or not api_key_obj.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or deactivated API Key",
        )

    model_obj = db.scalar(
        select(AIModel).where(AIModel.public_name == payload.model, AIModel.is_active == True)
    )
    if not model_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model '{payload.model}' not found or inactive",
        )

    if payload.stream:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Streaming responses are not supported yet",
        )

    messages_payload = [{"role": msg.role, "content": msg.content} for msg in payload.messages]

    prompt_tokens = None
    completion_tokens = None
    total_tokens = None

    try:
        provider_response, elapsed_ms, prompt_tokens, completion_tokens, total_tokens = await forward_to_provider(
            provider_name=model_obj.provider_name,
            provider_model=model_obj.provider_model_name,
            messages=messages_payload,
            temperature=payload.temperature,
        )
    except ProviderRequestError as exc:
        usage_log = UsageLog(
            user_id=api_key_obj.user_id,
            api_key_id=api_key_obj.id,
            requested_model=payload.model,
            provider=model_obj.provider_name,
            input_tokens=None,
            output_tokens=None,
            total_tokens=None,
            request_status="PROVIDER_ERROR",
            response_time_ms=exc.elapsed_ms,
        )
        db.add(usage_log)
        db.commit()
        raise

    usage_log = UsageLog(
        user_id=api_key_obj.user_id,
        api_key_id=api_key_obj.id,
        requested_model=payload.model,
        provider=model_obj.provider_name,
        input_tokens=prompt_tokens,
        output_tokens=completion_tokens,
        total_tokens=total_tokens,
        request_status="SUCCESS",
        response_time_ms=elapsed_ms,
    )
    db.add(usage_log)
    db.commit()

    return provider_response


@router.get("/usage", response_model=list[dict])
def list_usage_logs(db: Session = Depends(get_db)):
    logs = db.scalars(select(UsageLog).order_by(UsageLog.created_at.desc())).all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "api_key_id": l.api_key_id,
            "requested_model": l.requested_model,
            "provider": l.provider,
            "input_tokens": l.input_tokens,
            "output_tokens": l.output_tokens,
            "total_tokens": l.total_tokens,
            "request_status": l.request_status,
            "response_time_ms": round(l.response_time_ms, 2),
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.get("/dashboard/stats")
def get_dashboard_stats(db: Session = Depends(get_db)):
    total_requests = db.scalar(select(func.count(UsageLog.id))) or 0
    total_tokens_used = db.scalar(select(func.sum(UsageLog.total_tokens))) or 0
    active_api_keys_count = db.scalar(select(func.count(ApiKey.id)).where(ApiKey.is_active == True)) or 0

    model_counts = db.execute(
        select(UsageLog.requested_model, func.count(UsageLog.id).label("cnt"))
        .group_by(UsageLog.requested_model)
        .order_by(func.count(UsageLog.id).desc())
    ).all()

    frequently_used_models = [
        {"model": row[0], "count": row[1]} for row in model_counts
    ]

    return {
        "total_requests": total_requests,
        "total_tokens_used": int(total_tokens_used),
        "active_api_keys_count": active_api_keys_count,
        "frequently_used_models": frequently_used_models,
    }
