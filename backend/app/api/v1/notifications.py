from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.notify import Notification
from app.models.user import User
from app.services import notification_service as ns


router = APIRouter(prefix="/notifications", tags=["notifications"])


class PrefsIn(BaseModel):
    email_important: bool | None = None
    email_negative: bool | None = None
    inapp_enabled: bool | None = None
    digest: Literal["Off", "Daily", "Weekly"] | None = None


@router.get("")
def list_notifications(
    unread_only: bool = False,
    limit: int = Query(30, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Rows are still created while in-app notifications are off (the digest and
    # alert e-mails use them), so the bell itself must respect the setting.
    if not ns.get_prefs(db, user.id).inapp_enabled:
        return {"items": [], "unread": 0, "inapp_enabled": False}

    query = (
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
    )
    if unread_only:
        query = query.where(Notification.is_read.is_(False))

    items = [
        {
            "id": notification.id,
            "type": notification.type,
            "title": notification.title,
            "body": notification.body,
            "link": notification.link,
            "is_read": notification.is_read,
            "created_at": notification.created_at,
        }
        for notification in db.scalars(query)
    ]

    return {
        "items": items,
        "unread": ns.unread_count(db, user.id),
        "inapp_enabled": True,
    }


@router.post("/{nid}/read")
def read_one(
    nid: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        update(Notification)
        .where(
            Notification.id == nid,
            Notification.user_id == user.id,
        )
        .values(is_read=True)
    )
    db.commit()
    return {"message": "ok"}


@router.post("/read-all")
def read_all(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.execute(
        update(Notification)
        .where(Notification.user_id == user.id)
        .values(is_read=True)
    )
    db.commit()
    return {"message": "ok"}


@router.get("/preferences")
def get_prefs(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = ns.get_prefs(db, user.id)
    return {
        "email_important": prefs.email_important,
        "email_negative": prefs.email_negative,
        "inapp_enabled": prefs.inapp_enabled,
        "digest": prefs.digest,
    }


@router.put("/preferences")
def put_prefs(
    body: PrefsIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prefs = ns.get_prefs(db, user.id)
    for key, value in body.model_dump(exclude_none=True).items():
        setattr(prefs, key, value)

    db.commit()
    return get_prefs(user, db)