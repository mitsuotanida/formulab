import uuid
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.config import settings
from app.models.user import User
from app.models.exercise import Exercise
from app.models.submission import Submission

TIER_ORDER = ["easy", "medium", "hard"]
TIER_LABELS = {"easy": "Básico", "medium": "Intermedio", "hard": "Avanzado"}


def passed_by_tier(db: Session, user_id: uuid.UUID) -> dict[str, int]:
    """Cantidad de ejercicios distintos aprobados (mejor puntaje >= pass_score) por nivel."""
    best = (
        db.query(Submission.exercise_id, func.max(Submission.score).label("best"))
        .filter(Submission.user_id == user_id, Submission.evaluation_status == "complete")
        .group_by(Submission.exercise_id)
        .subquery()
    )
    rows = (
        db.query(Exercise.difficulty, func.count(Exercise.id))
        .join(best, best.c.exercise_id == Exercise.id)
        .filter(Exercise.is_active == True, best.c.best >= settings.pass_score)  # noqa: E712
        .group_by(Exercise.difficulty)
        .all()
    )
    return {d: c for d, c in rows}


def tier_status(db: Session, user: User) -> list[dict]:
    totals = dict(
        db.query(Exercise.difficulty, func.count(Exercise.id)).filter(Exercise.is_active == True)  # noqa: E712
        .group_by(Exercise.difficulty).all()
    )
    passed = passed_by_tier(db, user.id)
    rules = {"medium": ("easy", settings.unlock_medium_required), "hard": ("medium", settings.unlock_hard_required)}
    out = []
    for key in TIER_ORDER:
        rule = rules.get(key)
        if rule is None or user.role == "teacher":
            unlocked, req_tier, req_n, cur = True, None, 0, 0
        else:
            req_tier = rule[0]
            req_n = min(rule[1], totals.get(req_tier, 0))
            cur = passed.get(req_tier, 0)
            unlocked = cur >= req_n
        out.append({
            "key": key, "label": TIER_LABELS[key], "unlocked": unlocked,
            "requires_tier": req_tier, "requires_tier_label": TIER_LABELS.get(req_tier) if req_tier else None,
            "required_passed": req_n, "current_passed": cur,
            "total": totals.get(key, 0), "passed": passed.get(key, 0),
        })
    return out


def is_unlocked(db: Session, user: User, difficulty: str) -> bool:
    return next((t["unlocked"] for t in tier_status(db, user) if t["key"] == difficulty), True)
