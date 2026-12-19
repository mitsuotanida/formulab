from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User
from app.services.auth_service import get_current_user

bearer = HTTPBearer(auto_error=False)  # sin token → 401 (no 403), para que el frontend renueve la sesión

# Mientras la clave sea provisoria solo se permite cambiarla (o ver el propio perfil / cerrar sesión).
_ALLOWED_WHILE_PROVISIONAL = ("/auth/change-password", "/users/me", "/auth/logout")


def get_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    try:
        user = get_current_user(db, credentials.credentials)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    if user.must_change_password and not request.url.path.rstrip("/").endswith(_ALLOWED_WHILE_PROVISIONAL):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "password_change_required", "message": "Debes cambiar tu contraseña provisoria antes de continuar."},
        )
    return user


def require_teacher(user: User = Depends(get_user)) -> User:
    if user.role != "teacher":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Se requiere rol de profesor")
    return user
