from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.types import utcnow
from app.models.client import AccessRequest, Client, Department
from app.models.user import User
from app.services import notification_service as notif
from app.services.audit_service import audit


def list_requests(db: Session, status: str | None = "Pending") -> list[dict]:
    query = (
        select(AccessRequest, Client)
        .join(Client, Client.id == AccessRequest.client_id)
        .order_by(AccessRequest.requested_at)
    )
    if status:
        query = query.where(AccessRequest.status == status)

    output = []
    for request, client in db.execute(query).all():
        departments = db.scalars(
            select(Department).where(
                Department.client_id == client.id,
                Department.is_active.is_(True),
            )
        )
        output.append(
            {
                "id": request.id,
                "client_id": client.id,
                "company_name": client.company_name,
                "main_mail": client.main_mail,
                "general_mail": client.general_mail,
                "mail_provider": client.mail_provider,
                "mail_connected": bool(client.mail_token_enc),
                "status": request.status,
                "requested_at": request.requested_at,
                "note": request.note,
                "departments": [
                    {"name": department.name, "dept_mail": department.dept_mail}
                    for department in departments
                ],
            }
        )
    return output


def decide(
    db: Session,
    request_id: int,
    admin: User,
    approve: bool,
    note: str | None,
) -> dict:
    request = db.get(AccessRequest, request_id)
    if not request:
        raise HTTPException(404, "Request not found")
    if request.status != "Pending":
        raise HTTPException(409, "Already decided")

    client = db.get(Client, request.client_id)
    if approve and not client.mail_token_enc:
        raise HTTPException(
            409, "The client has not connected the mailbox yet"
        )

    request.status = "Active" if approve else "Denied"
    request.decided_by = admin.id
    request.decided_at = utcnow()
    request.note = note
    client.status = request.status
    db.commit()

    head = db.get(User, client.head_user_id)
    decision_title = (
        "Your HopMail account is approved"
        if approve
        else "Your HopMail request was not approved"
    )
    decision_body = (
        f"Good news. {client.company_name} is now Active."
        if approve
        else f"Your request for {client.company_name} was denied. "
        f"Reason: {note or 'Not given'}"
    )
    notif.notify(
        db,
        [head.id],
        "AccessDecision",
        decision_title,
        decision_body,
        link="/signin" if approve else "/status",
        client_id=client.id,
        email_text=decision_body,
    )
    audit(
        db,
        admin.id,
        "request.approve" if approve else "request.reject",
        client.id,
        "access_requests",
        request.id,
        new={"note": note},
    )
    return {"status": request.status}


def set_client_access(
    db: Session,
    admin: User,
    client_id: int,
    status: str,
) -> dict:
    if status not in ("Active", "Suspended", "Denied"):
        raise HTTPException(422, "Status must be Active, Suspended or Denied")

    client = db.get(Client, client_id)
    if not client:
        raise HTTPException(404, "Client not found")

    # Pending clients use the same workflow as Access requests.
    if client.status == "Pending":
        if status == "Suspended":
            raise HTTPException(
                422, "A pending client can only be activated or denied"
            )
        request = db.scalar(
            select(AccessRequest).where(
                AccessRequest.client_id == client_id,
                AccessRequest.status == "Pending",
            )
        )
        if request is None:
            raise HTTPException(409, "No pending access request was found")
        return decide(db, request.id, admin, status == "Active", None)
    if status == "Active" and not client.mail_token_enc:
        raise HTTPException(
            409, "The client has not connected the mailbox yet"
        )



    old_status = client.status
    client.status = status
    db.commit()
    audit(
        db,
        admin.id,
        "client.access",
        client_id,
        "clients",
        client_id,
        old={"status": old_status},
        new={"status": status},
    )
    return {"status": status}
