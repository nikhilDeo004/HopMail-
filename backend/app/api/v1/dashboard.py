from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_scope, require_role
from app.core.scope import Scope
from app.db.session import get_db
from app.services import analytics_service as an


router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "",
    dependencies=[Depends(require_role("ClientHead", "DeptHead"))],
)
def dashboard(
    date_from: date | None = None,
    date_to: date | None = None,
    scope: Scope = Depends(get_scope),
    db: Session = Depends(get_db),
):
    return an.dashboard(db, scope, date_from, date_to)