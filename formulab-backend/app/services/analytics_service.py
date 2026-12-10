"""Métricas para el panel del profesor y para análisis de investigación.

Todas las funciones leen solo envíos evaluados (evaluation_status == 'complete').
"""
import hashlib
import uuid
from collections import Counter, defaultdict
from statistics import mean
from sqlalchemy.orm import Session
from app.config import settings
from app.models.user import User
from app.models.submission import Submission
from app.models.exercise import Exercise

ERROR_LABELS = {
    "V01": "Variable necesaria ausente", "V02": "Símbolo usado sin definir", "V03": "Definición ambigua / sin unidades",
    "V04": "Naturaleza de variable incorrecta", "V05": "Índices o dominio mal definidos", "V06": "Variable innecesaria",
    "V07": "Confunde parámetro con variable",
    "O01": "Sentido de la FO incorrecto", "O02": "Coeficiente incorrecto en la FO", "O03": "Término faltante en la FO",
    "O04": "Término sobrante en la FO", "O05": "Unidades mezcladas en la FO", "O06": "FO con variables no definidas",
    "O07": "Sumatoria mal construida", "O08": "Costo fijo/penalización omitidos",
    "C01": "Restricción faltante", "C02": "Sentido de desigualdad incorrecto", "C03": "Coeficiente o LD incorrecto",
    "C04": "Falta no negatividad / naturaleza", "C05": "Falta \"para todo\" / índices", "C06": "No linealidad inadvertida",
    "C07": "Falta restricción de enlace", "C08": "Big-M mal dimensionado u orientado", "C09": "Balance/conservación mal planteado",
    "C10": "Lógica mal modelada", "C11": "Restricciones incompatibles / trivializan", "C12": "Unidades inconsistentes",
    "C13": "Igualdad vs desigualdad mal elegida",
    "K01": "Tipo de modelo incorrecto", "K02": "Clasificación sin justificación", "K03": "Justificación incorrecta",
    "K04": "Omitió la clasificación",
    "N01": "Notación ambigua", "N02": "Modelo incompleto", "N03": "Entrega números en vez del modelo",
    "N04": "Contenido no evaluable / manipulación", "N05": "Copia el enunciado",
}
TIER_LABELS = {"easy": "Básico", "medium": "Intermedio", "hard": "Avanzado"}


def pseudonym(user_id: uuid.UUID) -> str:
    return "S-" + hashlib.sha256(f"{settings.secret_key}:{user_id}".encode()).hexdigest()[:8]


def _pct(sub: Submission, key: str) -> float | None:
    comp = (sub.feedback or {}).get(key) or {}
    mx = comp.get("max") or 0
    return round(100 * comp.get("score", 0) / mx, 1) if mx else None


def _load(db: Session, user_ids: list[uuid.UUID] | None = None):
    q = db.query(Submission).filter(Submission.evaluation_status == "complete")
    if user_ids is not None:
        q = q.filter(Submission.user_id.in_(user_ids))
    subs = q.order_by(Submission.user_id, Submission.exercise_id, Submission.created_at).all()
    exercises = {e.id: e for e in db.query(Exercise).all()}
    return subs, exercises


def _first_pass_attempt(subs: list[Submission]) -> int | None:
    for s in subs:
        if (s.score or 0) >= settings.pass_score:
            return s.attempt_number
    return None


