from fastapi import HTTPException
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.models.client import AccessRequest, Client, Department, DeptHeadInvite
from app.models.mail import AnalysisJob, EmailLog, EmailUserState, MailFeedback
from app.models.notify import Notification, NotificationPrefs
from app.models.profile import ClassificationProfile, ImportanceLevel
from app.models.system import LlmUsageLog, MailDailyStat, ReportExport
from app.models.user import PasswordResetToken, RefreshToken, User
from app.schemas.client import DeptIn, MailAccessIn, SetupIn
from app.services import notification_service as notif
from app.services import profile_service
from app.services.audit_service import audit


def remove_client(db: Session, admin: User, client_id: int) -> None:
    """Permanently remove a client and its tenant data, then record the action."""
    client = db.get(Client, client_id)
    if client is None:
        raise HTTPException(404, "Client not found")

    user_ids = list(
        db.scalars(select(User.id).where(User.client_id == client_id))
    )
    profile_ids = list(
        db.scalars(
            select(ClassificationProfile.id).where(
                ClassificationProfile.client_id == client_id
            )
        )
    )
    department_ids = list(
        db.scalars(select(Department.id).where(Department.client_id == client_id))
    )

    # Remove records that point to client users or mail before their parents.
    db.execute(
        delete(EmailUserState).where(
            EmailUserState.email_log_id.in_(
                select(EmailLog.id).where(EmailLog.client_id == client_id)
            )
        )
    )
    db.execute(
        delete(MailFeedback).where(MailFeedback.client_id == client_id)
    )
    db.execute(delete(AnalysisJob).where(AnalysisJob.client_id == client_id))
    db.execute(delete(DeptHeadInvite).where(DeptHeadInvite.client_id == client_id))
    db.execute(delete(AccessRequest).where(AccessRequest.client_id == client_id))
    notification_conditions = [Notification.client_id == client_id]
    export_conditions = [ReportExport.client_id == client_id]
    if user_ids:
        notification_conditions.append(Notification.user_id.in_(user_ids))
        export_conditions.append(ReportExport.user_id.in_(user_ids))
    db.execute(
        delete(Notification).where(or_(*notification_conditions))
    )
    db.execute(delete(LlmUsageLog).where(LlmUsageLog.client_id == client_id))
    db.execute(delete(MailDailyStat).where(MailDailyStat.client_id == client_id))
    db.execute(
        delete(ReportExport).where(or_(*export_conditions))
    )
    db.execute(delete(EmailLog).where(EmailLog.client_id == client_id))

    if user_ids:
        db.execute(
            delete(PasswordResetToken).where(
                PasswordResetToken.user_id.in_(user_ids)
            )
        )
        db.execute(delete(RefreshToken).where(RefreshToken.user_id.in_(user_ids)))
        db.execute(
            delete(NotificationPrefs).where(NotificationPrefs.user_id.in_(user_ids))
        )

    if profile_ids:
        db.execute(
            delete(ImportanceLevel).where(ImportanceLevel.profile_id.in_(profile_ids))
        )
        db.execute(
            delete(ClassificationProfile).where(
                ClassificationProfile.id.in_(profile_ids)
            )
        )

    # Client users reference departments; clear those links before deleting them.
    if user_ids:
        db.execute(delete(User).where(User.id.in_(user_ids)))
    if department_ids:
        db.execute(delete(Department).where(Department.id.in_(department_ids)))

    company_name = client.company_name
    db.delete(client)
    db.commit()
    audit(
        db,
        admin.id,
        "client.remove",
        client_id,
        "client",
        client_id,
        old={"company_name": company_name},
        new={"removed": True},
    )


def get_client(db: Session, user: User) -> Client:
    client = db.get(Client, user.client_id) if user.client_id else None
    if not client:
        raise HTTPException(404, "Company not found")
    return client


def _validate_departments(
    items: list[DeptIn],
    general_mail: str | None = None,
) -> None:
    if not items:
        raise HTTPException(422, "At least one department is required")
    if len(items) > 20:
        raise HTTPException(422, "A company can have at most 20 departments")

    seen_names: set[str] = set()
    seen_emails: set[str] = set()
    normalized_general_mail = (general_mail or "").strip().casefold()

    for item in items:
        name = item.name.strip().casefold()
        dept_mail = item.dept_mail.strip().casefold()

        if not name:
            raise HTTPException(422, "Department name cannot be empty")

        if not dept_mail:
            raise HTTPException(422, "Department forwarding email cannot be empty")

        if name in seen_names:
            raise HTTPException(422, f"Duplicate department name: {item.name}")

        if dept_mail in seen_emails:
            raise HTTPException(
                422,
                f"Multiple departments use the forwarding address: {item.dept_mail}",
            )

        if normalized_general_mail and dept_mail == normalized_general_mail:
            raise HTTPException(
                422,
                "A department forwarding email cannot match the monitored general inbox",
            )

        seen_names.add(name)
        seen_emails.add(dept_mail)


