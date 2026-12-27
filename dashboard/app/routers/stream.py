"""
Tiesioginių atnaujinimų (Server-Sent Events) maršrutas: tie patys duomenys kaip REST maršrutuose.

Naršyklės EventSource negali siųsti `Authorization` antraštės, o adresas patenka į serverio
žurnalą. Todėl adrese perduodamas vienkartinis raktas, gautas autentifikuota POST užklausa.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import secrets
from collections.abc import Awaitable
from time import monotonic

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.dependencies import require_auth
from app.routers.alerts import get_alerts_recent
from app.routers.auth import session_active
from app.routers.health import get_health_status
from app.routers.traffic import get_traffic_current

logger = logging.getLogger(__name__)

router = APIRouter(tags=["stream"])

STREAM_INTERVAL = float(os.getenv("STREAM_INTERVAL", "5"))   # s
# Kaip /api/alerts/recent?limit=100 (main.js): iš visų jų klientas skaičiuoja paskutinės valandos
# grėsmes, o lentelėse rodo 20 naujausių.
ALERT_WINDOW_LIMIT = 100

TICKET_TTL = 15             # vienkartinio rakto galiojimas sekundėmis
MAX_TICKETS_PER_USER = 8    # tiek dar nepanaudotų raktų vienu metu gali turėti vienas naudotojas


async def _as_json(answer: Awaitable[BaseModel]) -> dict:
    return (await answer).model_dump(mode="json")


def _sse(event: str, payload: dict, last: dict[str, str]) -> str:
    """SSE įvykis arba tuščia eilutė, jei nuo praėjusio karto duomenys nepasikeitė."""
    data = json.dumps(payload, ensure_ascii=False, default=str)
    if last.get(event) == data:
        return ""
    last[event] = data
    return f"event: {event}\ndata: {data}\n\n"


def _pending_tickets(tickets: dict[str, tuple[float, dict]], user: str, now: float) -> dict[str, tuple[float, dict]]:
    """
    Raktai, paliekami prieš išduodant naują naudotojui `user`. Atmetami pasibaigę ir, pasiekus
    ribą, seniausi jo paties raktai, todėl vienas naudotojas negali užpildyti saugyklos.
    """
    live = {key: entry for key, entry in tickets.items() if entry[0] > now}
    own = sorted((key for key, entry in live.items() if entry[1].get("u") == user),
                 key=lambda key: live[key][0])
    surplus = set(own[:max(0, len(own) - (MAX_TICKETS_PER_USER - 1))])
    return {key: entry for key, entry in live.items() if key not in surplus}


@router.post("/api/stream/ticket")
async def issue_ticket(request: Request, response: Response, claims: dict = Depends(require_auth)):
    # Vienas Uvicorn procesas. Tarp saugyklos skaitymo ir pakeitimo nėra await.
    state = request.app.state
    now = monotonic()
    key = secrets.token_urlsafe(32)
    state.stream_tickets = {**_pending_tickets(state.stream_tickets, claims["u"], now),
                            key: (now + TICKET_TTL, claims)}
    response.headers["Cache-Control"] = "no-store"
    return {"ticket": key}


@router.get("/api/stream")
async def stream(request: Request, ticket: str = "") -> StreamingResponse:
    """
    SSE srautas: įvykis siunčiamas, kai pasikeičia jo duomenys. Į `health` ir `devices` įeina ir
    sudarymo laikas, todėl jie siunčiami po kiekvieno naujo patikrinimo.
    """
    app_state = request.app.state
    # Vienkartinis raktas pašalinamas prieš pirmą asinchroninę operaciją.
    entry = app_state.stream_tickets.pop(ticket, None)
    if entry is None or entry[0] <= monotonic() or not session_active(entry[1]):
        raise HTTPException(status_code=401, detail="Negaliojantis srauto raktas")
    claims = entry[1]

    sources = {
        "health": lambda: _as_json(get_health_status(app_state.health_checker)),
        "traffic": lambda: _as_json(get_traffic_current(app_state.loki)),
        "alerts": lambda: _as_json(get_alerts_recent(app_state.alert_reader, limit=ALERT_WINDOW_LIMIT)),
        "devices": lambda: app_state.device_monitor.build_map(),
    }

    async def event_generator():
        last: dict[str, str] = {}
        failed: set[str] = set()    # šaltiniai, kurių klaida per šią jungtį jau įrašyta į žurnalą
        tick = 0
        # Sesija tikrinama kas ciklą: jai pasibaigus arba ištrynus naudotoją, srautas nutraukiamas.
        while not await request.is_disconnected() and session_active(claims):
            tick += 1
            for event, load in sources.items():
                # Žemėlapiui reikia kelių Loki užklausų, todėl jis tikrinamas rečiau.
                if event == "devices" and tick != 1 and tick % 3 != 0:
                    continue
                try:
                    chunk = _sse(event, await load(), last)
                except Exception as exc:  # vieno šaltinio klaida nesustabdo kitų
                    if event not in failed:
                        failed.add(event)
                        logger.warning("Tiesioginių atnaujinimų klaida (%s): %s", event, exc)
                    continue
                if chunk:
                    yield chunk

            # Siunčiama ir be pokyčių, kad jungtis nenutrūktų (taip pat per tarpinį serverį).
            yield ": ping\n\n"
            await asyncio.sleep(STREAM_INTERVAL)

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",  # išjungia buferinimą (jei prieš tai yra nginx)
    }
    return StreamingResponse(event_generator(), media_type="text/event-stream", headers=headers)
