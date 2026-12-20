from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import security as sec
from app.core.config import settings
from app.db.types import utcnow
from app.models.client import Client, Department, DeptHeadInvite
from app.models.user import User
from app.schemas.team import CreateDepartmentInviteIn
from app.services import auth_service, mailer
from app.services.audit_service import audit


def _dept_of(db: Session, head: User, department_id: int) -> Department:
    department = db.get(Department, department_id)

    if (
        not department
        or department.client_id != head.client_id
        or not department.is_active
    ):
        raise HTTPException(404, "Department not found")

    return department


def invite(
    db: Session,
    head: User,
    email: str,
    name: str | None,
    department_id: int,
) -> dict:
    department = _dept_of(db, head, department_id)
    email = email.strip().lower()

    if department.head_user_id:
        raise HTTPException(409, "This department already has a head")

    if auth_service.get_user_by_email(db, email):
        raise HTTPException(409, "This email already has an account")

    now = utcnow()
    pending_invites = db.scalars(
        select(DeptHeadInvite).where(
            DeptHeadInvite.client_id == head.client_id,
            func.lower(DeptHeadInvite.email) == email,
            DeptHeadInvite.status == "Pending",
        )
    )

    for pending in pending_invites:
        if pending.expires_at > now and pending.department_id != department.id:
            raise HTTPException(
                409,
                "This email already has a pending invitation for another department",
            )
        pending.status = "Revoked"

    raw_token = sec.new_token()
    invite_record = DeptHeadInvite(
        client_id=head.client_id,
        department_id=department.id,
        email=email,
        name=name.strip() if name and name.strip() else None,
        token_hash=sec.sha256(raw_token),
        invited_by=head.id,
        expires_at=now + timedelta(days=7),
    )
    db.add(invite_record)
    db.commit()
    db.refresh(invite_record)

    client = db.get(Client, head.client_id)
    if client is None:
        raise HTTPException(404, "Company not found")

    invite_url = f"{settings.FRONTEND_URL}/accept-invite?token={raw_token}"
    sent = mailer.send_invite(
        email,
        client.company_name,
        department.name,
        invite_url,
    )

    if not sent:
        invite_record.status = "Revoked"
        db.commit()
        audit(
            db,
            head.id,
            "depthead.invite_delivery_failed",
            head.client_id,
            "dept_head_invites",
            invite_record.id,
            new={"email": email},
        )
        raise HTTPException(
            502,
            "The invitation email could not be delivered. Please try again.",
        )

    audit(
        db,
        head.id,
        "depthead.invite",
        head.client_id,
        "dept_head_invites",
        invite_record.id,
        new={"email": email},
    )

    return {
        "id": invite_record.id,
        "email": email,
        "department_id": department.id,
        "status": "Pending",
    }



def create_department_and_invite(
    db: Session,
    head: User,
    body: CreateDepartmentInviteIn,
) -> dict:
    """Create a department and its head invitation in one API operation."""
    client = db.get(Client, head.client_id) if head.client_id else None
    if client is None:
        raise HTTPException(404, "Company not found")

    name = body.name.strip()
    department_mail = str(body.dept_mail).strip().lower()
    head_email = str(body.head_email).strip().lower()

    if len(name) < 2:
        raise HTTPException(422, "Department name must contain at least 2 characters")

    departments = list(
        db.scalars(select(Department).where(Department.client_id == client.id))
    )
    active_count = sum(1 for department in departments if department.is_active)
    if active_count >= 20:
        raise HTTPException(422, "A company can have at most 20 departments")

    normalized_name = name.casefold()
    normalized_department_mail = department_mail.casefold()
    if any(
        department.name.strip().casefold() == normalized_name
        for department in departments
    ):
        raise HTTPException(409, "A department with this name already exists")

    if (client.general_mail or "").strip().casefold() == normalized_department_mail:
        raise HTTPException(
            422,
            "A department forwarding email cannot match the monitored general inbox",
        )

    if any(
        department.is_active
        and department.dept_mail.strip().casefold() == normalized_department_mail
        for department in departments
    ):
        raise HTTPException(
            409,
            "Another active department already uses this forwarding email",
        )

    department = Department(
        client_id=client.id,
        name=name,
        description=(
            body.description.strip()
            if body.description and body.description.strip()
            else None
        ),
        dept_mail=department_mail,
        routing_keywords=body.routing_keywords,
    )
    db.add(department)
    db.flush()

    try:
        invitation = invite(
            db,
            head,
            head_email,
            body.head_name,
            department.id,
        )
    except HTTPException as exc:
        if exc.status_code == 502:
            # The department and invite record were committed before delivery.
            audit(
                db,
                head.id,
                "department.create",
                client.id,
                "departments",
                department.id,
                new={"name": name, "dept_mail": department_mail},
            )
            raise HTTPException(
                502,
                "Department was created, but the invitation email could not be delivered. The department remains saved; you can invite its head from the team page.",
            ) from exc
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    audit(
        db,
        head.id,
        "department.create",
        client.id,
        "departments",
        department.id,
        new={"name": name, "dept_mail": department_mail},
    )
    return {
        "department": {
            "id": department.id,
            "name": department.name,
            "description": department.description,
            "dept_mail": department.dept_mail,
            "routing_keywords": department.routing_keywords or [],
        },
        "invitation": invitation,
    }

