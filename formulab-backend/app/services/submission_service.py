"""Evaluación de un envío: IA + puntaje + XP + racha + insignias + seguimiento de RA."""
import uuid
from sqlalchemy.orm import Session
from app.database import SessionLocal, set_rls_context
from app.models.user import User
from app.models.submission import Submission
from app.models.exercise import Exercise
from app.services import ai_service, exercise_service
from app.services.gamification_service import (
    update_streak, calculate_xp, apply_xp_and_level, check_badges,
)
from app.services.ra_service import update_ra_tracking
from app.services.progression_service import TIER_LABELS
from app.services.time_service import today_local


def previous_completed(db: Session, sub: Submission) -> list[Submission]:
    return (
        db.query(Submission)
        .filter(
            Submission.user_id == sub.user_id, Submission.exercise_id == sub.exercise_id,
            Submission.evaluation_status == "complete", Submission.id != sub.id,
            Submission.created_at < sub.created_at,
        )
        .order_by(Submission.created_at).all()
    )


def _fail(submission_id: uuid.UUID, message: str) -> None:
    db = SessionLocal()
    try:
        set_rls_context(db, None, "system")
        sub = db.query(Submission).filter(Submission.id == submission_id).first()
        if sub:
            empty = {"score": 0, "max": 0, "comment": ""}
            sub.evaluation_status = "error"
            sub.feedback = {
                "overall": "No pudimos evaluar tu envío por un problema técnico. Esta vez NO se descontó de tus intervenciones diarias: intenta nuevamente.",
                "variables": {**empty, "max": 25}, "objective": {**empty, "max": 25},
                "constraints": {**empty, "max": 40}, "classification": {**empty, "max": 10}, "hints": [],
            }
            sub.ai_meta = {"error": message[:500]}
            db.commit()
    finally:
        db.close()


def evaluate_submission(submission_id: uuid.UUID) -> None:
    db = SessionLocal()
    try:
        set_rls_context(db, None, "system")      # tarea interna: puede actualizar puntaje, XP e insignias del envío
        sub = db.query(Submission).filter(Submission.id == submission_id).first()
        if not sub:
            return
        ex = db.query(Exercise).filter(Exercise.id == sub.exercise_id).first()
        user = db.query(User).filter(User.id == sub.user_id).first()
        if not ex or not user:
            return

        prior = previous_completed(db, sub)
        fb, meta = ai_service.evaluate_formulation(
            statement_text=exercise_service.render_statement(ex),
            reference_solution=ex.reference_solution or {},
            student_submission=sub.content,
            level_label=TIER_LABELS.get(ex.difficulty, ex.difficulty),
            attempt_number=sub.attempt_number,
            previous_attempts=[{"score": p.score, "error_codes": p.error_codes or []} for p in prior[-3:]],
        )
        score = fb["score"]
        prev_best = max((p.score or 0 for p in prior), default=0)
        prev_hints = max((p.hints_used for p in prior), default=0)
        today = today_local()
        first_of_day = user.last_active_date != today
        is_first_ever = db.query(Submission).filter(
            Submission.user_id == user.id, Submission.evaluation_status == "complete", Submission.id != sub.id,
        ).count() == 0

        update_streak(user, today)
        xp, breakdown = calculate_xp(ex.difficulty, score, prev_best, sub.hints_used, prev_hints,
                                     user.streak, is_first_ever, first_of_day)
        leveled_up, new_level_name = apply_xp_and_level(user, xp)
        update_ra_tracking(db, user, ex.ra_ids or [], score)

        sub.score = score
        sub.feedback = fb
        sub.error_codes = fb["error_codes"]
        sub.xp_earned = xp
        sub.prompt_version = meta.get("prompt_version")
        sub.evaluation_status = "complete"
        db.flush()
        badges = check_badges(db, user, sub, ex.type)
        sub.ai_meta = {**meta, "xp_breakdown": breakdown, "level_up": new_level_name if leveled_up else None,
                       "badges": [{"id": b.id, "name": b.name, "icon": b.icon} for b in badges]}
        db.commit()
    except Exception as e:  # noqa: BLE001
        db.rollback()
        _fail(submission_id, f"{type(e).__name__}: {e}")
    finally:
        db.close()
