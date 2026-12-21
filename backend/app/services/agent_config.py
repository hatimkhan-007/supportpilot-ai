from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.agent_config import AgentConfig
from app.models.business import Business
from app.rag.prompt import DEFAULT_FALLBACK, AgentProfile
from app.schemas.agent import AgentConfigUpdate

DEFAULT_AGENT_NAME = "Support Assistant"
DEFAULT_GREETING = "Hi! How can I help you today?"


def get_or_create_agent_config(db: Session, business: Business) -> AgentConfig:
    """Return the business's agent configuration, creating sensible defaults."""
    config = db.scalar(select(AgentConfig).where(AgentConfig.business_id == business.id))
    if config is not None:
        return config

    config = AgentConfig(
        business_id=business.id,
        agent_name=DEFAULT_AGENT_NAME,
        greeting=DEFAULT_GREETING,
        fallback_message=DEFAULT_FALLBACK,
    )
    db.add(config)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent request created it first (business_id is unique).
        db.rollback()
        return db.scalar(select(AgentConfig).where(AgentConfig.business_id == business.id))
    db.refresh(config)
    return config


def update_agent_config(
    db: Session, business: Business, changes: AgentConfigUpdate
) -> AgentConfig:
    config = get_or_create_agent_config(db, business)
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(config, field, value)
    db.commit()
    db.refresh(config)
    return config


def to_profile(config: AgentConfig) -> AgentProfile:
    return AgentProfile(
        name=config.agent_name,
        instructions=config.instructions or "",
        fallback_message=config.fallback_message,
    )
