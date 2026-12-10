import csv
import io
from sqlalchemy.orm import Session
from app.models.user import User
from app.models.submission import Submission
from app.models.ra_tracking import RATracking
from app.services.gamification_service import get_level_name


def export_students_csv(db: Session) -> bytes:
    students = db.query(User).filter(User.role == "student").all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        "Nombre", "Email", "XP", "Nivel", "Nombre_Nivel", "Racha",
        "Ejercicios_intentados", "Ejercicios_completados(>=70)",
        "Puntaje_promedio", "RA1_%", "RA2_%", "RA3_%", "RA4_%", "RA5_%", "Ultimo_acceso",
    ])
    for s in students:
        subs = db.query(Submission).filter(Submission.user_id == s.id, Submission.evaluation_status == "complete").all()
        attempted = len(subs)
        completed = sum(1 for sub in subs if (sub.score or 0) >= 70)
        avg_score = (sum(sub.score or 0 for sub in subs) / attempted) if attempted else 0

        trackings = {t.ra_id: t for t in db.query(RATracking).filter(RATracking.user_id == s.id).all()}
        ra_rates = []
        for ra_id in range(1, 6):
            t = trackings.get(ra_id)
            rate = (t.successes / t.attempts * 100) if (t and t.attempts > 0) else 0
            ra_rates.append(round(rate, 1))

        writer.writerow([
            s.name, s.email, s.xp, s.level, get_level_name(s.level), s.streak,
            attempted, completed, round(avg_score, 1),
            *ra_rates,
            s.last_active_date.isoformat() if s.last_active_date else "",
        ])
    return output.getvalue().encode("utf-8-sig")


def export_ra_report_csv(db: Session) -> bytes:
    from app.schemas.ra_tracking import RA_LABELS
    students = db.query(User).filter(User.role == "student").all()
    output = io.StringIO()
    writer = csv.writer(output)
    header = ["Nombre", "Email"]
    for ra_id in range(1, 6):
        header += [f"RA{ra_id}_intentos", f"RA{ra_id}_logros", f"RA{ra_id}_%"]
    writer.writerow(header)
    for s in students:
        row = [s.name, s.email]
        trackings = {t.ra_id: t for t in db.query(RATracking).filter(RATracking.user_id == s.id).all()}
        for ra_id in range(1, 6):
            t = trackings.get(ra_id)
            attempts = t.attempts if t else 0
            successes = t.successes if t else 0
            rate = round(successes / attempts * 100, 1) if attempts > 0 else 0
            row += [attempts, successes, rate]
        writer.writerow(row)
    return output.getvalue().encode("utf-8-sig")


# ---------------------------------------------------------------------------
# Datasets de investigación
# ---------------------------------------------------------------------------
def _research_students(db: Session, consent_only: bool) -> list[User]:
    q = db.query(User).filter(User.role == "student")
    if consent_only:
        q = q.filter(User.research_consent == True)  # noqa: E712
    return q.all()