def _find_invite(db: Session, raw: str) -> DeptHeadInvite:
    invite_record = db.scalar(
        select(DeptHeadInvite).where(
            DeptHeadInvite.token_hash == sec.sha256(raw)
        )
    )

    if (
        not invite_record
        or invite_record.status != "Pending"
        or invite_record.expires_at < utcnow()
    ):
        raise HTTPException(400, "This invite link is invalid or expired")

    client = db.get(Client, invite_record.client_id)
    department = db.get(Department, invite_record.department_id)

    if (
        client is None
        or client.status != "Active"
        or department is None
        or not department.is_active
        or department.client_id != invite_record.client_id
    ):
        raise HTTPException(
            409,
            "This invitation is no longer available. Contact the company head.",
        )

    return invite_record


def invite_info(db: Session, raw: str) -> dict:
    invite_record = _find_invite(db, raw)
    client = db.get(Client, invite_record.client_id)
    department = db.get(Department, invite_record.department_id)

    return {
        "email": invite_record.email,
        "name": invite_record.name,
        "company_name": client.company_name,
        "department_name": department.name,
    }


def accept(db: Session, raw: str, name: str, password: str) -> User:
    invite_record = _find_invite(db, raw)
    department = db.get(Department, invite_record.department_id)

    if department is None:
        raise HTTPException(409, "This department is no longer available")

    if department.head_user_id:
        raise HTTPException(409, "This department already has a head")

    if auth_service.get_user_by_email(db, invite_record.email):
        raise HTTPException(409, "This email already has an account")

    user = User(
        name=name.strip(),
        email=invite_record.email,
        password_hash=sec.hash_password(password),
        role="DeptHead",
        client_id=invite_record.client_id,
        department_id=department.id,
        is_verified=True,
        is_active=True,
    )
    db.add(user)
    db.flush()

    department.head_user_id = user.id
    invite_record.status = "Accepted"
    invite_record.accepted_at = utcnow()
    db.commit()
    db.refresh(user)

    audit(
        db,
        user.id,
        "depthead.accept",
        invite_record.client_id,
        "users",
        user.id,
    )
    return user


def list_team(db: Session, head: User) -> dict:
    head_users = db.scalars(
        select(User).where(
            User.client_id == head.client_id,
            User.role == "DeptHead",
            ~User.email.like("removed-%"),
        )
    )

    heads = []
    for user in head_users:
        department = (
            db.get(Department, user.department_id)
            if user.department_id
            else None
        )
        heads.append(
            {
                "id": user.id,
                "name": user.name,
                "email": user.email,
                "is_active": user.is_active,
                "department_id": user.department_id,
                "department_name": department.name if department else None,
                "last_login_at": user.last_login_at,
            }
        )

    invites = []
    pending_invites = db.scalars(
        select(DeptHeadInvite).where(
            DeptHeadInvite.client_id == head.client_id,
            DeptHeadInvite.status == "Pending",
        )
    )

    for invite_record in pending_invites:
        department = db.get(Department, invite_record.department_id)
        invites.append(
            {
                "id": invite_record.id,
                "email": invite_record.email,
                "department_id": invite_record.department_id,
                "department_name": department.name if department else None,
                "expires_at": invite_record.expires_at,
            }
        )

    return {"heads": heads, "invites": invites}


def _my_head(db: Session, head: User, user_id: int) -> User:
    user = db.get(User, user_id)

    if (
        not user
        or user.role != "DeptHead"
        or user.client_id != head.client_id
    ):
        raise HTTPException(404, "Not found")

    return user


def update_head(
    db: Session,
    head: User,
    user_id: int,
    is_active: bool | None,
    department_id: int | None,
) -> dict:
    user = _my_head(db, head, user_id)

    if is_active is not None:
        user.is_active = is_active
        if not is_active:
            auth_service.revoke_all_refresh(db, user.id)

    if department_id is not None and department_id != user.department_id:
        new_department = _dept_of(db, head, department_id)

        if new_department.head_user_id:
            raise HTTPException(409, "Target department already has a head")

        old_department = (
            db.get(Department, user.department_id)
            if user.department_id
            else None
        )
        if old_department:
            old_department.head_user_id = None

        new_department.head_user_id = user.id
        user.department_id = new_department.id

    db.commit()
    audit(
        db,
        head.id,
        "depthead.update",
        head.client_id,
        "users",
        user.id,
        new={"is_active": is_active, "department_id": department_id},
    )

    return {
        "id": user.id,
        "is_active": user.is_active,
        "department_id": user.department_id,
    }


def remove_head(db: Session, head: User, user_id: int) -> None:
    user = _my_head(db, head, user_id)
    department = (
        db.get(Department, user.department_id)
        if user.department_id
        else None
    )

    if department:
        department.head_user_id = None

    auth_service.revoke_all_refresh(db, user.id)
    user.is_active = False
    user.department_id = None
    user.email = f"removed-{user.id}-{user.email}"[:150]

    db.commit()
    audit(db, head.id, "depthead.remove", head.client_id, "users", user.id)
