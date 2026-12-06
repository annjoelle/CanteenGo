"""POST /auth/login, GET /auth/me, POST /auth/logout (PRD §10)."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from app.auth import service
from app.auth.schemas import AssignedStall, LoginRequest, SessionOut, SignupRequest, UserOut
from app.config import get_settings
from app.deps import DB, CurrentSession, WriteSession, check_origin
from app.errors import ApiError
from app.models import Stall, StaffAssignment, User

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(db, user: User) -> UserOut:
    stalls = db.scalars(
        select(Stall)
        .join(StaffAssignment, StaffAssignment.stall_id == Stall.id)
        .where(StaffAssignment.user_id == user.id, StaffAssignment.is_active.is_(True))
        .order_by(Stall.name)
    ).all()
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        role=user.role,
        course=user.course,
        stalls=[AssignedStall(id=s.id, slug=s.slug, name=s.name) for s in stalls],
    )


def _start_session(db, user: User, response: Response) -> SessionOut:
    issued = service.create_session(db, user)
    s = get_settings()
    max_age = s.session_ttl_hours * 3600
    response.set_cookie(
        s.session_cookie_name, issued.token, max_age=max_age, httponly=True,
        secure=s.cookie_secure, samesite="lax", path="/",
    )
    response.set_cookie(
        s.csrf_cookie_name, issued.csrf_token, max_age=max_age, httponly=False,
        secure=s.cookie_secure, samesite="lax", path="/",
    )
    return SessionOut(user=_user_out(db, user), csrf_token=issued.csrf_token)


@router.post("/login", response_model=SessionOut, dependencies=[Depends(check_origin)])
def login(body: LoginRequest, response: Response, db: DB) -> SessionOut:
    user = service.authenticate(db, body.email, body.password)
    if user is None:
        raise ApiError(401, "invalid_credentials", "That email and password don't match an account.")
    return _start_session(db, user, response)


_SIGNUP_CONFLICTS = {
    "email_taken": ("email", "An account already uses that email. Try logging in instead."),
    "student_number_taken": ("student_number", "An account already uses that student ID number."),
}


@router.post("/signup", response_model=SessionOut, status_code=201, dependencies=[Depends(check_origin)])
def signup(body: SignupRequest, response: Response, db: DB) -> SessionOut:
    """Student self sign-up. Signs the new account in."""
    try:
        user = service.create_customer(
            db,
            email=body.email,
            password=body.password,
            display_name=body.display_name,
            student_number=body.student_number,
            course=body.course,
        )
    except ValueError as exc:
        field, message = _SIGNUP_CONFLICTS[str(exc)]
        raise ApiError(409, str(exc), message, [{"field": field, "message": message}]) from exc
    return _start_session(db, user, response)


@router.get("/me", response_model=SessionOut)
def me(session: CurrentSession, db: DB) -> SessionOut:
    return SessionOut(user=_user_out(db, session.user))


@router.post("/logout", status_code=204)
def logout(session: WriteSession, response: Response, db: DB) -> Response:
    service.end_session(db, session)
    s = get_settings()
    response.delete_cookie(s.session_cookie_name, path="/")
    response.delete_cookie(s.csrf_cookie_name, path="/")
    response.status_code = 204
    return response
