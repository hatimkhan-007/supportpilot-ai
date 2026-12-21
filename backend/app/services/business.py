import re
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.business import Business
from app.models.user import User
from app.schemas.business import BusinessCreate, BusinessUpdate
from app.rag.indexing import remove_business_vectors
from app.services.file_storage import delete_business_files

_MAX_SLUG_ATTEMPTS = 5


def generate_slug(name: str) -> str:
    base_slug = re.sub(
        r"[^a-z0-9]+",
        "-",
        name.lower()
    ).strip("-") or "business"

    return f"{base_slug}-{uuid.uuid4().hex[:6]}"


def _slug_exists(db: Session, slug: str) -> bool:
    return db.scalar(select(Business.id).where(Business.slug == slug)) is not None


def generate_unique_slug(db: Session, name: str) -> str:
    """Return a slug that does not collide with any existing business."""
    for _ in range(_MAX_SLUG_ATTEMPTS):
        slug = generate_slug(name)
        if not _slug_exists(db, slug):
            return slug
    raise RuntimeError("Could not generate a unique business slug")


def create_business(
    db: Session,
    business_data: BusinessCreate,
    owner: User,
) -> Business:
    # The unique index is the final authority; retry if a concurrent request
    # happened to claim the same slug between our check and the insert.
    for attempt in range(_MAX_SLUG_ATTEMPTS):
        business = Business(
            name=business_data.name,
            slug=generate_unique_slug(db, business_data.name),
            description=business_data.description,
            owner_id=owner.id,
        )
        db.add(business)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if attempt == _MAX_SLUG_ATTEMPTS - 1:
                raise
            continue
        db.refresh(business)
        return business
    raise RuntimeError("Unreachable")  # pragma: no cover


def get_user_businesses(
    db: Session,
    owner: User,
) -> list[Business]:
    return list(
        db.scalars(
            select(Business)
            .where(Business.owner_id == owner.id)
            .order_by(Business.created_at.desc(), Business.id.desc())
        )
    )


def get_owned_business(
    db: Session,
    business_id: int,
    owner: User,
) -> Business | None:
    """Fetch a business only if it belongs to ``owner``; otherwise ``None``.

    Filtering on the owner in the query itself means another user's business is
    indistinguishable from one that does not exist.
    """
    return db.scalar(
        select(Business).where(
            Business.id == business_id,
            Business.owner_id == owner.id,
        )
    )


def update_business(
    db: Session,
    business: Business,
    changes: BusinessUpdate,
) -> Business:
    # The slug is intentionally left unchanged on rename so URLs stay stable.
    for field, value in changes.model_dump(exclude_unset=True).items():
        setattr(business, field, value)
    db.commit()
    db.refresh(business)
    return business


def delete_business(db: Session, business: Business) -> None:
    """Delete a business with all its data: vectors, database rows, then files."""
    business_id = business.id
    remove_business_vectors(business_id)
    db.delete(business)
    db.commit()
    # Files are removed only after the database change is durable.
    delete_business_files(business_id)
