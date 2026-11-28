from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import AIModel


def seed_initial_models(db: Session) -> None:
    """Ensure at least two default models from two providers exist in the database."""
    settings = get_settings()

    default_models = [
        {
            "public_name": settings.provider_a_public_model,
            "provider_name": settings.provider_a_name,
            "provider_model_name": settings.provider_a_model,
            "is_active": True,
        },
        {
            "public_name": settings.provider_b_public_model,
            "provider_name": settings.provider_b_name,
            "provider_model_name": settings.provider_b_model,
            "is_active": True,
        },
    ]

    for item in default_models:
        existing = db.scalar(select(AIModel).where(AIModel.public_name == item["public_name"]))
        if existing is None:
            db.add(AIModel(**item))

    db.commit()
