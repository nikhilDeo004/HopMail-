from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_role
from app.db.session import get_db
from app.models.user import User
from app.schemas.client import ClientUpdateIn, DeptIn, MailAccessIn, SetupIn
from app.services import client_service as cs
from app.services.audit_service import audit

router = APIRouter(prefix="/clients", tags=["clients"])


@router.post("/setup", status_code=201)
def setup(
    body: SetupIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    return cs.setup(db, user, body)


@router.get("/me")
def me(
    user: User = Depends(require_role("ClientHead", "DeptHead")),
    db: Session = Depends(get_db),
):
    return cs.client_summary(db, user)


@router.put("/me")
def update_me(
    body: ClientUpdateIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    client = cs.get_client(db, user)
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(client, key, str(value).lower() if key == "general_mail" else value)
    db.commit()
    audit(db, user.id, "client.update", client.id)
    return cs.client_summary(db, user)


@router.put("/me/departments")
def put_departments(
    body: list[DeptIn],
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    cs.update_departments(db, user, body)
    return cs.client_summary(db, user)


@router.put("/me/mail-access")
def mail_access(
    body: MailAccessIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    cs.set_mail_access(db, user, body)
    return {"message": "Saved"}