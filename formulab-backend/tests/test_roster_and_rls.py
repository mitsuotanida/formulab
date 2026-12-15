import io
import os
import uuid
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from app.utils.rut import normalize_rut, is_valid_rut, provisional_password

API = "/api/v1"
APP_URL = os.environ.get("TEST_APP_DATABASE_URL")


def csv_file(text_):
    return {"file": ("nomina.csv", io.BytesIO(text_.encode("utf-8")), "text/csv")}


# ---------------- RUT ----------------
def test_rut_helpers():
    assert normalize_rut("12.345.678-5") == "123456785"
    assert normalize_rut("1-9") is None
    assert is_valid_rut("12.345.678-5") and not is_valid_rut("12.345.678-9")
    from app.utils.rut import verifier_digit
    body = next(str(n) for n in range(10_000_000, 10_000_100) if verifier_digit(str(n)) == "K")
    assert is_valid_rut(f"{body}-K") and is_valid_rut(f"{body}-k") and not is_valid_rut(f"{body}-1")
    assert provisional_password("12.345.678-5") == "123456785"
    assert provisional_password("12345678-9") is None


# ---------------- importar nómina ----------------
def test_import_roster_and_first_login(client, teacher):
    mail = f"alumna_{uuid.uuid4().hex[:6]}@mail.udp.cl"
    mail2 = f"alumno_{uuid.uuid4().hex[:6]}@mail.udp.cl"
    data = f"correo;rut;nombre;apellidos\n{mail};12.345.678-5;Ana;Pérez\n{mail2};12.345.678-9;Beto;Mal Rut\n"
    r = client.post(f"{API}/admin/students/import?dry_run=true", headers=teacher["headers"], files=csv_file(data))
    assert r.status_code == 200 and r.json()["created"] == 1 and len(r.json()["invalid"]) == 1
    assert client.post(f"{API}/auth/login", json={"email": mail, "password": "123456785"}).status_code == 401   # dry-run no crea

    r = client.post(f"{API}/admin/students/import", headers=teacher["headers"], files=csv_file(data))
    body = r.json()
    assert body["created"] == 1 and "123456785" not in r.text and "12.345.678" not in r.text      # el RUT no se devuelve

    login = client.post(f"{API}/auth/login", json={"email": mail, "password": "123456785"})
    assert login.status_code == 200
    j = login.json()
    assert j["user"]["must_change_password"] is True and j["user"]["name"] == "Ana Pérez" and j["user"]["is_verified"] is True
    hdr = {"Authorization": f"Bearer {j['access_token']}"}

    # con clave provisoria solo se puede cambiar la clave
    blocked = client.get(f"{API}/exercises", headers=hdr)
    assert blocked.status_code == 403 and blocked.json()["detail"]["code"] == "password_change_required"
    assert client.get(f"{API}/users/me", headers=hdr).status_code == 200

    assert client.post(f"{API}/auth/change-password", headers=hdr, json={"current_password": "000", "new_password": "NuevaClave123"}).status_code == 400
    assert client.post(f"{API}/auth/change-password", headers=hdr, json={"current_password": "123456785", "new_password": "corta"}).status_code == 400
    ok = client.post(f"{API}/auth/change-password", headers=hdr, json={"current_password": "123456785", "new_password": "NuevaClave123"})
    assert ok.status_code == 200
    assert client.get(f"{API}/exercises", headers=hdr).status_code == 200
    assert client.post(f"{API}/auth/login", json={"email": mail, "password": "123456785"}).status_code == 401
    assert client.post(f"{API}/auth/login", json={"email": mail, "password": "NuevaClave123"}).json()["user"]["must_change_password"] is False

    # reimportar: se omite, no se pisa la clave
    again = client.post(f"{API}/admin/students/import", headers=teacher["headers"], files=csv_file(data)).json()
    assert again["created"] == 0 and len(again["skipped_existing"]) == 1


def test_import_requires_teacher_and_valid_columns(client, student, teacher):
    assert client.post(f"{API}/admin/students/import", headers=student["headers"], files=csv_file("email,rut\na@b.cl,1-9\n")).status_code == 403
    r = client.post(f"{API}/admin/students/import", headers=teacher["headers"], files=csv_file("nombre,telefono\nx,y\n"))
    assert r.status_code == 400 and "email" in r.json()["detail"]


