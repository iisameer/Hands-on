from fastapi import APIRouter, HTTPException, status

from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    StatusUpdate,
)
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


def create_devices_router(service: DeviceService) -> APIRouter:
    router = APIRouter()

    @router.post(
        "/devices",
        response_model=DeviceResponse,
        status_code=status.HTTP_201_CREATED,
        responses={409: {"description": "A device with this ID already exists."}},
    )
    def register_device(device: DeviceCreate) -> DeviceResponse:
        try:
            return service.register(device)
        except DeviceAlreadyExistsError as exc:
            raise HTTPException(status_code=409, detail="Device already exists") from exc

    @router.get("/devices", response_model=list[DeviceResponse])
    def list_devices() -> list[DeviceResponse]:
        return service.list()

    @router.get(
        "/devices/{device_id}",
        response_model=DeviceResponse,
        responses={404: {"description": "Device not found."}},
    )
    def get_device(device_id: str) -> DeviceResponse:
        try:
            return service.get(device_id)
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Device not found") from exc

    @router.patch(
        "/devices/{device_id}/status",
        response_model=DeviceResponse,
        responses={404: {"description": "Device not found."}},
    )
    def update_device_status(
        device_id: str, update: StatusUpdate
    ) -> DeviceResponse:
        try:
            return service.update_status(device_id, update.status)
        except DeviceNotFoundError as exc:
            raise HTTPException(status_code=404, detail="Device not found") from exc

    @router.get("/alerts", response_model=list[AlertResponse])
    def list_alerts() -> list[AlertResponse]:
        return service.list_alerts()

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return router