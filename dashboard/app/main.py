"""
Valdymo skydelis: pagrindinis FastAPI programos modulis.

Autorius: Paulius Turauskas
Bakalauro darbas: Centralizuota žurnalų analizės ir anomalijų
                 aptikimo sistema mažoms įmonėms
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import random
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

from app.routers import (
    alerts,
    attack,
    auth,
    devices,
    health,
    notifications,
    stream,
    traffic,
)
from app.services.alert_reader import AlertReader
from app.services.device_details import DeviceDetailsService
from app.services.device_monitor import DeviceMonitor
from app.services.device_registry import DeviceRegistry
from app.services.health_checker import HealthChecker
from app.services.host_info import HostInfo
from app.services.loki_client import AsyncLokiClient
from app.services.notifier import RECENT_ALERTS, Notifier
from app.services.syslog_emitter import SyslogEmitter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
# httpx kiekvieną užklausą registruoja INFO lygiu su visu adresu, o pokalbių kanalo adrese
# būna slaptas raktas. Todėl į žurnalą patenka tik šių bibliotekų perspėjimai ir klaidos.
for _library in ("httpx", "httpcore"):
    logging.getLogger(_library).setLevel(logging.WARNING)
logger = logging.getLogger("dashboard")

LOKI_URL = os.getenv("LOKI_URL", "http://loki:3100")
STATIC_DIR = Path(__file__).parent / "static"

MAX_BODY_BYTES = 65_536   # didžiausia skydelio užklausa yra kelių šimtų baitų
NORMAL_TRAFFIC_INTERVAL = int(os.getenv("NORMAL_TRAFFIC_INTERVAL", "5"))   # s
NOTIFY_INTERVAL = int(os.getenv("NOTIFY_INTERVAL", "10"))   # s
# Sintetinis demonstracinis srautas. Laboratorijos eksperimentų metu išjungiamas
# (SYNTHETIC_TRAFFIC=false), kad emiterio šablonai neiškreiptų baseline'ų ir FPR.
SYNTHETIC_TRAFFIC = os.getenv("SYNTHETIC_TRAFFIC", "true").strip().lower() not in {"0", "false", "no"}


async def _normal_traffic_loop(registry: DeviceRegistry, emitter: SyslogEmitter) -> None:
    """Siunčia normalų srautą už demonstracinius (`synthetic`) įrenginius. Kiti žurnalus siunčia patys."""
    while True:
        await asyncio.sleep(NORMAL_TRAFFIC_INTERVAL)
        try:
            for device in registry.list_all():
                if device.get("enabled", True) and device.get("synthetic", True):
                    emitter.emit_normal_for_device(device, count=random.randint(1, 3))
        except Exception as exc:  # foninis ciklas neturi sustoti
            logger.warning("Normalaus srauto generavimo klaida: %s", exc)


async def _notifier_loop(notifier: Notifier, alert_reader: AlertReader) -> None:
    """Periodiškai siunčia naujus įspėjimus į webhook (jei įjungta nustatymuose)."""
    resumed = False
    while True:
        try:
            # AlertReader grąžina naujausius pirmus — siuntimui reikia seniausių pirmų.
            recent = list(reversed(alert_reader.read_recent(RECENT_ALERTS)))
            if not resumed:
                notifier.resume(a.id for a in recent)
                resumed = True
            await notifier.process_new(recent)
        except Exception as exc:  # foninis ciklas neturi sustoti
            logger.warning("Pranešimų ciklo klaida: %s", exc)
        await asyncio.sleep(NOTIFY_INTERVAL)


def _create_services(app: FastAPI, client: httpx.AsyncClient, demo_mode: bool) -> None:
    """Sukuria paslaugas ir įrašo jas į app.state."""
    state = app.state
    state.stream_tickets = {}
    state.loki = AsyncLokiClient(base_url=LOKI_URL, client=client)
    state.health_checker = HealthChecker(loki=state.loki, client=client, demo_mode=demo_mode)
    state.alert_reader = AlertReader()
    state.device_registry = DeviceRegistry()
    state.syslog_emitter = SyslogEmitter()
    state.host_info = HostInfo()
    state.device_monitor = DeviceMonitor(
        loki=state.loki,
        registry=state.device_registry,
        alert_reader=state.alert_reader,
        host_info=state.host_info,
    )
    state.device_details = DeviceDetailsService(
        loki=state.loki,
        registry=state.device_registry,
        alert_reader=state.alert_reader,
        host_info=state.host_info,
    )
    state.notifier = Notifier(client)


async def _stop(task: asyncio.Task | None) -> None:
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.get_user_store()   # be pirmojo administratoriaus skydelis nepaleidžiamas
    auth._secret()          # vienu metu gautos pirmosios užklausos nesukurtų kelių skirtingų raktų
    async with httpx.AsyncClient() as client:
        demo_mode = SYNTHETIC_TRAFFIC and os.getenv("DEMO_ON_START") == "true"
        _create_services(app, client, demo_mode)
        registry, emitter = app.state.device_registry, app.state.syslog_emitter
        traffic_task = asyncio.create_task(
            _normal_traffic_loop(registry, emitter)
        ) if SYNTHETIC_TRAFFIC else None
        if not SYNTHETIC_TRAFFIC:
            logger.info("Sintetinis srautas išjungtas (SYNTHETIC_TRAFFIC=false)")
        # Tik vietinei gynimo demonstracijai. Į kolektorių siunčiami sintetiniai žurnalai.
        if demo_mode:
            web, router = devices.demo_targets(registry)
            if web and router:
                emitter.simulate_attack("full", web, router)
        notifier_task = asyncio.create_task(_notifier_loop(app.state.notifier, app.state.alert_reader))
        logger.info("Dashboard paleistas. Loki URL: %s", LOKI_URL)
        try:
            yield
        finally:
            await _stop(notifier_task)
            await _stop(traffic_task)
            emitter.close()
    logger.info("Dashboard sustabdytas.")


# Dokumentacija įjungiama tik vietinei plėtrai.
ENABLE_DOCS = os.getenv("DASHBOARD_API_DOCS", "false").lower() == "true"

app = FastAPI(
    title="Valdymo skydelis",
    description="Žurnalų analizės sistemos valdymo skydelis",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
    redoc_url=None,
)


@app.middleware("http")
async def limit_body_and_cache(request, call_next):
    # Be šios ribos ir neprisijungęs siuntėjas viena didele užklausa galėtų užimti visą atmintį.
    if ("transfer-encoding" in request.headers
            or int(request.headers.get("content-length", 0)) > MAX_BODY_BYTES):
        return Response(status_code=413)
    response = await call_next(request)
    # Sąsają sudaro keli ES moduliai be versijų žymų. Be šios antraštės naršyklė po atnaujinimo galėtų
    # kartu naudoti senus ir naujus modulius. no-cache reiškia, kad ETag tikrinamas kas kartą.
    path = request.url.path
    if path in ("/", "/login") or path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


app.include_router(auth.router)
app.include_router(traffic.router)
app.include_router(alerts.router)
app.include_router(health.router)
app.include_router(devices.router)
app.include_router(stream.router)
app.include_router(notifications.router)
app.include_router(attack.router)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/login", include_in_schema=False)
async def login_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "login.html")
