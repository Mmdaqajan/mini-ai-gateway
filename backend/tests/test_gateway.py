import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import AIModel, ApiKey, UsageLog
from app.provider import ProviderRequestError
from app.security import hash_api_key


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = test_session()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def create_key(client: TestClient) -> str:
    response = client.post("/apikeys", json={"name": "test key"})
    assert response.status_code == 201
    return response.json()["api_key"]


def add_model(db_session, name: str = "test-model") -> None:
    db_session.add(
        AIModel(
            public_name=name,
            provider_name="provider_a",
            provider_model_name="upstream-model",
            is_active=True,
        )
    )
    db_session.commit()


def test_api_key_is_shown_once_and_only_hash_is_persisted(client, db_session):
    created = client.post("/apikeys", json={"name": "dashboard"})

    assert created.status_code == 201
    raw_key = created.json()["api_key"]
    stored_key = db_session.scalar(select(ApiKey))
    assert stored_key.key_hash == hash_api_key(raw_key)
    assert raw_key not in stored_key.key_hash
    assert "api_key" not in client.get("/apikeys").json()[0]


def test_invalid_api_key_returns_openai_style_401(client):
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": "Bearer invalid"},
        json={"model": "test-model", "messages": [{"role": "user", "content": "hello"}]},
    )

    assert response.status_code == 401
    assert response.json()["error"]["type"] == "authentication_error"


def test_unknown_model_returns_404(client, db_session):
    raw_key = create_key(client)
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": f"Bearer {raw_key}"},
        json={"model": "missing", "messages": [{"role": "user", "content": "hello"}]},
    )

    assert response.status_code == 404
    assert response.json()["error"]["type"] == "not_found_error"


def test_deactivated_key_cannot_call_gateway(client):
    created = client.post("/apikeys", json={"name": "temporary"})
    raw_key = created.json()["api_key"]
    assert client.patch(f"/apikeys/{created.json()['id']}/deactivate").status_code == 200

    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": f"Bearer {raw_key}"},
        json={"model": "test-model", "messages": [{"role": "user", "content": "hello"}]},
    )

    assert response.status_code == 401


def test_streaming_is_not_silently_downgraded(client, db_session):
    raw_key = create_key(client)
    add_model(db_session)

    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": f"Bearer {raw_key}"},
        json={
            "model": "test-model",
            "messages": [{"role": "user", "content": "hello"}],
            "stream": True,
        },
    )

    assert response.status_code == 501
    assert db_session.scalar(select(UsageLog)) is None


def test_provider_failure_is_recorded_with_elapsed_time(client, db_session, monkeypatch):
    raw_key = create_key(client)
    add_model(db_session)

    async def fail_provider(**_kwargs):
        raise ProviderRequestError("Upstream unavailable", 18.5)

    monkeypatch.setattr("app.routers.forward_to_provider", fail_provider)
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": f"Bearer {raw_key}"},
        json={"model": "test-model", "messages": [{"role": "user", "content": "hello"}]},
    )

    usage = db_session.scalar(select(UsageLog))
    assert response.status_code == 502
    assert usage.request_status == "PROVIDER_ERROR"
    assert usage.response_time_ms == 18.5
    assert usage.total_tokens is None


def test_success_returns_provider_usage_without_fabricating_counts(
    client, db_session, monkeypatch
):
    raw_key = create_key(client)
    add_model(db_session)

    async def respond(**_kwargs):
        return (
            {"id": "completion-1", "usage": {"prompt_tokens": 7}},
            12.0,
            7,
            None,
            None,
        )

    monkeypatch.setattr("app.routers.forward_to_provider", respond)
    response = client.post(
        "/v1/chat/completions",
        headers={"Authorization": f"Bearer {raw_key}"},
        json={"model": "test-model", "messages": [{"role": "user", "content": "hello"}]},
    )

    usage = db_session.scalar(select(UsageLog))
    assert response.status_code == 200
    assert response.json()["id"] == "completion-1"
    assert usage.input_tokens == 7
    assert usage.output_tokens is None
    assert usage.total_tokens is None
