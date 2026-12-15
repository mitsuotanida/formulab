import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.config import settings
from app.database import get_db, system_context
from app.middleware.auth_middleware import get_user
from app.models.user import User
from app.models.submission import Submission
from app.models.exercise import Exercise
from app.schemas.submission import (
    SubmissionCreate, SubmissionOut, SubmissionPending, SubmissionFeedback,
    FeedbackComponent, BadgeEarned, QuotaOut,
)
from app.services import quota_service, progression_service, submission_service
from app.services.time_service import today_local
from app.utils.tasks import run_task

router = APIRouter(prefix="/submissions", tags=["submissions"])


def _feedback_out(f: dict | None) -> SubmissionFeedback | None:
    if not f:
        return None
    empty = lambda mx: FeedbackComponent(score=0, max=mx, comment="")  # noqa: E731
    return SubmissionFeedback(
        overall=f.get("overall", ""),
        variables=FeedbackComponent(**f["variables"]) if "variables" in f else empty(25),
        objective=FeedbackComponent(**f["objective"]) if "objective" in f else empty(25),
        constraints=FeedbackComponent(**f["constraints"]) if "constraints" in f else empty(40),
        classification=FeedbackComponent(**f["classification"]) if "classification" in f else empty(10),
        hints=f.get("hints", []), strengths=f.get("strengths", []), errors=f.get("errors", []),
        priority_fixes=f.get("priority_fixes", []), next_step=f.get("next_step", ""),
        classification_ok=f.get("classification_ok"),
    )


def _out(sub: Submission, with_feedback: bool = True) -> SubmissionOut:
    meta = sub.ai_meta or {}
    return SubmissionOut(
        id=sub.id, exercise_id=sub.exercise_id, score=sub.score, xp_earned=sub.xp_earned,
        hints_used=sub.hints_used, attempt_number=sub.attempt_number,
        evaluation_status=sub.evaluation_status,
        feedback=_feedback_out(sub.feedback) if with_feedback else None,
        xp_breakdown=meta.get("xp_breakdown"),
        badges_earned=[BadgeEarned(**b) for b in meta.get("badges", [])],
        level_up=meta.get("level_up"), created_at=sub.created_at,
    )


STALE_PENDING_SECONDS = 150


def _expire_if_stale(db: Session, sub: Submission) -> None:
    """Un envío que sigue 'pending' tras 150 s (p. ej. la función se cortó por tiempo) pasa a error y no consume cuota."""
    if sub.evaluation_status != "pending" or not sub.created_at:
        return
    age = (datetime.now(timezone.utc) - sub.created_at).total_seconds()
    if age <= STALE_PENDING_SECONDS:
        return
    empty = {"score": 0, "comment": ""}
    with system_context(db):          # el estudiante no puede modificar envíos; esta corrección es interna
        row = db.query(Submission).filter(Submission.id == sub.id).first()
        if row and row.evaluation_status == "pending":
            row.evaluation_status = "error"
            row.feedback = {
                "overall": "La evaluación tardó demasiado y se canceló. Esta vez NO se descontó de tus intervenciones diarias: intenta nuevamente.",
                "variables": {**empty, "max": 25}, "objective": {**empty, "max": 25},
                "constraints": {**empty, "max": 40}, "classification": {**empty, "max": 10}, "hints": [],
            }
            row.ai_meta = {"error": "timeout"}
            db.commit()
            db.refresh(sub)


@router.get("/quota", response_model=QuotaOut)
def my_quota(user: User = Depends(get_user), db: Session = Depends(get_db)):
    return quota_service.get_quota(db, user)


@router.post("", status_code=202)
def submit_formulation(
    body: SubmissionCreate,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_user),
    db: Session = Depends(get_db),
):
    ex = db.query(Exercise).filter(Exercise.id == body.exercise_id, Exercise.is_active == True).first()  # noqa: E712
    if not ex:
        raise HTTPException(404, "Ejercicio no encontrado")
    if not progression_service.is_unlocked(db, user, ex.difficulty):
        raise HTTPException(403, "Este nivel aún está bloqueado. Aprueba más ejercicios del nivel anterior.")

    # Serializa los envíos del mismo usuario para que la cuota diaria no se pueda saltar con requests simultáneos.
    db.query(User).filter(User.id == user.id).with_for_update().first()
    quota = quota_service.get_quota(db, user)
    if not quota["unlimited"] and quota["remaining"] <= 0:
        raise HTTPException(
            status_code=429,
            detail={"message": f"Llegaste al máximo de {quota['limit']} intervenciones de hoy. Vuelve mañana: tendrás {quota['limit']} nuevas.",
                    "quota": quota},
        )

    previous = db.query(Submission).filter(
        Submission.user_id == user.id, Submission.exercise_id == ex.id, Submission.evaluation_status != "error",
    ).count()
    sub = Submission(
        user_id=user.id, exercise_id=ex.id, content=body.content.strip(),
        hints_used=body.hints_used, time_spent_sec=body.time_spent_sec,
        attempt_number=previous + 1, daily_index=quota["used"] + 1, local_date=today_local(),
        evaluation_status="pending",
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)

    # En Vercel la evaluación se hace antes de responder (60 s máx.); en otros servidores, en segundo plano.
    run_task(background_tasks, submission_service.evaluate_submission, sub.id)

    quota_after = quota_service.get_quota(db, user)
    return SubmissionPending(
        submission_id=sub.id, status="evaluating", poll_url=f"/api/v1/submissions/{sub.id}",
        attempt_number=sub.attempt_number, quota=quota_after,
    )


@router.get("/exercise/{exercise_id}", response_model=list[SubmissionOut])
def get_submissions_for_exercise(exercise_id: uuid.UUID, user: User = Depends(get_user), db: Session = Depends(get_db)):
    subs = db.query(Submission).filter(
        Submission.user_id == user.id, Submission.exercise_id == exercise_id,
    ).order_by(Submission.created_at.desc()).all()
    return [_out(s) for s in subs]


@router.get("/{submission_id}", response_model=SubmissionOut)
def get_submission(submission_id: uuid.UUID, user: User = Depends(get_user), db: Session = Depends(get_db)):
    sub = db.query(Submission).filter(Submission.id == submission_id).first()
    if not sub:
        raise HTTPException(404, "Submission no encontrada")
    if sub.user_id != user.id and user.role != "teacher":
        raise HTTPException(403, "Sin acceso")
    _expire_if_stale(db, sub)
    return _out(sub)
