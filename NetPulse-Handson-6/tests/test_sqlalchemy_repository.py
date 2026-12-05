from collections.abc import Generator

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, create_session_dependency
from app.db.models import AlertRow
from app.models import DeviceCreate, DeviceStatus
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
    DeviceService,
)


@pytest.fixture
def session_factory(tmp_path) -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test-netpulse.db'}",
        connect_args={"check_same_thread": False},
    )
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    yield factory
    engine.dispose()


def make_device(
    device_id: str = "RTR-101",
    device_type: str = "router",
    ip_address: str = "192.168.10.1",
) -> DeviceCreate:
    return DeviceCreate(
        device_id=device_id,
        name=device_id,
        device_type=device_type,
        ip_address=ip_address,
    )


def test_create_read_update_and_persistence_across_sessions(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        repository.add_device(make_device())

    with session_factory.begin() as session:
        repository = SQLAlchemyDeviceRepository(session)
        device = repository.get_device("RTR-101")
        assert device is not None
        assert device.status == DeviceStatus.ONLINE
        updated = repository.update_status("RTR-101", DeviceStatus.OFFLINE)
        assert updated is not None
        assert updated.status == DeviceStatus.OFFLINE

    with session_factory() as session:
        persisted = SQLAlchemyDeviceRepository(session).get_device("RTR-101")
        assert persisted is not None
        assert persisted.status == DeviceStatus.OFFLINE


def test_summary_uses_persisted_devices(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(make_device("RTR-101", "router", "192.168.10.1"))
        service.register(make_device("SW-102", "switch", "192.168.10.2"))
        service.register(make_device("RTR-103", "router", "192.168.10.3"))
        service.update_status("RTR-101", DeviceStatus.OFFLINE)
        summary = service.get_device_summary()

    assert summary.total_devices == 3
    assert summary.online_count == 2
    assert summary.offline_count == 1
    assert summary.device_types == ["router", "switch"]


def test_domain_errors_work_with_sqlalchemy_repository(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(make_device())
        with pytest.raises(DeviceAlreadyExistsError):
            service.register(make_device())
        with pytest.raises(DeviceNotFoundError):
            service.get("MISSING")


def test_online_to_offline_persists_exactly_one_alert(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as session:
        service = DeviceService(SQLAlchemyDeviceRepository(session))
        service.register(make_device())
        service.update_status("RTR-101", DeviceStatus.OFFLINE)
        service.update_status("RTR-101", DeviceStatus.OFFLINE)
        alerts = service.list_alerts()
        assert len(alerts) == 1
        assert alerts[0].device_id == "RTR-101"
        assert alerts[0].timestamp.tzinfo is not None

    with session_factory() as session:
        assert len(session.query(AlertRow).all()) == 1


def test_status_and_alert_roll_back_together(
    session_factory: sessionmaker[Session],
) -> None:
    with session_factory.begin() as session:
        SQLAlchemyDeviceRepository(session).add_device(make_device())

    unit_of_work = create_session_dependency(session_factory)()
    session = next(unit_of_work)
    service = DeviceService(SQLAlchemyDeviceRepository(session))
    service.update_status("RTR-101", DeviceStatus.OFFLINE)

    with pytest.raises(RuntimeError, match="injected failure"):
        unit_of_work.throw(RuntimeError("injected failure"))

    with session_factory() as verification_session:
        repository = SQLAlchemyDeviceRepository(verification_session)
        device = repository.get_device("RTR-101")
        assert device is not None
        assert device.status == DeviceStatus.ONLINE
        assert repository.list_alerts() == []