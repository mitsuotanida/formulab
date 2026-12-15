import json
import re
import time
import anthropic
from app.config import settings
from app.prompts.evaluate_formulation import PROMPT_VERSION

_client: anthropic.Anthropic | None = None

MAX_COMPONENT = {"variables": 25, "objective": 25, "constraints": 40, "classification": 10}
CODE_RE = re.compile(r"^[VOCKN]\d{2}$")


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=settings.ai_timeout_seconds, max_retries=0)
    return _client


def response_text(response) -> str:
    """Texto de la respuesta. Con razonamiento activo, content[0] puede ser un bloque 'thinking': se unen solo los de texto."""
    if getattr(response, "stop_reason", None) == "refusal":
        raise RuntimeError("La IA rechazó la solicitud (refusal)")
    text = "".join(b.text for b in response.content if getattr(b, "type", None) == "text")
    if not text.strip():
        raise ValueError("La IA no devolvió texto (stop_reason=%s)" % getattr(response, "stop_reason", None))
    return text


def extract_json(text: str) -> dict:
    """Extrae el primer objeto JSON de la respuesta (tolera ```json ... ``` y texto alrededor)."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).rstrip("`").strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end < start:
        raise ValueError("La IA no devolvió JSON")
    return json.loads(text[start:end + 1])


def generate_exercise(
    exercise_type: str,
    domain: str,
    difficulty: str,
    ra_focus: list[int],
    custom_context: str | None = None,
) -> dict:
    from app.prompts.generate_exercise import SYSTEM_PROMPT, build_generation_messages
    messages = build_generation_messages(exercise_type, domain, difficulty, ra_focus, custom_context)
    response = _get_client().messages.create(
        model=settings.ai_model,
        max_tokens=4000,
        system=SYSTEM_PROMPT,
        messages=messages,
        extra_body={"output_config": {"effort": settings.ai_effort}},
    )
    return extract_json(response_text(response))


def _clamp_int(value, lo: int, hi: int) -> int:
    try:
        v = int(round(float(value)))
    except (TypeError, ValueError):
        v = 0
    return max(lo, min(hi, v))


def _str(value, limit: int = 1500) -> str:
    return str(value or "").strip()[:limit]


def _str_list(value, max_items: int, limit: int = 600) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_str(v, limit) for v in value if str(v or "").strip()][:max_items]


def normalize_feedback(raw: dict) -> dict:
    """Valida y normaliza la respuesta de la IA. El puntaje total SIEMPRE es la suma de los componentes."""
    fb: dict = {}
    total = 0
    for key, mx in MAX_COMPONENT.items():
        comp = raw.get(key) if isinstance(raw.get(key), dict) else {}
        score = _clamp_int(comp.get("score"), 0, mx)
        total += score
        fb[key] = {"score": score, "max": mx, "comment": _str(comp.get("comment"))}
    fb["score"] = total

    errors = []
    for e in (raw.get("errors") or [])[:5]:
        if not isinstance(e, dict):
            continue
        code = _str(e.get("code"), 4).upper()
        errors.append({
            "code": code if CODE_RE.match(code) else "N01",
            "severity": e.get("severity") if e.get("severity") in ("alta", "media", "baja") else "media",
            "where": _str(e.get("where"), 200),
            "what": _str(e.get("what")),
            "why": _str(e.get("why")),
            "how_to_fix": _str(e.get("how_to_fix")),
        })
    fb["errors"] = errors
    codes = [c for c in _str_list(raw.get("error_codes"), 12, 4) if CODE_RE.match(c.upper())]
    fb["error_codes"] = sorted({c.upper() for c in codes} | {e["code"] for e in errors})

    fb["overall"] = _str(raw.get("overall"), 1200)
    fb["strengths"] = _str_list(raw.get("strengths"), 3)
    fb["priority_fixes"] = [re.sub(r"^\s*\d+[.)]\s*", "", x) for x in _str_list(raw.get("priority_fixes"), 3)]
    fb["hints"] = _str_list(raw.get("hints"), 3)
    fb["next_step"] = _str(raw.get("next_step"), 500)
    fb["classification_ok"] = bool(raw.get("classification_ok"))
    fb["confidence"] = raw.get("confidence") if raw.get("confidence") in ("alta", "media", "baja") else "media"
    fb["needs_human_review"] = bool(raw.get("needs_human_review"))
    return fb


def evaluate_formulation(
    *,
    statement_text: str,
    reference_solution: dict,
    student_submission: str,
    level_label: str = "Básico",
    attempt_number: int = 1,
    previous_attempts: list[dict] | None = None,
) -> tuple[dict, dict]:
    """Evalúa la formulación. Devuelve (feedback_normalizado, metadatos_de_la_llamada)."""
    from app.prompts.evaluate_formulation import EVALUATION_SYSTEM_PROMPT, build_evaluation_messages
    messages = build_evaluation_messages(
        "", None, reference_solution, student_submission,
        level_label=level_label, attempt_number=attempt_number,
        previous_attempts=previous_attempts, statement_text=statement_text,
    )
    last_error: Exception | None = None
    started = time.monotonic()
    for attempt in (1, 2):          # un reintento si la IA devuelve JSON inválido (solo si queda tiempo)
        if attempt == 2 and time.monotonic() - started > settings.ai_timeout_seconds / 2:
            break
        t0 = time.monotonic()
        response = _get_client().messages.create(
            model=settings.ai_model,
            max_tokens=settings.ai_max_tokens,
            # El prompt fijo va en caché: las siguientes correcciones leen esos tokens a una fracción del precio.
            system=[{"type": "text", "text": EVALUATION_SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=messages,
            extra_body={"output_config": {"effort": settings.ai_effort}},
        )
        latency_ms = int((time.monotonic() - t0) * 1000)
        try:
            fb = normalize_feedback(extract_json(response_text(response)))
            usage = getattr(response, "usage", None)
            meta = {
                "model": settings.ai_model, "prompt_version": PROMPT_VERSION, "latency_ms": latency_ms,
                "llm_calls": attempt,
                "input_tokens": getattr(usage, "input_tokens", None), "output_tokens": getattr(usage, "output_tokens", None),
                "cache_read_tokens": getattr(usage, "cache_read_input_tokens", None),
                "cache_write_tokens": getattr(usage, "cache_creation_input_tokens", None),
                "stop_reason": getattr(response, "stop_reason", None),
            }
            return fb, meta
        except (ValueError, json.JSONDecodeError) as e:
            last_error = e
    raise RuntimeError(f"La IA devolvió una respuesta inválida: {last_error}")
