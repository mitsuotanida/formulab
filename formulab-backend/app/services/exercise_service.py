import uuid
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from app.config import settings
from app.models.exercise import Exercise
from app.models.submission import Submission
from app.models.user import User
from app.services import progression_service

DIFFICULTY_RANK = case({"easy": 1, "medium": 2, "hard": 3}, value=Exercise.difficulty, else_=4)


def render_statement(ex: Exercise) -> str:
    """Enunciado en texto plano (con tablas en orden) para entregarlo a la IA."""
    if ex.blocks:
        parts = []
        for b in ex.blocks:
            if b.get("type") == "p":
                parts.append(b.get("text", ""))
            elif b.get("type") == "table":
                lines = [f"[{b.get('caption', 'Tabla')}]", " | ".join(b.get("headers", []))]
                lines += [" | ".join(str(c) for c in r) for r in b.get("rows", [])]
                parts.append("\n".join(lines))
        return "\n\n".join(parts)
    text = ex.description
    if ex.data_table:
        text += "\n\nTABLA DE DATOS:\n" + " | ".join(ex.data_table.get("headers", [])) + "\n" + \
                "\n".join(" | ".join(str(c) for c in r) for r in ex.data_table.get("rows", []))
    return text


def _user_stats(db: Session, user_id: uuid.UUID) -> dict:
    rows = (
        db.query(Submission.exercise_id, func.max(Submission.score), func.count(Submission.id))
        .filter(Submission.user_id == user_id, Submission.evaluation_status == "complete")
        .group_by(Submission.exercise_id).all()
    )
    return {r[0]: (r[1], r[2]) for r in rows}


def get_exercises(
    db: Session,
    user: User,
    exercise_type: str | None = None,
    difficulty: str | None = None,
    domain: str | None = None,
    ra_id: int | None = None,
    page: int = 1,
    per_page: int = 12,
) -> tuple[list, int]:
    query = db.query(Exercise).filter(Exercise.is_active == True)  # noqa: E712
    if exercise_type:
        query = query.filter(Exercise.type == exercise_type)
    if difficulty:
        query = query.filter(Exercise.difficulty == difficulty)
    if domain:
        query = query.filter(Exercise.domain == domain)
    if ra_id:
        query = query.filter(Exercise.ra_ids.any(ra_id))

    total = query.count()
    exercises = (
        query.order_by(DIFFICULTY_RANK, Exercise.order_index, Exercise.created_at)
        .offset((page - 1) * per_page).limit(per_page).all()
    )

    stats = _user_stats(db, user.id)
    tiers = {t["key"]: t for t in progression_service.tier_status(db, user)}
    result = []
    for ex in exercises:
        best, attempts = stats.get(ex.id, (None, 0))
        tier = tiers.get(ex.difficulty)
        result.append({
            "exercise": ex,
            "user_best_score": best,
            "user_attempts": attempts,
            "hints_count": len(ex.hints) if ex.hints else 0,
            "locked": bool(tier and not tier["unlocked"]),
        })
    return result, total


def get_exercise_by_id(db: Session, exercise_id: uuid.UUID, user: User) -> dict | None:
    ex = db.query(Exercise).filter(Exercise.id == exercise_id, Exercise.is_active == True).first()  # noqa: E712
    if not ex:
        return None
    stats = _user_stats(db, user.id)
    best, attempts = stats.get(ex.id, (None, 0))
    return {
        "exercise": ex,
        "user_best_score": best,
        "user_attempts": attempts,
        "hints_count": len(ex.hints) if ex.hints else 0,
        "locked": not progression_service.is_unlocked(db, user, ex.difficulty),
    }


def create_exercise(db: Session, data: dict, created_by: uuid.UUID | None = None) -> Exercise:
    ex = Exercise(
        title=data["title"],
        description=data["description"],
        data_table=data.get("data_table"),
        blocks=data.get("blocks"),
        topic=data.get("topic"),
        order_index=data.get("order_index", 0),
        model_class=data.get("model_class"),
        domain=data["domain"],
        type=data["type"],
        difficulty=data["difficulty"],
        ra_ids=data.get("ra_ids", []),
        hints=data.get("hints", []),
        reference_solution=data.get("reference_solution"),
        ai_generated=data.get("ai_generated", False),
        generation_params=data.get("generation_params"),
        created_by=created_by,
    )
    db.add(ex)
    db.commit()
    db.refresh(ex)
    return ex


def get_hint(db: Session, exercise_id: uuid.UUID, order: int) -> dict | None:
    ex = db.query(Exercise).filter(Exercise.id == exercise_id).first()
    if not ex or not ex.hints:
        return None
    hints = sorted(ex.hints, key=lambda h: h.get("order", 0))
    matching = [h for h in hints if h.get("order") == order]
    return matching[0] if matching else None
