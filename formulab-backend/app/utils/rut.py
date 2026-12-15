"""Utilidades para RUT chileno. El RUT solo se usa para validar y derivar la clave provisoria: NUNCA se guarda ni se registra."""
import re

_CLEAN = re.compile(r"[.\-\s]")


def normalize_rut(raw: str) -> str | None:
    """'12.345.678-5' -> '123456785' (cuerpo + dígito verificador, K en mayúscula). None si el formato es inválido."""
    s = _CLEAN.sub("", str(raw or "")).upper()
    if not re.fullmatch(r"\d{6,9}[0-9K]", s):
        return None
    return s


def verifier_digit(body: str) -> str:
    total, factor = 0, 2
    for ch in reversed(body):
        total += int(ch) * factor
        factor = 2 if factor == 7 else factor + 1
    rest = 11 - (total % 11)
    return "0" if rest == 11 else "K" if rest == 10 else str(rest)


def is_valid_rut(raw: str) -> bool:
    s = normalize_rut(raw)
    return bool(s) and verifier_digit(s[:-1]) == s[-1]


def provisional_password(raw: str) -> str | None:
    """Clave provisoria = RUT completo sin puntos ni guion (p. ej. 123456785). None si el RUT no es válido."""
    return normalize_rut(raw) if is_valid_rut(raw) else None
