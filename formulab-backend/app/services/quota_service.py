import uuid
from sqlalchemy.orm import Session
from app.config import settings
from app.models.user import User
from app.models.submission import Submission
from app.services.time_service import today_local, next_reset_local


def used_today(db: Session, user_id: uuid.UUID) -> int:
    """Intervenciones (envíos a la IA) del día local. Los envíos con error de IA no consumen cuota."""
    return db.query(Submission).filter(
        Submission.user_id == user_id,
        Submission.local_date == today_local(),
        Submission.evaluation_status != "error",
    ).count()


def get_quota(db: Session, user: User) -> dict:
    if user.role == "teacher":
        return {"limit": None, "used": used_today(db, user.id), "remaining": None, "unlimited": True,
                "resets_at": next_reset_local().isoformat(), "timezone": settings.app_timezone}
    limit = settings.daily_submission_limit
    used = used_today(db, user.id)
    return {"limit": limit, "used": used, "remaining": max(0, limit - used), "unlimited": False,
            "resets_at": next_reset_local().isoformat(), "timezone": settings.app_timezone}
