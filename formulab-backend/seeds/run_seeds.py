import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.config import settings
from app.database import SessionLocal
from app.models.user import User
from app.utils.security import hash_password
from seeds.seed_badges import seed_badges
from seeds.seed_exercises import seed_exercises


def run():
    db = SessionLocal()
    try:
        teacher = db.query(User).filter(User.email == settings.teacher_email).first()
        if not teacher:
            teacher = User(
                email=settings.teacher_email, name=settings.teacher_name,
                password_hash=hash_password(settings.teacher_password), role="teacher",
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)
            print(f"✓ Profesor creado: {settings.teacher_email}")
        else:
            changed = False
            if teacher.role != "teacher":
                teacher.role = "teacher"
                changed = True
            # Solo se vuelve a fijar la clave si se pide explícitamente (RESET_TEACHER_PASSWORD=true),
            # para no pisar una contraseña que el profesor ya cambió desde su perfil.
            if settings.reset_teacher_password:
                teacher.password_hash = hash_password(settings.teacher_password)
                changed = True
                print("✓ Contraseña del profesor restablecida")
            if changed:
                db.commit()
            print(f"✓ Profesor ya existe: {settings.teacher_email}")

        seed_badges(db)
        seed_exercises(db, teacher.id)
        print("\n✅ Seed completado exitosamente")
        print(f"  Cuenta de profesor: {settings.teacher_email} (rol teacher)")
    finally:
        db.close()


if __name__ == "__main__":
    run()
