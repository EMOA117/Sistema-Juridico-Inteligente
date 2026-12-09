"""Núcleo transaccional (core-api). Ejecutar: uvicorn api.main:app --app-dir src --port 8000"""
import logging
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from compartido import errores
from compartido.bd import cerrar_pools
from compartido.config import config
from modulos.administracion.router import router as administracion
from modulos.canalizacion.router import router as canalizacion
from modulos.documentos.router import router as documentos
from modulos.ia_router import router as ia
from modulos.identidad.router import admin as personal, router as identidad
from modulos.judicial.router import router as judicial
from modulos.notificaciones.router import router as notificaciones
from modulos.odr.router import publico as invitaciones, router as odr
from modulos.orientacion.router import router as orientacion

ROUTERS = [identidad, personal, orientacion, odr, invitaciones, canalizacion, judicial, administracion, notificaciones, documentos, ia]


def _ciclo_tareas(detener: threading.Event) -> None:
    from tareas import envio_notificaciones, eventos_pendientes, vencimiento_invitaciones
    log = logging.getLogger("tareas.integradas")
    cfg = config()
    ultima_diaria = 0.0
    while not detener.is_set():
        try:
            eventos_pendientes.procesar()
            if cfg.smtp_host and cfg.smtp_host.lower() not in ("", "none", "desactivado"):
                envio_notificaciones.despachar_lote()
            if time.time() - ultima_diaria > 3600:
                ultima_diaria = time.time()
                vencimiento_invitaciones.ejecutar()
        except Exception:  # noqa: BLE001
            log.exception("Error en ciclo integrado de tareas")
        detener.wait(cfg.intervalo_tareas_s)


@asynccontextmanager
async def ciclo(_: FastAPI):
    detener = threading.Event()
    if config().sembrar_demo:
        # Proceso aparte: la siembra recorre la API con su propia configuración y no bloquea el arranque.
        subprocess.Popen([sys.executable, "-m", "herramientas.semilla"], cwd=Path(__file__).resolve().parents[1])
    if config().tareas_integradas:
        threading.Thread(target=_ciclo_tareas, args=(detener,), daemon=True).start()
    yield
    detener.set()
    cerrar_pools()


def _normalizar_origen(valor: str) -> str:
    limpio = valor.strip().rstrip("/")
    partes = urlsplit(limpio)
    if partes.scheme and partes.netloc:
        return f"{partes.scheme}://{partes.netloc}"
    return limpio


def crear_app() -> FastAPI:
    app = FastAPI(title="Sistema Jurídico Inteligente · core-api", version="0.2.0", lifespan=ciclo)
    cfg = config()
    origenes = list({_normalizar_origen(o) for o in cfg.origen_web.split(",") if o.strip()})
    regex_nube = r"^https://[a-zA-Z0-9-]+\.vercel\.app$" if cfg.modo_demo_nube else None
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origenes,
        allow_origin_regex=regex_nube,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
    )
    errores.instalar(app)
    for r in ROUTERS:
        app.include_router(r)

    @app.get("/salud")
    def salud():
        return {"estado": "ok"}

    return app


app = crear_app()
