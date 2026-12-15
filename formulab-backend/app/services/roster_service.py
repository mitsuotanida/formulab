"""Importación de la nómina de estudiantes (correo + RUT) y claves provisorias.

El RUT solo se usa en memoria para validar y derivar la clave provisoria (RUT completo sin puntos ni guion).
No se guarda, no se devuelve y no se escribe en registros.
"""
import csv
import io
import secrets
import unicodedata
from email_validator import validate_email, EmailNotValidError
from sqlalchemy.orm import Session
from app.models.user import User
from app.utils.rut import provisional_password
from app.utils.security import hash_password

MAX_ROWS_PER_UPLOAD = 120      # bcrypt es lento a propósito: se limita para no exceder el tiempo de la función

_ALIASES = {
    "email": {"email", "correo", "mail", "e-mail", "correo electronico", "correo institucional"},
    "rut": {"rut", "run"},
    "name": {"nombre", "nombres", "name", "nombre completo"},
    "surname": {"apellido", "apellidos", "apellido paterno"},
}
_TEMP_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"   # sin caracteres ambiguos (0/O, 1/l/I)


def _norm(h: str) -> str:
    h = unicodedata.normalize("NFKD", h or "").encode("ascii", "ignore").decode().strip().lower()
    return h.lstrip("\ufeff")


def _decode(raw: bytes) -> str:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise ValueError("No se pudo leer el archivo")


def parse_roster(raw: bytes) -> list[dict]:
    text = _decode(raw)
    first = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if first.count(";") > first.count(",") else ("\t" if first.count("\t") > first.count(",") else ",")
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        raise ValueError("El archivo está vacío")
    cols: dict[str, str] = {}
    for f in reader.fieldnames:
        for key, names in _ALIASES.items():
            if _norm(f) in names and key not in cols:
                cols[key] = f
    if "email" not in cols or "rut" not in cols:
        raise ValueError("El archivo debe tener las columnas 'email' (o 'correo') y 'rut'")
    rows = []
    for i, r in enumerate(reader, start=2):
        if not any((v or "").strip() for v in r.values()):
            continue
        name = " ".join(p for p in ((r.get(cols.get("name", ""), "") or "").strip(), (r.get(cols.get("surname", ""), "") or "").strip()) if p)
        rows.append({"row": i, "email": (r.get(cols["email"]) or "").strip().lower(), "rut": (r.get(cols["rut"]) or "").strip(), "name": name})
    return rows


def import_students(db: Session, rows: list[dict], dry_run: bool = False) -> dict:
    if len(rows) > MAX_ROWS_PER_UPLOAD:
        raise ValueError(f"Máximo {MAX_ROWS_PER_UPLOAD} estudiantes por archivo; divide la nómina en partes.")
    existing = {e for (e,) in db.query(User.email).filter(User.email.in_([r["email"] for r in rows if r["email"]])).all()}
    seen: set[str] = set()
    to_create, skipped, invalid = [], [], []
    for r in rows:
        email = r["email"]
        try:
            email = validate_email(email, check_deliverability=False).normalized.lower()
        except EmailNotValidError:
            invalid.append({"row": r["row"], "email": email, "reason": "Correo inválido"})
            continue
        if email in seen:
            invalid.append({"row": r["row"], "email": email, "reason": "Correo repetido en el archivo"})
            continue
        seen.add(email)
        if email in existing:
            skipped.append({"row": r["row"], "email": email})
            continue
        password = provisional_password(r["rut"])
        if not password:
            invalid.append({"row": r["row"], "email": email, "reason": "RUT inválido (formato o dígito verificador)"})
            continue
        to_create.append((email, r["name"] or email.split("@")[0].replace(".", " ").title(), password))

    if not dry_run:
        for email, name, password in to_create:
            db.add(User(email=email, name=name, password_hash=hash_password(password), role="student",
                        is_verified=True, must_change_password=True, research_consent=False))
        db.commit()
    return {"dry_run": dry_run, "total_rows": len(rows), "created": len(to_create),
            "skipped_existing": skipped, "invalid": invalid}


def generate_temporary_password(length: int = 10) -> str:
    return "".join(secrets.choice(_TEMP_ALPHABET) for _ in range(length))
