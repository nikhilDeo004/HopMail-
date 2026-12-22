from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_scope, require_role
from app.core.scope import Scope
from app.db.session import get_db
from app.models.user import User
from app.schemas.mail import FeedbackIn, MailFilter, StateIn
from app.services import mail_service as ms

router = APIRouter(prefix="/mails", tags=["mails"])
Who = Depends(require_role("ClientHead", "DeptHead"))


@router.get("")
def list_mails(
    f: MailFilter = Depends(),
    user: User = Who,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.list_mails(db, user, scope, f)


@router.get("/{mail_id}")
def detail(
    mail_id: int,
    user: User = Who,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.get_mail(db, user, scope, mail_id)


@router.patch("/{mail_id}/feedback")
def feedback(
    mail_id: int,
    body: FeedbackIn,
    user: User = Who,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.feedback(db, user, scope, mail_id, body)


@router.post("/{mail_id}/confirm-department")
def confirm_department(
    mail_id: int,
    user: User = Depends(require_role("ClientHead")),
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.confirm_department(db, user, scope, mail_id)


@router.patch("/{mail_id}/state")
def state(
    mail_id: int,
    body: StateIn,
    user: User = Who,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.set_state(db, user, scope, mail_id, body)


@router.post("/{mail_id}/retry-forward")
def retry_forward(
    mail_id: int,
    user: User = Depends(require_role("ClientHead")),
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.retry_forwarding(db, user, scope, mail_id)


@router.get("/{mail_id}/gmail-link")
def gmail_link(
    mail_id: int,
    user: User = Who,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return ms.gmail_link(db, user, scope, mail_id)
