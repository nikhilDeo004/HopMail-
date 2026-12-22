from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.limiter import limiter
from app.db.session import get_db
from app.models.system import ContactMessage
from app.schemas.email import EmailAddress250
from app.schemas.names import Name100
from app.services.notification_service import admins, notify


router = APIRouter(prefix="/public", tags=["public"])


class ContactIn(BaseModel):
    name: Name100
    email: EmailAddress250
    message: str = Field(min_length=5, max_length=2000)
    kind: Literal["contact", "newsletter"] = "contact"


@router.post("/contact")
@limiter.limit("5/hour")
def contact(
    request: Request,
    body: ContactIn,
    db: Session = Depends(get_db),
):
    # Every website message is saved so admins can read it on the
    # Admin -> Messages page, even if the e-mail copy cannot be delivered.
    item = ContactMessage(
        kind=body.kind,
        name=body.name.strip(),
        email=str(body.email).strip().lower(),
        message=body.message.strip(),
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    is_newsletter = body.kind == "newsletter"
    title = (
        f"Newsletter sign-up: {item.email}"
        if is_newsletter
        else f"New message from {item.name}"
    )
    # In-app notification for every active admin, plus a tracked e-mail copy
    # (sent by the worker with retries, visible under Failed alerts).
    notify(
        db,
        [admin.id for admin in admins(db)],
        "ContactMessage",
        title,
        body=item.message[:300],
        link=f"/admin/messages?open={item.id}",
        email_text=(
            f"From: {item.name} <{item.email}>\n\n{item.message}\n\n"
            "Read and reply in HopMail under Admin → Messages."
        ),
    )
    return {"message": "Thank you. We will reply soon.", "id": item.id}
