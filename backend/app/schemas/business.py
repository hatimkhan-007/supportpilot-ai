from pydantic import BaseModel, ConfigDict, Field, model_validator


class BusinessCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(
        min_length=2,
        max_length=255,
        description="Name of the business",
    )

    description: str | None = Field(
        default=None,
        max_length=2000,
    )


class BusinessUpdate(BaseModel):
    """Partial update: only the fields that are provided are changed."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=2, max_length=255)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None

    @model_validator(mode="after")
    def _reject_explicit_nulls(self) -> "BusinessUpdate":
        # ``name`` and ``is_active`` are NOT NULL columns: omitting them is fine,
        # sending an explicit null is a client error.
        for field in ("name", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class BusinessResponse(BaseModel):
    id: int
    name: str
    slug: str
    description: str | None
    owner_id: str
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
