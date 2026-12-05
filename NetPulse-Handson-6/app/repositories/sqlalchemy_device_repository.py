from datetime import timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AlertRow, DeviceRow
from app.models import AlertResponse, DeviceCreate, DeviceResponse, DeviceStatus
from app.repositories.contracts import DeviceRepository


class SQLAlchemyDeviceRepository(DeviceRepository):
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_device(self, device: DeviceCreate) -> DeviceResponse:
        row = DeviceRow(
            device_id=device.device_id,
            name=device.name,
            device_type=device.device_type.value,
            ip_address=device.ip_address,
            status=device.status.value,
        )
        self._session.add(row)
        self._session.flush()
        return self._to_device_response(row)

    def list_devices(self) -> list[DeviceResponse]:
        rows = self._session.scalars(
            select(DeviceRow).order_by(DeviceRow.device_id)
        ).all()
        return [self._to_device_response(row) for row in rows]

    def get_device(self, device_id: str) -> DeviceResponse | None:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        return self._to_device_response(row) if row is not None else None

    def update_status(
        self, device_id: str, status: DeviceStatus
    ) -> DeviceResponse | None:
        row = self._session.scalar(
            select(DeviceRow).where(DeviceRow.device_id == device_id)
        )
        if row is None:
            return None
        row.status = status.value
        self._session.flush()
        return self._to_device_response(row)

    def save_alert(self, alert: AlertResponse | dict[str, Any]) -> AlertResponse:
        response = alert if isinstance(alert, AlertResponse) else AlertResponse(**alert)
        row = AlertRow(
            device_id=response.device_id,
            message=response.message,
            timestamp=response.timestamp,
        )
        self._session.add(row)
        self._session.flush()
        return self._to_alert_response(row)

    def list_alerts(self) -> list[AlertResponse]:
        rows = self._session.scalars(select(AlertRow).order_by(AlertRow.id)).all()
        return [self._to_alert_response(row) for row in rows]

    @staticmethod
    def _to_device_response(row: DeviceRow) -> DeviceResponse:
        return DeviceResponse(
            device_id=row.device_id,
            name=row.name,
            device_type=row.device_type,
            ip_address=row.ip_address,
            status=row.status,
        )

    @staticmethod
    def _to_alert_response(row: AlertRow) -> AlertResponse:
        timestamp = row.timestamp
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)
        return AlertResponse(
            device_id=row.device_id,
            message=row.message,
            timestamp=timestamp,
        )