def setup(db: Session, user: User, data: SetupIn) -> dict:
    client = get_client(db, user)
    existing = db.scalar(
        select(AccessRequest).where(AccessRequest.client_id == client.id)
    )

    if client.status in ("Active", "Suspended") or (
        existing and client.status == "Pending"
    ):
        raise HTTPException(409, "Setup already submitted")

    _validate_departments(data.departments, data.general_mail)

    client.general_mail = data.general_mail.strip().lower()
    client.mail_provider = data.mail_provider
    client.status = "Pending"

    for department in data.departments:
        _upsert_department(db, client, department)

    profile = data.profile or profile_service.default_profile()
    profile_service.create_version(db, client.id, user.id, profile)

    db.add(AccessRequest(client_id=client.id, status="Pending"))
    db.commit()

    notif.notify(
        db,
        [admin.id for admin in notif.admins(db)],
        "RequestPending",
        f"New request: {client.company_name}",
        "A company finished setup and waits for approval.",
        link="/admin/requests",
        email_text=f"{client.company_name} is waiting for approval.",
    )
    audit(db, user.id, "client.setup", client.id)

    return {"status": "Pending"}


def _upsert_department(
    db: Session,
    client: Client,
    data: DeptIn,
) -> Department:
    name = data.name.strip()
    dept_mail = data.dept_mail.strip().lower()
    department = db.get(Department, data.id) if data.id else None

    if department is None:
        department = db.scalar(
            select(Department).where(
                Department.client_id == client.id,
                Department.name == name,
            )
        )

    if department and department.client_id != client.id:
        raise HTTPException(404, "Department not found")

    if department is None:
        department = Department(
            client_id=client.id,
            name=name,
            dept_mail=dept_mail,
            description=data.description,
            routing_keywords=data.routing_keywords,
        )
        db.add(department)
    else:
        department.name = name
        department.dept_mail = dept_mail
        department.description = data.description
        department.routing_keywords = data.routing_keywords
        department.is_active = True

    db.flush()
    return department


def update_departments(
    db: Session,
    user: User,
    items: list[DeptIn],
) -> list[Department]:
    client = get_client(db, user)
    _validate_departments(items, client.general_mail)

    incoming_ids = {item.id for item in items if item.id is not None}
    incoming_names = {item.name.strip().casefold() for item in items}

    existing_departments = list(
        db.scalars(
            select(Department).where(Department.client_id == client.id)
        )
    )

    # Check before changing anything, so a rejected update leaves the database unchanged.
    for department in existing_departments:
        is_incoming = (
            department.id in incoming_ids
            or department.name.strip().casefold() in incoming_names
        )
        if is_incoming:
            continue

        if department.head_user_id:
            raise HTTPException(
                409,
                f"Remove the head of {department.name} before deactivating it",
            )

        pending_invite_id = db.scalar(
            select(DeptHeadInvite.id).where(
                DeptHeadInvite.department_id == department.id,
                DeptHeadInvite.status == "Pending",
            )
        )
        if pending_invite_id:
            raise HTTPException(
                409,
                f"Revoke the pending invitation for {department.name} before deactivating it",
            )

    keep_ids = [
        _upsert_department(db, client, department).id
        for department in items
    ]

    for department in existing_departments:
        if department.id not in keep_ids:
            department.is_active = False

    db.commit()
    audit(db, user.id, "departments.update", client.id)

    return list(
        db.scalars(
            select(Department).where(
                Department.client_id == client.id,
                Department.is_active.is_(True),
            )
        )
    )


def set_mail_access(
    db: Session,
    user: User,
    data: MailAccessIn,
) -> None:
    client = get_client(db, user)
    client.mail_provider = data.provider
    client.last_error = None
    db.commit()
    audit(db, user.id, "mail_access.update", client.id)


def client_summary(db: Session, user: User) -> dict:
    client = get_client(db, user)
    query = select(Department).where(
        Department.client_id == client.id,
        Department.is_active.is_(True),
    )

    if user.role == "DeptHead":
        query = query.where(Department.id == user.department_id)

    departments = []

    for department in db.scalars(query.order_by(Department.name)):
        head = (
            db.get(User, department.head_user_id)
            if department.head_user_id
            else None
        )
        departments.append(
            {
                "id": department.id,
                "name": department.name,
                "description": department.description,
                "routing_keywords": department.routing_keywords or [],
                "dept_mail": department.dept_mail,
                "head": (
                    {"id": head.id, "name": head.name, "email": head.email}
                    if head
                    else None
                ),
            }
        )

    return {
        "id": client.id,
        "company_name": client.company_name,
        "main_mail": client.main_mail,
        "general_mail": client.general_mail,
        "status": client.status,
        "mail_provider": client.mail_provider,
        "mail_connected": bool(client.mail_token_enc),
        "timezone": client.timezone,
        "last_polled_at": client.last_polled_at,
        "last_error": client.last_error,
        "departments": departments,
    }