def test_teacher_resets_password(client, student, teacher):
    r = client.post(f"{API}/admin/students/{student['id']}/reset-password", headers=teacher["headers"], json={})
    assert r.status_code == 200
    temp = r.json()["temporary_password"]
    assert len(temp) >= 8
    login = client.post(f"{API}/auth/login", json={"email": student["email"], "password": temp})
    assert login.status_code == 200 and login.json()["user"]["must_change_password"] is True
    assert client.post(f"{API}/auth/login", json={"email": student["email"], "password": "Clave12345!"}).status_code == 401
    assert client.post(f"{API}/admin/students/{student['id']}/reset-password", headers=student["headers"], json={}).status_code in (401, 403)


# ---------------- RLS en la base (solo si se corre con el rol formulab_app) ----------------
needs_rls = pytest.mark.skipif(not APP_URL, reason="define TEST_APP_DATABASE_URL para probar RLS con el rol formulab_app")


def _as(engine, uid, role):
    conn = engine.connect()
    trans = conn.begin()
    conn.execute(text("select set_config('app.uid', :u, true), set_config('app.role', :r, true)"), {"u": uid or "", "r": role})
    return conn, trans


@needs_rls
def test_rls_students_only_see_their_own_rows(client, exercises, fake_ai):
    import tests.conftest as cf   # noqa: F401
    def new_student():
        email = f"rls_{uuid.uuid4().hex[:8]}@test.cl"
        d = client.post(f"{API}/auth/register", json={"email": email, "name": "RLS", "password": "Clave12345!"}).json()
        hdr = {"Authorization": f"Bearer {d['access_token']}"}
        client.post(f"{API}/submissions", headers=hdr, json={"exercise_id": exercises["easy"][0], "content": "x"})
        return d["user"]["id"], email, hdr
    a, a_mail, a_hdr = new_student()
    b, b_mail, _ = new_student()

    eng = create_engine(APP_URL)
    try:
        conn, tr = _as(eng, a, "student")
        assert conn.execute(text("select count(*) from submissions where user_id = :b"), {"b": b}).scalar() == 0
        assert conn.execute(text("select count(*) from submissions where user_id = :a"), {"a": a}).scalar() >= 1
        assert conn.execute(text("select count(*) from users")).scalar() == 1                      # solo su propia fila
        assert conn.execute(text("select count(*) from ra_tracking where user_id = :b"), {"b": b}).scalar() == 0
        # no puede modificar a otro ni hacerse profesor
        assert conn.execute(text("update users set xp = 999999 where id = :b"), {"b": b}).rowcount == 0
        tr.rollback(); conn.close()

        conn, tr = _as(eng, a, "student")
        with pytest.raises(DBAPIError):
            conn.execute(text("update users set role = 'teacher' where id = :a"), {"a": a})       # sin privilegio sobre la columna
        tr.rollback(); conn.close()

        conn, tr = _as(eng, a, "student")
        with pytest.raises(DBAPIError):
            conn.execute(text("insert into submissions (id, user_id, exercise_id, content) select gen_random_uuid(), :b, id, 'x' from exercises limit 1"), {"b": b})
        tr.rollback(); conn.close()

        conn, tr = _as(eng, a, "student")
        # el estudiante no puede editar sus puntajes: la política UPDATE no le deja ninguna fila (0 filas afectadas)
        assert conn.execute(text("update submissions set score = 100 where user_id = :a"), {"a": a}).rowcount == 0
        tr.rollback(); conn.close()

        conn, tr = _as(eng, None, "")            # sin contexto: no ve nada
        assert conn.execute(text("select count(*) from users")).scalar() == 0
        assert conn.execute(text("select count(*) from submissions")).scalar() == 0
        tr.rollback(); conn.close()

        conn, tr = _as(eng, "00000000-0000-0000-0000-000000000001", "teacher")   # docente: ve todo
        assert conn.execute(text("select count(*) from submissions where user_id in (:a, :b)"), {"a": a, "b": b}).scalar() >= 2
        assert conn.execute(text("select count(*) from users")).scalar() >= 3
        tr.rollback(); conn.close()

        conn, tr = _as(eng, a, "student")        # ranking: solo datos mínimos, sin correo ni nombre real
        cols = [r[0] for r in conn.execute(text("select column_name from information_schema.columns where table_name = 'leaderboard_view'"))]
        assert "email" not in cols and "name" not in cols and "display_name" in cols
        assert conn.execute(text("select count(*) from leaderboard_view")).scalar() >= 2
        tr.rollback(); conn.close()
    finally:
        eng.dispose()

    # y a través de la API: el estudiante A no puede leer el envío de B
    sub_b = client.get(f"{API}/submissions/exercise/{exercises['easy'][0]}", headers=a_hdr).json()
    assert all(s["id"] for s in sub_b) and len(sub_b) == 1
    lb = client.get(f"{API}/users/leaderboard", headers=a_hdr).json()
    assert a_mail not in str(lb) and b_mail not in str(lb)
