from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import require_role
from app.db.session import get_db
from app.models.profile import ClassificationProfile
from app.models.user import User
from app.schemas.profile import ProfileIn, ReanalyzeIn, TestIn
from app.services import profile_service as ps
from app.models.mail import AnalysisJob


router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("")
def get_profile(
    user: User = Depends(require_role("ClientHead", "DeptHead")),
    db: Session = Depends(get_db),
):
    profile = ps.get_active(db, user.client_id)
    return ps.to_dict(profile) if profile else None


@router.put("")
def save_profile(
    body: ProfileIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    profile = ps.create_version(db, user.client_id, user.id, body)
    return ps.to_dict(profile)


@router.get("/limits")
def profile_limits(
    user: User = Depends(require_role("ClientHead", "DeptHead")),
    db: Session = Depends(get_db),
):
    return {"max_importance_levels": ps.max_importance_levels(db)}


@router.get("/default")
def default_profile(
    user: User = Depends(require_role("ClientHead")),
):
    return ps.default_profile()


@router.get("/versions")
def versions(
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    return ps.list_versions(db, user.client_id)


@router.get("/versions/{version}")
def one_version(
    version: int,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    profile = db.scalar(
        select(ClassificationProfile).where(
            ClassificationProfile.client_id == user.client_id,
            ClassificationProfile.version == version,
        )
    )
    if not profile:
        raise HTTPException(404, "Version not found")
    return ps.to_dict(profile)


@router.post("/versions/{version}/restore")
def restore(
    version: int,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    profile = ps.restore(db, user.client_id, version, user.id)
    return ps.to_dict(profile)


@router.post("/test")
def test_profile(
    body: TestIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    return ps.test_classification(db, user.client_id, body)


@router.get("/department-accuracy")
def department_accuracy(
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    return ps.department_accuracy(db, user.client_id)


@router.post("/calibration/apply")
def apply_department_calibration(
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    return ps.apply_department_calibration(db, user.client_id, user.id)


@router.post("/reanalyze")
def reanalyze(
    body: ReanalyzeIn,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
            return ps.queue_reanalysis(db, user.client_id, user.id, body)

@router.get("/reanalyze/{job_id}")
def reanalysis_status(
    job_id: int,
    user: User = Depends(require_role("ClientHead")),
    db: Session = Depends(get_db),
):
    job = db.get(AnalysisJob, job_id)
    if job is None or job.client_id != user.client_id:
        raise HTTPException(404, "Reanalysis job not found")

    return {
        "job_id": job.id,
        "status": job.status,
        "total": job.total,
        "done": job.done,
        "failed": job.failed,
        "created_at": job.created_at,
        "finished_at": job.finished_at,
    }
