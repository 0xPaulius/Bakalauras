"""
Pranešimų kanalo (webhook) nustatymų ir bandomojo pranešimo API maršrutai.
"""
from __future__ import annotations

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_notifier, require_admin
from app.models.schemas import NotificationSettings
from app.services.notifier import VALID_SEVERITIES, Notifier, failure_reason, is_valid_webhook

logger = logging.getLogger(__name__)

# Visi maršrutai — tik admin: webhook URL yra slaptas (juo galima rašyti į komandos kanalą).
router = APIRouter(
    prefix="/api/notifications",
    tags=["notifications"],
    dependencies=[Depends(require_admin)],
)


@router.get("/settings", response_model=NotificationSettings)
async def get_settings(
    notifier: Annotated[Notifier, Depends(get_notifier)],
) -> NotificationSettings:
    """Dabartiniai pranešimų nustatymai."""
    return NotificationSettings(**notifier.load_settings())


@router.put("/settings", response_model=NotificationSettings)
async def update_settings(
    payload: NotificationSettings,
    notifier: Annotated[Notifier, Depends(get_notifier)],
) -> NotificationSettings:
    """Išsaugo pranešimų nustatymus."""
    if payload.min_severity not in VALID_SEVERITIES:
        raise HTTPException(status_code=400, detail="Netinkamas pavojaus lygis")
    if payload.webhook_url and not is_valid_webhook(payload.webhook_url):
        raise HTTPException(status_code=400, detail="Netinkamas pranešimų adresas (naudokite HTTP arba HTTPS)")
    if payload.enabled and not payload.webhook_url:
        raise HTTPException(status_code=400, detail="Įjungę pranešimus nurodykite jų adresą")
    try:
        notifier.save_settings(payload.model_dump())
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Nepavyko išsaugoti pakeitimo") from exc
    return payload


@router.post("/test")
async def test_notification(
    payload: NotificationSettings,
    notifier: Annotated[Notifier, Depends(get_notifier)],
) -> dict:
    """Išsiunčia testinį pranešimą į nurodytą (arba išsaugotą) webhook."""
    url = payload.webhook_url or notifier.load_settings()["webhook_url"]
    if not url:
        raise HTTPException(status_code=400, detail="Pranešimų adresas nenurodytas")
    try:
        await notifier.send_text("Testas: pranešimų kanalas veikia.", url)
    except Exception as exc:
        # Visas klaidos tekstas nerodomas, nes jame gali būti slaptas kanalo adresas.
        reason = failure_reason(exc)
        logger.warning("Bandomasis pranešimas neišsiųstas (%s)", reason)
        raise HTTPException(status_code=502, detail=f"Nepavyko išsiųsti bandomojo pranešimo ({reason})") from exc
    return {"detail": "Testinis pranešimas išsiųstas"}
