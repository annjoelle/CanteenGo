"""Sign-in and server-side session logic."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from app import clock

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from sqlalchemy.exc import IntegrityError

from app.models import User, UserRole, UserSession
from app.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    new_token,
    normalize_email,
    token_hash,
    verify_password,
)


@dataclass
class IssuedSession:
    token: str
    csrf_token: str
    expires_at: datetime


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))
    if user is None:
        verify_password(password, DUMMY_PASSWORD_HASH)  # keep timing similar
        return None
    if not verify_password(password, user.password_hash) or not user.is_active:
        return None
    return user


def create_session(db: Session, user: User) -> IssuedSession:
    now = clock.now()
    # Housekeeping: drop this user's expired sessions.
    db.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.expires_at <= now))
    token, csrf = new_token(), new_token()
    expires = now + timedelta(hours=get_settings().session_ttl_hours)
    db.add(
        UserSession(
            user_id=user.id, token_hash=token_hash(token), csrf_token_hash=token_hash(csrf), expires_at=expires
        )
    )
    db.commit()
    return IssuedSession(token=token, csrf_token=csrf, expires_at=expires)


def create_customer(
    db: Session, *, email: str, password: str, display_name: str, student_number: str, course: str | None
) -> User:
    """Create a self-signed-up student account. Raises ValueError(code) on a duplicate."""
    email = normalize_email(email)
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise ValueError("email_taken")
    if db.scalar(select(User.id).where(User.student_number == student_number)) is not None:
        raise ValueError("student_number_taken")
    user = User(
        email=email,
        password_hash=hash_password(password),
        display_name=display_name.strip(),
        role=UserRole.customer.value,
        student_number=student_number,
        course=(course or "").strip() or None,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # lost a race with an identical sign-up
        db.rollback()
        raise ValueError("email_taken") from exc
    return user


def find_session(db: Session, token: str) -> UserSession | None:
    row = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash(token)))
    if row is None or row.expires_at <= clock.now() or not row.user.is_active:
        return None
    return row


def end_session(db: Session, session: UserSession) -> None:
    db.delete(session)
    db.commit()
