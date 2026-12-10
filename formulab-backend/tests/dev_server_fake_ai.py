"""Servidor de desarrollo con una IA simulada (no gasta créditos ni necesita ANTHROPIC_API_KEY).

Uso (desde formulab-backend):  python tests/dev_server_fake_ai.py
El puntaje simulado crece con el largo de la respuesta, para poder probar la interfaz completa.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ANTHROPIC_API_KEY", "fake")

import uvicorn  # noqa: E402
from app.services import ai_service  # noqa: E402


def fake_evaluate(*, statement_text, reference_solution, student_submission, level_label="Básico",
                  attempt_number=1, previous_attempts=None):
    time.sleep(2)
    score = min(100, 25 + len(student_submission) // 6)
    comp = lambda mx: {"score": round(mx * score / 100), "max": mx, "comment": f"Comentario simulado para este componente (máx. {mx})."}  # noqa: E731
    raw = {
        "variables": comp(25), "objective": comp(25), "constraints": comp(40), "classification": comp(10),
        "overall": f"[IA simulada] Intento {attempt_number}, nivel {level_label}. Vas por buen camino.",
        "strengths": ["Identificaste una variable por producto."],
        "errors": [] if score >= 100 else [
            {"code": "C01", "severity": "alta", "where": "restricciones — recursos",
             "what": "Falta al menos una restricción de recurso.", "why": "El modelo podría proponer planes imposibles.",
             "how_to_fix": "Cuenta los recursos de la tabla: debe haber una restricción por cada uno."},
            {"code": "C04", "severity": "media", "where": "dominio", "what": "No declaraste la no negatividad.",
             "why": "Permitiría cantidades negativas.", "how_to_fix": "Cierra el modelo con la línea de dominio."}],
        "priority_fixes": [] if score >= 100 else ["Agrega las restricciones que faltan.", "Declara el dominio de las variables."],
        "hints": ["Subraya cada límite del enunciado."], "next_step": "Revisa el enunciado y tacha cada dato que ya modelaste.",
        "classification_ok": True, "confidence": "alta",
    }
    return ai_service.normalize_feedback(raw), {"model": "fake", "prompt_version": "fake", "latency_ms": 2000, "llm_calls": 1}


ai_service.evaluate_formulation = fake_evaluate

if __name__ == "__main__":
    from app.main import app
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
