from __future__ import annotations

from app.events import create_offline_alert
from app.logging_config import safe_device_id
from app.models import (
    AlertResponse,
    DeviceCreate,
    DeviceResponse,
    DeviceStatus,
    DeviceSummaryResponse,
    DeviceType,
)
from app.repositories.contracts import DeviceRepository
import structlog


class DeviceAlreadyExistsError(Exception):
    pass


class DeviceNotFoundError(Exception):
    pass


DEFAULT_PAGE_SIZE = 20


class DeviceService:
    def __init__(self, repository: DeviceRepository) -> None:
        self._repository = repository

    def register(self, device: DeviceCreate) -> DeviceResponse:
        if self._repository.get_device(device.device_id) is not None:
            raise DeviceAlreadyExistsError(device.device_id)
        registered = self._repository.add_device(device)
        structlog.get_logger(__name__).info(
            "device_registered",
            device_id=safe_device_id(registered.device_id),
            device_type=registered.device_type.value,
        )
        return registered

    def list(
        self,
        status: DeviceStatus | None = None,
        device_type: DeviceType | None = None,
        search: str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[DeviceResponse]:
        devices = self._repository.list_devices()
        if status is not None:
            devices = [device for device in devices if device.status == status]
        if device_type is not None:
            devices = [
                device for device in devices if device.device_type == device_type
            ]
        search_term = search.strip().casefold() if search else ""
        if search_term:
            devices = [
                device
                for device in devices
                if search_term
                in " ".join(
                    (device.device_id, device.name, device.ip_address)
                ).casefold()
            ]

        devices.sort(key=lambda device: device.device_id)
        if limit is None and offset is None:
            return devices

        page_size = limit if limit is not None else DEFAULT_PAGE_SIZE
        start = offset if offset is not None else 0
        return devices[start : start + page_size]

    def list_alerts(self) -> list[AlertResponse]:
        return self._repository.list_alerts()

    def get_device_summary(self) -> DeviceSummaryResponse:
        devices = self._repository.list_devices()
        status_counts = {
            DeviceStatus.ONLINE: 0,
            DeviceStatus.OFFLINE: 0,
        }
        device_types: set[str] = set()

        for device in devices:
            status_counts[device.status] += 1
            device_types.add(device.device_type.value)

        return DeviceSummaryResponse(
            total_devices=len(devices),
            online_count=status_counts[DeviceStatus.ONLINE],
            offline_count=status_counts[DeviceStatus.OFFLINE],
            device_types=sorted(device_types),
        )

    def get(self, device_id: str) -> DeviceResponse:
        device = self._repository.get_device(device_id)
        if device is None:
            raise DeviceNotFoundError(device_id)
        return device

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse:
        current = self._repository.get_device(device_id)
        if current is None:
            raise DeviceNotFoundError(device_id)

        updated = self._repository.update_status(device_id, status)
        if updated is None:
            raise DeviceNotFoundError(device_id)
        if current.status != status:
            structlog.get_logger(__name__).info(
                "device_status_changed",
                device_id=safe_device_id(device_id),
                previous_status=current.status.value,
                status=status.value,
            )
        if (
            current.status == DeviceStatus.ONLINE
            and status == DeviceStatus.OFFLINE
        ):
            create_offline_alert(self._repository, device_id)
        return updated