def _student_metrics(user: User, subs: list[Submission], exercises: dict) -> dict:
    by_ex: dict[uuid.UUID, list[Submission]] = defaultdict(list)
    for s in subs:
        by_ex[s.exercise_id].append(s)
    firsts = [v[0].score or 0 for v in by_ex.values()]
    bests = [max(x.score or 0 for x in v) for v in by_ex.values()]
    passed = [v for v in by_ex.values() if _first_pass_attempt(v)]
    attempts_to_pass = [_first_pass_attempt(v) for v in passed]
    improvements = [max(x.score or 0 for x in v) - (v[0].score or 0) for v in by_ex.values() if len(v) >= 2]
    times = [s.time_spent_sec for s in subs if s.time_spent_sec]
    errs = Counter(c for s in subs for c in (s.error_codes or []))
    days = {s.local_date for s in subs if s.local_date}
    comps = {k: [p for p in (_pct(s, k) for s in subs) if p is not None] for k in ("variables", "objective", "constraints", "classification")}
    tiers_passed = Counter(exercises[v[0].exercise_id].difficulty for v in passed if v[0].exercise_id in exercises)
    return {
        "id": str(user.id), "student_code": pseudonym(user.id), "name": user.name, "email": user.email,
        "research_consent": user.research_consent, "guide_completed": user.guide_completed_at is not None,
        "xp": user.xp, "level": user.level, "streak": user.streak,
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_activity": max((s.created_at for s in subs), default=None).isoformat() if subs else None,
        "n_submissions": len(subs), "n_exercises_attempted": len(by_ex), "n_exercises_passed": len(passed),
        "passed_easy": tiers_passed.get("easy", 0), "passed_medium": tiers_passed.get("medium", 0), "passed_hard": tiers_passed.get("hard", 0),
        "avg_score": round(mean(s.score or 0 for s in subs), 1) if subs else None,
        "avg_first_attempt_score": round(mean(firsts), 1) if firsts else None,
        "avg_best_score": round(mean(bests), 1) if bests else None,
        "avg_attempts_to_pass": round(mean(attempts_to_pass), 2) if attempts_to_pass else None,
        "avg_improvement": round(mean(improvements), 1) if improvements else None,
        "avg_time_sec": round(mean(times)) if times else None,
        "total_hints_used": sum(s.hints_used for s in subs),
        "active_days": len(days),
        "avg_submissions_per_active_day": round(len(subs) / len(days), 2) if days else None,
        "days_hit_daily_limit": sum(1 for d, n in Counter(s.local_date for s in subs).items() if n >= settings.daily_submission_limit),
        "pct_variables": round(mean(comps["variables"]), 1) if comps["variables"] else None,
        "pct_objective": round(mean(comps["objective"]), 1) if comps["objective"] else None,
        "pct_constraints": round(mean(comps["constraints"]), 1) if comps["constraints"] else None,
        "pct_classification": round(mean(comps["classification"]), 1) if comps["classification"] else None,
        "top_errors": [{"code": c, "label": ERROR_LABELS.get(c, c), "count": n} for c, n in errs.most_common(3)],
    }


def students_overview(db: Session) -> list[dict]:
    students = db.query(User).filter(User.role == "student").order_by(User.name).all()
    subs, exercises = _load(db, [s.id for s in students])
    by_user: dict[uuid.UUID, list[Submission]] = defaultdict(list)
    for s in subs:
        by_user[s.user_id].append(s)
    return [_student_metrics(u, by_user.get(u.id, []), exercises) for u in students]


def student_detail(db: Session, user: User) -> dict:
    subs, exercises = _load(db, [user.id])
    metrics = _student_metrics(user, subs, exercises)
    subs_t = sorted(subs, key=lambda s: s.created_at)
    timeline = []
    for s in subs_t:
        ex = exercises.get(s.exercise_id)
        timeline.append({
            "id": str(s.id), "created_at": s.created_at.isoformat(), "exercise": ex.title if ex else "?",
            "tier": TIER_LABELS.get(ex.difficulty, "?") if ex else "?", "attempt_number": s.attempt_number,
            "score": s.score, "pct_variables": _pct(s, "variables"), "pct_objective": _pct(s, "objective"),
            "pct_constraints": _pct(s, "constraints"), "pct_classification": _pct(s, "classification"),
            "hints_used": s.hints_used, "time_spent_sec": s.time_spent_sec, "xp_earned": s.xp_earned,
            "error_codes": s.error_codes or [], "overall": (s.feedback or {}).get("overall", ""), "content": s.content,
        })
    errs = Counter(c for s in subs for c in (s.error_codes or []))
    by_ex: dict[uuid.UUID, list[Submission]] = defaultdict(list)
    for s in subs:
        by_ex[s.exercise_id].append(s)
    per_exercise = []
    for ex_id, v in by_ex.items():
        ex = exercises.get(ex_id)
        per_exercise.append({
            "exercise": ex.title if ex else "?", "tier": TIER_LABELS.get(ex.difficulty, "?") if ex else "?",
            "attempts": len(v), "first_score": v[0].score, "best_score": max(x.score or 0 for x in v),
            "attempts_to_pass": _first_pass_attempt(v),
        })
    return {
        "metrics": metrics, "timeline": timeline, "per_exercise": per_exercise,
        "error_counts": [{"code": c, "label": ERROR_LABELS.get(c, c), "count": n} for c, n in errs.most_common()],
    }


