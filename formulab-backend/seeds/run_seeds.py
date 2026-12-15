import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from app.config import settings
from app.database import SessionOwner
from app.models.user import User
from app.utils.security import hash_password
from seeds.seed_badges import seed_badges
from seeds.seed_exercises import seed_exercises


def run():
    db = SessionOwner()
    try:
        teacher = db.query(User).filter(User.email == settings.teacher_email).first()
        if not teacher:
            teacher = User(
                email=settings.teacher_email, name=settings.teacher_name,
                password_hash=hash_password(settings.teacher_password), role="teacher", is_verified=True,
            )
            db.add(teacher)
            db.commit()
            db.refresh(teacher)
            print(f"Profesor creado: {settings.teacher_email}")
        else:
            # En cada despliegue se sincroniza la cuenta de profesor (clave, rol y verificación):
            # así siempre se puede entrar al panel. La clave se define con TEACHER_PASSWORD.
            teacher.password_hash = hash_password(settings.teacher_password)
            teacher.role = "teacher"
            teacher.is_verified = True
            db.commit()
            print(f"Profesor actualizado: {settings.teacher_email}")

        seed_badges(db)
        seed_exercises(db, teacher.id)
        print("\n✅ Seed completado exitosamente")
        print(f"  Cuenta de profesor: {settings.teacher_email} (rol teacher)")
    finally:
        db.close()


if __name__ == "__main__":
    run()
