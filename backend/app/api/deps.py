import logging

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import firebase
from app.database.session import get_db
from app.models.user import User

from firebase_admin import auth

logger = logging.getLogger(__name__)

security = HTTPBearer()


def _find_user(db: Session, firebase_uid: str) -> User | None:
    return db.scalar(select(User).where(User.firebase_uid == firebase_uid))


def _get_or_create_user(
    db: Session, firebase_uid: str, email: str, full_name: str | None
) -> User:
    user = _find_user(db, firebase_uid)
    if user:
        return user

    user = User(firebase_uid=firebase_uid, email=email, full_name=full_name)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # A first sign-in fires several requests at once; another one created
        # this user a moment ago. Use theirs.
        db.rollback()
        user = _find_user(db, firebase_uid)
        if user is None:
            # The email belongs to a different Firebase account.
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This email address is already linked to a different account",
            ) from None
        return user

    db.refresh(user)
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
):
    try:
        decoded_token = auth.verify_id_token(credentials.credentials)
    except Exception as exc:
        # Only the exception type is logged: Firebase's messages can echo the
        # token itself, and credentials must never reach the logs.
        logger.warning("Firebase token verification failed (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    email = decoded_token.get("email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Firebase account has no email address",
        )

    # Database problems are deliberately NOT reported as authentication
    # failures: they propagate as server errors.
    user = _get_or_create_user(db, decoded_token["uid"], email, decoded_token.get("name"))

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been disabled",
        )
    return user
