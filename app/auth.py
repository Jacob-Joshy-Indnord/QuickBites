"""
File description: API-key authentication and role checks for the RoomBook API.
Every endpoint takes the caller's key from the X-API-Key header. The design
leaves the header name as an open question, and it is kept in one constant
here so it is easy to change. Functions: `hash_api_key()` returns the SHA-256
hex digest under which keys are stored. Plain keys are never stored or logged.
`get_current_user()` is a FastAPI dependency that resolves the key to a `User`
and returns 401 when the key is missing or unknown. `require_role()` builds a
dependency that also returns 403 when the user's role is not allowed.
`require_admin` is that dependency for admin-only endpoints. Denied attempts
are logged with the user id only, never the key.
"""

import hashlib
import logging

from fastapi import Depends, HTTPException, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_session
from app.models import Role, User

API_KEY_HEADER_NAME = "X-API-Key"

logger = logging.getLogger(__name__)
_api_key_header = APIKeyHeader(name=API_KEY_HEADER_NAME, auto_error=False)


def hash_api_key(plain_key: str) -> str:
    """Return the SHA-256 hex digest under which an API key is stored."""
    return hashlib.sha256(plain_key.encode("utf-8")).hexdigest()


def get_current_user(
    api_key: str | None = Security(_api_key_header),
    session: Session = Depends(get_session),
) -> User:
    """Resolve the request's API key to a user, or reject it with 401."""
    unauthorised = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing or invalid API key",
        headers={"WWW-Authenticate": "ApiKey"},
    )
    if not api_key:
        raise unauthorised
    user = session.scalar(select(User).where(User.api_key_hash == hash_api_key(api_key)))
    if user is None:
        logger.warning("Rejected request with unknown API key")
        raise unauthorised
    return user


def require_role(*allowed_roles: Role):
    """Build a dependency that returns the user only if their role is allowed."""

    def _dependency(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            logger.warning("User %s with role %s denied access", user.id, user.role.value)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return _dependency


require_admin = require_role(Role.ADMIN)
