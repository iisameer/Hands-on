from datetime import datetime
from typing import Any

from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.contracts import DeviceRepository


class InMemoryDeviceRepository(DeviceRepository):
    def __init__(self) -> None:
        self._devices: dict[str, DeviceResponse] = {}
        self._alerts: list[AlertResponse] = []

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        stored = DeviceResponse(**device.model_dump())
        self._devices[stored.device_id] = stored
        return stored.model_copy()

    def list_devices(self) -> list[DeviceResponse]:
        return [device.model_copy() for device in self._devices.values()]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        return device.model_copy() if device is not None else None

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None:
        device = self._devices.get(device_id)
        if device is None:
            return None
        updated = device.model_copy(update={"status": status})
        self._devices[device_id] = updated
        return updated.model_copy()

    def save_alert(self, alert: AlertResponse | dict[str, Any]) -> AlertResponse:
        stored = alert if isinstance(alert, AlertResponse) else AlertResponse(**alert)
        self._alerts.append(stored.model_copy())
        return stored.model_copy()

    def list_alerts(self) -> list[AlertResponse]:
        return [alert.model_copy() for alert in self._alerts]