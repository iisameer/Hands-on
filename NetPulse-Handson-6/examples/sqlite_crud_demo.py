from pathlib import Path
from tempfile import TemporaryDirectory

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models
from app.models import DeviceCreate, DeviceStatus
from app.repositories.sqlalchemy_device_repository import SQLAlchemyDeviceRepository


def main() -> None:
    with TemporaryDirectory() as directory:
        database_path = Path(directory) / "crud-demo.db"
        engine = create_engine(
            f"sqlite:///{database_path}",
            connect_args={"check_same_thread": False},
        )
        models.Base.metadata.create_all(bind=engine)
        factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

        sample_device = DeviceCreate(
            device_id="DEMO-001",
            name="CRUD Demo Server",
            device_type="server",
            ip_address="192.168.50.10",
        )
        with factory.begin() as session:
            created = SQLAlchemyDeviceRepository(session).add_device(sample_device)
        print(f"Create: registered {created.device_id}")

        with factory() as session:
            repository = SQLAlchemyDeviceRepository(session)
            read_device = repository.get_device("DEMO-001")
        print(f"Read: found {read_device.device_id if read_device else 'no device'}")

        with factory.begin() as session:
            updated = SQLAlchemyDeviceRepository(session).update_status(
                "DEMO-001", DeviceStatus.OFFLINE
            )
        print(f"Update: status is {updated.status.value}")

        with factory.begin() as session:
            row = session.get(models.DeviceRow, "DEMO-001")
            if row is not None:
                session.delete(row)
        with factory() as session:
            deleted = SQLAlchemyDeviceRepository(session).get_device("DEMO-001")
        print(f"Delete: device exists after delete: {deleted is not None}")
        engine.dispose()


if __name__ == "__main__":
    main()