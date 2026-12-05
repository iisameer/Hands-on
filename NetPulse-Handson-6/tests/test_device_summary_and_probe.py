import asyncio

import pytest

from app.models import DeviceCreate, DeviceStatus
from app.repositories.device_repository import InMemoryDeviceRepository
from app.services.device_service import DeviceService
from app.services.probe import simulate_device_probe


@pytest.fixture
def repository() -> InMemoryDeviceRepository:
    return InMemoryDeviceRepository()


@pytest.fixture
def service(repository: InMemoryDeviceRepository) -> DeviceService:
    return DeviceService(repository)


def make_device(
    device_id: str,
    device_type: str,
    ip_address: str,
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name=device_id,
        device_type=device_type,
        ip_address=ip_address,
    )


def test_empty_summary(service: DeviceService) -> None:
    assert service.get_device_summary().model_dump() == {
        "total_devices": 0,
        "online_count": 0,
        "offline_count": 0,
        "device_types": [],
    }


def test_summary_counts_statuses_and_sorts_unique_types(
    service: DeviceService,
) -> None:
    service.register(make_device("RTR-101", "router", "192.168.10.1"))
    service.register(make_device("SW-102", "switch", "192.168.10.2"))
    service.register(make_device("RTR-103", "router", "192.168.10.3"))
    service.update_status("RTR-101", DeviceStatus.OFFLINE)

    summary = service.get_device_summary()
    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_probe_returns_simulated_result() -> None:
    result = asyncio.run(simulate_device_probe("RTR-101"))
    assert result == {
        "device_id": "RTR-101",
        "reachable": True,
        "simulated": True,
    }
