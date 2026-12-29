"""
Įrenginių API maršrutai: žemėlapis ir vieno įrenginio detalės.
"""
from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.dependencies import get_device_details, get_device_monitor, require_auth
from app.models.schemas import DeviceDetails, DeviceMap
from app.services.device_details import DeviceDetailsService, DeviceNotFound
from app.services.device_monitor import DeviceMonitor

router = APIRouter(prefix="/api/devices", tags=["devices"], dependencies=[Depends(require_auth)])


@router.get("/map", response_model=DeviceMap)
async def device_map(
    monitor: Annotated[DeviceMonitor, Depends(get_device_monitor)],
) -> DeviceMap:
    """Įrenginių žemėlapis: savas serveris ir žurnaluose aptikti kompiuteriai su gyva statistika."""
    return DeviceMap(**await monitor.build_map())


@router.get("/{key}/details", response_model=DeviceDetails)
async def device_details(
    key: str,
    service: Annotated[DeviceDetailsService, Depends(get_device_details)],
) -> DeviceDetails:
    """Vieno įrenginio detalės: būsena (CPU, atmintis, programos), paskutiniai veiksmai, įspėjimai."""
    try:
        return await service.details(key)
    except DeviceNotFound:
        raise HTTPException(status_code=404, detail="Įrenginys nerastas")
