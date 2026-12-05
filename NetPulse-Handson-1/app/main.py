from fastapi import FastAPI

from app.repositories.device_repository import InMemoryDeviceRepository
from app.routes.devices import create_devices_router
from app.services.device_service import DeviceService


repository = InMemoryDeviceRepository()
service = DeviceService(repository)

app = FastAPI(title="NetPulse Network Monitoring API", version="1.0.0")
app.include_router(create_devices_router(service))