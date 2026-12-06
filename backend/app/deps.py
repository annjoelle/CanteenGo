"""Request dependencies: database session, signed-in user, CSRF check."""

import hmac
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.auth import service
from app.config import get_settings
from app.db import get_db
from app.errors import ApiError
from app.models import UserSession
from app.security import token_hash

DB = Annotated[Session, Depends(get_db)]

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def optional_session(request: Request, db: DB) -> UserSession | None:
    token = request.cookies.get(get_settings().session_cookie_name)
    return service.find_session(db, token) if token else None


def require_session(session: Annotated[UserSession | None, Depends(optional_session)]) -> UserSession:
    if session is None:
        raise ApiError(401, "not_authenticated", "Please sign in to continue.")
    return session


def require_csrf(request: Request, session: Annotated[UserSession, Depends(require_session)]) -> UserSession:
    """Double-submit check for writes made with a session cookie."""
    if request.method in UNSAFE_METHODS:
        header = request.headers.get("X-CSRF-Token", "")
        if not header or not hmac.compare_digest(token_hash(header), session.csrf_token_hash):
            raise ApiError(403, "csrf_failed", "Your session check failed. Refresh the page and try again.")
    return session


def check_origin(request: Request) -> None:
    """Reject cross-site form posts (used where no session exists yet, e.g. sign-in)."""
    origin = request.headers.get("Origin")
    allowed = {o.strip().rstrip("/") for o in get_settings().app_origin.split(",") if o.strip()}
    if origin is not None and origin.rstrip("/") not in allowed:
        raise ApiError(403, "bad_origin", "This request came from an unexpected site.")


CurrentSession = Annotated[UserSession, Depends(require_session)]
WriteSession = Annotated[UserSession, Depends(require_csrf)]
OptionalSession = Annotated[UserSession | None, Depends(optional_session)]
