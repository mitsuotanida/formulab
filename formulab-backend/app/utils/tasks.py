"""Ejecución de tareas diferidas (correos, evaluación con IA).

En un servidor tradicional se usan BackgroundTasks (corren después de responder).
En Vercel (funciones serverless) el proceso puede congelarse al responder, por eso allí
las tareas se ejecutan ANTES de responder.
"""
import logging
from typing import Callable
from fastapi import BackgroundTasks
from app.config import settings

log = logging.getLogger("formulab.tasks")


def run_task(background_tasks: BackgroundTasks, fn: Callable, *args) -> None:
    if settings.serverless:
        try:
            fn(*args)
        except Exception:  # noqa: BLE001 — una tarea secundaria no debe romper la respuesta
            log.exception("Falló la tarea %s", getattr(fn, "__name__", fn))
    else:
        background_tasks.add_task(fn, *args)
