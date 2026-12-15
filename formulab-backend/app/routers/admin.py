from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
import io
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.middleware.auth_middleware import require_teacher
from app.models.user import User
from app.models.submission import Submission
from app.models.exercise import Exercise
from app.services.export_service import export_students_csv, export_ra_report_csv

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/analytics")
def get_analytics(_: User = Depends(require_teacher), db: Session = Depends(get_db)):
    total_students = db.query(User).filter(User.role == "student").count()
    total_submissions = db.query(Submission).filter(Submission.evaluation_status == "complete").count()
    avg_score = db.query(func.avg(Submission.score)).filter(Submission.evaluation_status == "complete", Submission.score != None).scalar()
    total_exercises = db.query(Exercise).filter(Exercise.is_active == True).count()
    ai_exercises = db.query(Exercise).filter(Exercise.is_active == True, Exercise.ai_generated == True).count()

    by_type = db.query(Exercise.type, func.count(Exercise.id)).filter(Exercise.is_active == True).group_by(Exercise.type).all()
    by_difficulty = db.query(Exercise.difficulty, func.count(Exercise.id)).filter(Exercise.is_active == True).group_by(Exercise.difficulty).all()

    return {
        "total_students": total_students,
        "total_submissions": total_submissions,
        "avg_score": round(float(avg_score), 1) if avg_score else 0,
        "total_exercises": total_exercises,
        "ai_exercises": ai_exercises,
        "exercises_by_type": {t: c for t, c in by_type},
        "exercises_by_difficulty": {d: c for d, c in by_difficulty},
    }


@router.get("/export/students")
def export_students(_: User = Depends(require_teacher), db: Session = Depends(get_db)):
    content = export_students_csv(db)
    return StreamingResponse(
        io.BytesIO(content),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=formulab_estudiantes.csv"},
    )


@router.get("/export/ra-report")
def export_ra(_: User = Depends(require_teacher), db: Session = Depends(get_db)):
    content = export_ra_report_csv(db)
    return StreamingResponse(
        io.BytesIO(content),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=formulab_ra_report.csv"},
    )


# ---------------------------------------------------------------------------
# Monitoreo del desempeño y datos de investigación
# ---------------------------------------------------------------------------
import uuid as _uuid
from fastapi import HTTPException, Query
from app.services import analytics_service


def _csv_response(content: bytes, filename: str) -> StreamingResponse:
    return StreamingResponse(io.BytesIO(content), media_type="text/csv",
                             headers={"Content-Disposition": f"attachment; filename={filename}"})


@router.get("/students/overview")
def students_overview(_: User = Depends(require_teacher), db: Session = Depends(get_db)):
    """Una fila por estudiante con sus métricas de desempeño y comportamiento."""
    return analytics_service.students_overview(db)


@router.get("/students/{user_id}/detail")
def student_detail(user_id: _uuid.UUID, _: User = Depends(require_teacher), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id, User.role == "student").first()
    if not user:
        raise HTTPException(404, "Estudiante no encontrado")
    return analytics_service.student_detail(db, user)


@router.get("/research/summary")
def research_summary(_: User = Depends(require_teacher), db: Session = Depends(get_db)):
    """Indicadores de la cohorte: curva de aprendizaje, errores frecuentes, dificultad por ejercicio, uso horario."""
    data = analytics_service.cohort_research(db)
    data["error_labels"] = analytics_service.ERROR_LABELS
    return data


@router.get("/export/submissions")
def export_submissions(
    anonymize: bool = Query(True), consent_only: bool = Query(True), include_text: bool = Query(False),
    _: User = Depends(require_teacher), db: Session = Depends(get_db),
):
    """Dataset largo (una fila por envío). Por defecto anónimo y solo con consentimiento."""
    from app.services.export_service import export_submissions_dataset_csv
    return _csv_response(export_submissions_dataset_csv(db, anonymize, consent_only, include_text), "formulab_dataset_envios.csv")


@router.get("/export/students-research")
def export_students_research(
    anonymize: bool = Query(True), consent_only: bool = Query(True),
    _: User = Depends(require_teacher), db: Session = Depends(get_db),
):
    from app.services.export_service import export_students_research_csv
    return _csv_response(export_students_research_csv(db, anonymize, consent_only), "formulab_dataset_estudiantes.csv")


# ---------------------------------------------------------------------------
# Nómina de estudiantes y claves (gestión interna, sin correo)
# ---------------------------------------------------------------------------
from fastapi import UploadFile, File
from pydantic import BaseModel
from typing import Optional
from app.models.user import RefreshToken
from app.services import roster_service
from app.utils.security import hash_password


@router.post("/students/import")
def import_students(
    file: UploadFile = File(...), dry_run: bool = Query(False),
    _: User = Depends(require_teacher), db: Session = Depends(get_db),
):
    """Crea cuentas desde un CSV (columnas: email/correo, rut; opcional: nombre, apellidos).

    La clave provisoria es el RUT completo sin puntos ni guion y el estudiante debe cambiarla al primer ingreso.
    El RUT no se guarda. Con dry_run=true solo valida y muestra qué se crearía.
    """
    try:
        rows = roster_service.parse_roster(file.file.read())
        return roster_service.import_students(db, rows, dry_run=dry_run)
    except ValueError as e:
        raise HTTPException(400, str(e))


class ResetPasswordBody(BaseModel):
    temporary_password: Optional[str] = None


@router.post("/students/{user_id}/reset-password")
def reset_student_password(
    user_id: _uuid.UUID, body: ResetPasswordBody = ResetPasswordBody(),
    _: User = Depends(require_teacher), db: Session = Depends(get_db),
):
    """Restablece la clave de un estudiante a una provisoria (la muestra UNA vez) y le exige cambiarla."""
    student = db.query(User).filter(User.id == user_id, User.role == "student").first()
    if not student:
        raise HTTPException(404, "Estudiante no encontrado")
    temp = body.temporary_password or roster_service.generate_temporary_password()
    if len(temp) < 8:
        raise HTTPException(400, "La clave provisoria debe tener al menos 8 caracteres")
    student.password_hash = hash_password(temp)
    student.must_change_password = True
    db.query(RefreshToken).filter(RefreshToken.user_id == student.id).update({"revoked": True})
    db.commit()
    return {"user_id": str(student.id), "email": student.email, "temporary_password": temp,
            "message": "Entrégala al estudiante: deberá cambiarla en su próximo ingreso."}
