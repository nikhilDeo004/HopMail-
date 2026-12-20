from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.limiter import limiter
from app.db.session import get_db
from app.models.user import User
from app.schemas import auth as s
from app.services import auth_service, mailer, otp_service, team_service

router = APIRouter(prefix="/auth", tags=["auth"])
OK = {"message": "ok"}


def _ua(request: Request):
    return request.headers.get("user-agent"), (
        request.client.host if request.client else None
    )


@router.post("/signup", status_code=201)
@limiter.limit("10/hour")
def signup(
    request: Request,
    body: s.SignupIn,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = auth_service.create_client_head(
        db, body.name, body.company_name, body.email, body.password
    )
    code = otp_service.issue_otp(db, user)
    bg.add_task(mailer.send_otp, user.email, code)
    return {"message": "Account created. We sent a 6-digit code to your email."}


@router.post("/verify-otp")
@limiter.limit("20/hour")
def verify_otp(
    request: Request,
    body: s.VerifyOtpIn,
    db: Session = Depends(get_db),
):
    user = auth_service.get_user_by_email(db, body.email)
    if not user:
        # Same answer as a wrong code, so the page does not report success.
        raise HTTPException(400, "Wrong code")
    if not user.is_verified:
        otp_service.check_otp(db, user, body.code)
    return {"verified": True}


@router.post("/resend-otp")
@limiter.limit("5/hour")
def resend_otp(
    request: Request,
    body: s.EmailIn,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = auth_service.get_user_by_email(db, body.email)
    if user and not user.is_verified:
        bg.add_task(mailer.send_otp, user.email, otp_service.issue_otp(db, user))
    return OK


@router.post("/login", response_model=s.TokenOut)
@limiter.limit("20/minute")
def login(
    request: Request,
    body: s.LoginIn,
    db: Session = Depends(get_db),
):
    user = auth_service.authenticate(db, body.email, body.password)
    ua, ip = _ua(request)
    return auth_service.issue_tokens(db, user, ua, ip)


@router.post("/refresh", response_model=s.TokenOut)
def refresh(
    request: Request,
    body: s.RefreshIn,
    db: Session = Depends(get_db),
):
    ua, ip = _ua(request)
    return auth_service.rotate_refresh(db, body.refresh_token, ua, ip)


@router.post("/logout")
def logout(body: s.LogoutIn, db: Session = Depends(get_db)):
    auth_service.revoke_refresh(db, body.refresh_token)
    return OK


@router.post("/forgot-password")
@limiter.limit("5/hour")
def forgot_password(
    request: Request,
    body: s.ForgotIn,
    bg: BackgroundTasks,
    db: Session = Depends(get_db),
):
    user = auth_service.get_user_by_email(db, body.email)
    if user and user.is_verified and user.is_active:
        raw = auth_service.create_reset_token(db, user)
        bg.add_task(
            mailer.send_reset,
            user.email,
            f"{settings.FRONTEND_URL}/reset-password?token={raw}",
        )
    return {"message": "If this email exists, a reset link was sent."}


@router.post("/reset-password")
def reset_password(body: s.ResetIn, db: Session = Depends(get_db)):
    auth_service.reset_password(db, body.token, body.new_password)
    return {"message": "Password changed. You can sign in now."}


@router.get("/me", response_model=s.UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return auth_service.user_out(db, user)


@router.post("/change-password")
def change_password(
    body: s.ChangePasswordIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.change_password(db, user, body.old_password, body.new_password)
    return {"message": "Password changed"}


@router.post("/tutorial-seen")
def tutorial_seen(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.tutorial_seen = True
    db.commit()
    return OK


@router.put("/theme-preference")
def save_theme_preference(
    body: s.ThemePreferenceIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.theme_preference = body.preference
    db.commit()
    db.refresh(user)
    return auth_service.user_out(db, user)


@router.get("/invite-info")
def invite_info(token: str, db: Session = Depends(get_db)):
    return team_service.invite_info(db, token)


@router.post("/accept-invite", response_model=s.TokenOut)
def accept_invite(
    request: Request,
    body: s.AcceptInviteIn,
    db: Session = Depends(get_db),
):
    user = team_service.accept(db, body.token, body.name, body.password)
    ua, ip = _ua(request)
    return auth_service.issue_tokens(db, user, ua, ip)
