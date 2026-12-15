import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Las pruebas usan una base de datos APARTE (nunca la de desarrollo).
TEST_DB = os.environ.get("TEST_DATABASE_URL")          # conexión del DUEÑO (migraciones, seeds, preparación de datos)
if not TEST_DB:
    raise RuntimeError("Define TEST_DATABASE_URL (p. ej. postgresql://postgres@localhost:5432/formulab_test)")
# Opcional: TEST_APP_DATABASE_URL = conexión con el rol formulab_app (sujeto a RLS). Con ella, TODA la API de las
# pruebas corre bajo las políticas de seguridad de la base, como en producción.
os.environ["DATABASE_URL"] = os.environ.get("TEST_APP_DATABASE_URL") or TEST_DB
os.environ["OWNER_DATABASE_URL"] = TEST_DB
os.environ.setdefault("ANTHROPIC_API_KEY", "test")
os.environ.setdefault("SECRET_KEY", "test-secret")
os.environ.setdefault("REFRESH_SECRET_KEY", "test-refresh-secret")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.database import SessionOwner  # noqa: E402
from app.services import ai_service  # noqa: E402
from app.models.exercise import Exercise  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def seeded():
    from seeds.run_seeds import run
    run()


@pytest.fixture()
def client():
    return TestClient(app)


class FakeAI:
    """Sustituye a la IA. `score` controla el puntaje; `fail` simula un error técnico."""
    def __init__(self):
        self.score = 100
        self.fail = False
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.fail:
            raise RuntimeError("fallo simulado")
        s = self.score
        comp = lambda mx: {"score": round(mx * s / 100), "max": mx, "comment": "ok"}  # noqa: E731
        raw = {"variables": comp(25), "objective": comp(25), "constraints": comp(40), "classification": comp(10),
               "overall": "resumen", "errors": [{"code": "C01", "severity": "alta", "where": "restricciones", "what": "falta", "why": "x", "how_to_fix": "y"}] if s < 100 else [],
               "hints": ["h"], "classification_ok": True}
        return ai_service.normalize_feedback(raw), {"model": "fake", "prompt_version": "test", "latency_ms": 1, "llm_calls": 1}


@pytest.fixture()
def fake_ai(monkeypatch):
    f = FakeAI()
    monkeypatch.setattr(ai_service, "evaluate_formulation", f)
    return f


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def student(client):
    email = f"est_{uuid.uuid4().hex[:8]}@test.cl"
    r = client.post("/api/v1/auth/register", json={"email": email, "name": "Est Prueba", "password": "Clave12345!", "research_consent": True})
    assert r.status_code == 201, r.text
    d = r.json()
    return {"email": email, "id": d["user"]["id"], "headers": _auth(d["access_token"])}


@pytest.fixture()
def teacher(client):
    r = client.post("/api/v1/auth/login", json={"email": "mtanidab@gmail.com", "password": "Formulab2026!"})
    assert r.status_code == 200, r.text
    return {"headers": _auth(r.json()["access_token"])}


@pytest.fixture()
def exercises():
    db = SessionOwner()
    try:
        rows = db.query(Exercise).filter(Exercise.is_active == True, Exercise.order_index.between(1, 30)).order_by(Exercise.order_index).all()  # noqa: E712
        return {
            "easy": [str(e.id) for e in rows if e.difficulty == "easy"],
            "medium": [str(e.id) for e in rows if e.difficulty == "medium"],
            "hard": [str(e.id) for e in rows if e.difficulty == "hard"],
        }
    finally:
        db.close()