def cohort_research(db: Session) -> dict:
    students = db.query(User).filter(User.role == "student").all()
    subs, exercises = _load(db, [s.id for s in students]) if students else ([], {})
    total_subs = len(subs)

    # primer intento por (usuario, ejercicio) y curva de aprendizaje
    firsts = {}
    for s in subs:
        firsts.setdefault((s.user_id, s.exercise_id), s)
    by_attempt: dict[int, list[int]] = defaultdict(list)
    for s in subs:
        by_attempt[min(s.attempt_number, 6)].append(s.score or 0)
    learning_curve = [{"attempt": a if a < 6 else "6+", "n": len(v), "avg_score": round(mean(v), 1)} for a, v in sorted(by_attempt.items())]

    # por ejercicio
    per_ex: dict[uuid.UUID, list[Submission]] = defaultdict(list)
    for s in subs:
        per_ex[s.exercise_id].append(s)
    exercise_stats = []
    for ex_id, v in per_ex.items():
        ex = exercises.get(ex_id)
        users = defaultdict(list)
        for s in v:
            users[s.user_id].append(s)
        first_scores = [u[0].score or 0 for u in users.values()]
        passed_users = [u for u in users.values() if _first_pass_attempt(u)]
        errs = Counter(c for s in v for c in (s.error_codes or []))
        exercise_stats.append({
            "exercise": ex.title if ex else "?", "order_index": ex.order_index if ex else 0,
            "tier": TIER_LABELS.get(ex.difficulty, "?") if ex else "?", "model_class": ex.model_class if ex else None,
            "students": len(users), "submissions": len(v),
            "avg_first_score": round(mean(first_scores), 1), "avg_score": round(mean(s.score or 0 for s in v), 1),
            "pass_rate": round(100 * len(passed_users) / len(users), 1),
            "avg_attempts_to_pass": round(mean(_first_pass_attempt(u) for u in passed_users), 2) if passed_users else None,
            "top_errors": [{"code": c, "label": ERROR_LABELS.get(c, c), "count": n} for c, n in errs.most_common(2)],
        })
    exercise_stats.sort(key=lambda r: ({"Básico": 1, "Intermedio": 2, "Avanzado": 3}.get(r["tier"], 4), r["order_index"]))

    # frecuencia de errores
    err_counter = Counter(c for s in subs for c in (s.error_codes or []))
    error_frequency = [
        {"code": c, "label": ERROR_LABELS.get(c, c), "count": n, "pct_of_submissions": round(100 * n / total_subs, 1)}
        for c, n in err_counter.most_common(20)
    ]

    # componentes por nivel
    comp_by_tier = []
    for diff, label in TIER_LABELS.items():
        sel = [s for s in subs if exercises.get(s.exercise_id) and exercises[s.exercise_id].difficulty == diff]
        if not sel:
            continue
        row = {"tier": label, "n": len(sel)}
        for k in ("variables", "objective", "constraints", "classification"):
            vals = [p for p in (_pct(s, k) for s in sel) if p is not None]
            row[k] = round(mean(vals), 1) if vals else None
        comp_by_tier.append(row)

    # uso temporal (hora local)
    from app.services.time_service import tz
    hours = Counter(s.created_at.astimezone(tz()).hour for s in subs)
    weekdays = Counter(s.created_at.astimezone(tz()).weekday() for s in subs)
    day_counts = Counter((s.user_id, s.local_date) for s in subs)

    return {
        "kpis": {
            "students": len(students), "students_with_consent": sum(1 for s in students if s.research_consent),
            "students_active": len({s.user_id for s in subs}), "submissions": total_subs,
            "avg_score": round(mean(s.score or 0 for s in subs), 1) if subs else None,
            "avg_first_attempt_score": round(mean(s.score or 0 for s in firsts.values()), 1) if firsts else None,
            "pass_rate_first_attempt": round(100 * sum(1 for s in firsts.values() if (s.score or 0) >= settings.pass_score) / len(firsts), 1) if firsts else None,
            "student_days_at_limit": sum(1 for n in day_counts.values() if n >= settings.daily_submission_limit),
            "daily_limit": settings.daily_submission_limit,
        },
        "learning_curve": learning_curve, "exercise_stats": exercise_stats, "error_frequency": error_frequency,
        "components_by_tier": comp_by_tier,
        "usage_by_hour": [{"hour": h, "submissions": hours.get(h, 0)} for h in range(24)],
        "usage_by_weekday": [{"weekday": ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"][d], "submissions": weekdays.get(d, 0)} for d in range(7)],
    }
