from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.business_access import get_owned_business_or_404
from app.api.deps import get_current_user
from app.core.rate_limit import enforce
from app.database.session import get_db
from app.models.business import Business
from app.models.user import User
from app.rag.pipeline import answer_question
from app.schemas.agent import (
    AgentConfigResponse,
    AgentConfigUpdate,
    AgentPreviewRequest,
    AgentPreviewResponse,
    SourceResponse,
)
from app.services import agent_config as agent_service

router = APIRouter(
    prefix="/api/v1/businesses/{business_id}/agent",
    tags=["AI Agent"],
)


@router.get("/", response_model=AgentConfigResponse)
def get_agent_config_endpoint(
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    return agent_service.get_or_create_agent_config(db, business)


@router.patch("/", response_model=AgentConfigResponse)
def update_agent_config_endpoint(
    changes: AgentConfigUpdate,
    business: Business = Depends(get_owned_business_or_404),
    db: Session = Depends(get_db),
):
    return agent_service.update_agent_config(db, business, changes)


@router.post("/preview", response_model=AgentPreviewResponse)
def preview_agent_answer_endpoint(
    request: AgentPreviewRequest,
    business: Business = Depends(get_owned_business_or_404),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ask the agent a question as a customer would, using this business's
    own knowledge base and current agent configuration. Nothing is stored."""
    enforce(f"preview:user:{current_user.id}", "rate_limit_preview_per_minute")
    config = agent_service.get_or_create_agent_config(db, business)
    result = answer_question(
        db,
        business_id=business.id,
        business_name=business.name,
        question=request.question,
        profile=agent_service.to_profile(config),
    )
    return AgentPreviewResponse(
        answer=result.answer,
        grounded=result.grounded,
        sources=[SourceResponse(**vars(source)) for source in result.sources],
    )
