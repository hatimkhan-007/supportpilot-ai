from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AgentConfigResponse(BaseModel):
    business_id: int
    agent_name: str
    greeting: str
    instructions: str | None
    fallback_message: str
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentConfigUpdate(BaseModel):
    """Partial update of the agent configuration."""

    model_config = ConfigDict(str_strip_whitespace=True)

    agent_name: str | None = Field(default=None, min_length=1, max_length=100)
    greeting: str | None = Field(default=None, min_length=1, max_length=500)
    instructions: str | None = Field(default=None, max_length=2000)
    fallback_message: str | None = Field(default=None, min_length=1, max_length=1000)

    @model_validator(mode="after")
    def _reject_explicit_nulls(self) -> "AgentConfigUpdate":
        for field in ("agent_name", "greeting", "fallback_message"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class AgentPreviewRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    question: str = Field(min_length=1, max_length=2000)


class SourceResponse(BaseModel):
    ref: int
    document_id: int
    filename: str
    chunk_index: int
    snippet: str
    score: float


class AgentPreviewResponse(BaseModel):
    answer: str
    grounded: bool
    sources: list[SourceResponse]