def export_submissions_dataset_csv(db: Session, anonymize: bool = True, consent_only: bool = True, include_text: bool = False) -> bytes:
    """Una fila por envío evaluado, con las variables de comportamiento y desempeño.

    Por defecto: seudónimos en vez de nombre/email y solo estudiantes que dieron consentimiento.
    """
    from datetime import datetime
    from app.models.exercise import Exercise
    from app.services.analytics_service import pseudonym, TIER_LABELS
    from app.services.time_service import tz

    students = {u.id: u for u in _research_students(db, consent_only)}
    exercises = {e.id: e for e in db.query(Exercise).all()}
    subs = (
        db.query(Submission)
        .filter(Submission.evaluation_status == "complete", Submission.user_id.in_(list(students) or [None]))
        .order_by(Submission.user_id, Submission.exercise_id, Submission.created_at).all()
    )

    out = io.StringIO()
    w = csv.writer(out)
    header = [
        "student_code" if anonymize else "student_email", "submission_id", "exercise_order", "exercise_title", "tier", "domain",
        "exercise_type", "model_class", "attempt_number", "daily_index", "local_date", "hour_local", "weekday",
        "score", "score_variables", "score_objective", "score_constraints", "score_classification",
        "pct_variables", "pct_objective", "pct_constraints", "pct_classification", "classification_ok",
        "n_errors", "error_codes", "hints_used", "time_spent_sec", "answer_chars", "answer_words",
        "xp_earned", "previous_score", "delta_score", "best_so_far", "passed", "first_pass",
        "minutes_since_prev_attempt", "confidence", "needs_human_review",
        "ai_model", "prompt_version", "latency_ms", "input_tokens", "output_tokens",
    ] + (["answer_text"] if include_text else [])
    w.writerow(header)

    prev: Submission | None = None
    best = 0
    passed_before = False
    for s in subs:
        if prev is None or prev.user_id != s.user_id or prev.exercise_id != s.exercise_id:
            prev, best, passed_before = None, 0, False
        ex = exercises.get(s.exercise_id)
        fb = s.feedback or {}
        meta = s.ai_meta or {}
        local = s.created_at.astimezone(tz())
        comp = lambda k: (fb.get(k) or {}).get("score")  # noqa: E731
        pct = lambda k: round(100 * (fb[k]["score"] / fb[k]["max"]), 1) if fb.get(k, {}).get("max") else ""  # noqa: E731
        score = s.score or 0
        passed = score >= 70
        minutes = round((s.created_at - prev.created_at).total_seconds() / 60, 1) if prev else ""
        row = [
            pseudonym(s.user_id) if anonymize else students[s.user_id].email, s.id,
            ex.order_index if ex else "", ex.title if ex else "", TIER_LABELS.get(ex.difficulty, "") if ex else "",
            ex.domain if ex else "", ex.type if ex else "", ex.model_class if ex else "", s.attempt_number, s.daily_index,
            s.local_date, local.hour, local.weekday(),
            score, comp("variables"), comp("objective"), comp("constraints"), comp("classification"),
            pct("variables"), pct("objective"), pct("constraints"), pct("classification"), fb.get("classification_ok", ""),
            len(s.error_codes or []), "|".join(s.error_codes or []), s.hints_used, s.time_spent_sec or "",
            len(s.content), len(s.content.split()),
            s.xp_earned, prev.score if prev else "", (score - (prev.score or 0)) if prev else "", max(best, score),
            int(passed), int(passed and not passed_before), minutes, fb.get("confidence", ""), int(bool(fb.get("needs_human_review"))),
            meta.get("model", ""), s.prompt_version or "", meta.get("latency_ms", ""), meta.get("input_tokens", ""), meta.get("output_tokens", ""),
        ] + ([s.content] if include_text else [])
        w.writerow(row)
        best = max(best, score)
        passed_before = passed_before or passed
        prev = s
    return out.getvalue().encode("utf-8-sig")


def export_students_research_csv(db: Session, anonymize: bool = True, consent_only: bool = True) -> bytes:
    from app.services.analytics_service import students_overview
    rows = [r for r in students_overview(db) if (r["research_consent"] or not consent_only)]
    cols = [
        "student_code" if anonymize else "email", "created_at", "guide_completed", "research_consent", "xp", "level", "streak",
        "n_submissions", "n_exercises_attempted", "n_exercises_passed", "passed_easy", "passed_medium", "passed_hard",
        "avg_score", "avg_first_attempt_score", "avg_best_score", "avg_attempts_to_pass", "avg_improvement",
        "avg_time_sec", "total_hints_used", "active_days", "avg_submissions_per_active_day", "days_hit_daily_limit",
        "pct_variables", "pct_objective", "pct_constraints", "pct_classification", "top_errors", "last_activity",
    ]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    for r in rows:
        r = {**r, "top_errors": "|".join(e["code"] for e in r["top_errors"]), "email": r["email"]}
        w.writerow([r.get(c, "") if r.get(c) is not None else "" for c in cols])
    return out.getvalue().encode("utf-8-sig")
