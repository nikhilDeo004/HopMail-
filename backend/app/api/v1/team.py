from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import require_active_client, require_role
from app.db.session import get_db
from app.models.user import User
from app.schemas.team import CreateDepartmentInviteIn, HeadUpdateIn, InviteIn
from app.services import team_service as ts

# A Pending, Denied or Suspended company can't manage its team: invitations
# could never be accepted (accepting needs an Active company), so none are sent.
router = APIRouter(
    prefix="/team",
    tags=["team"],
    dependencies=[Depends(require_active_client)],
)
Head = Depends(require_role("ClientHead"))


@router.get("/dept-heads")
def list_heads(head: User = Head, db: Session = Depends(get_db)):
    return ts.list_team(db, head)



@router.post("/departments/invite", status_code=201)
def create_department_and_invite(
    body: CreateDepartmentInviteIn,
    head: User = Head,
    db: Session = Depends(get_db),
):
    return ts.create_department_and_invite(db, head, body)

@router.post("/dept-heads", status_code=201)
def invite(body: InviteIn, head: User = Head, db: Session = Depends(get_db)):
    return ts.invite(db, head, body.email, body.name, body.department_id)


@router.patch("/dept-heads/{uid}")
def update(uid: int, body: HeadUpdateIn, head: User = Head, db: Session = Depends(get_db)):
    return ts.update_head(db, head, uid, body.is_active, body.department_id)


@router.delete("/dept-heads/{uid}", status_code=204)
def remove(uid: int, head: User = Head, db: Session = Depends(get_db)):
    ts.remove_head(db, head, uid)


@router.post("/invites/{iid}/revoke")
def revoke_invite(iid: int, head: User = Head, db: Session = Depends(get_db)):
    from app.models.client import DeptHeadInvite

    inv = db.get(DeptHeadInvite, iid)
    if inv and inv.client_id == head.client_id and inv.status == "Pending":
        inv.status = "Revoked"
        db.commit()

    return {"message": "ok"}