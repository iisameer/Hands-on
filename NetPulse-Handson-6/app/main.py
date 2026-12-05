from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import re
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars

from app.db import models as db_models
from app.db.database import engine
from app.logging_config import configure_logging, safe_device_id, validate_request_id
from app.routes.devices import create_devices_router
from app.services.device_service import (
	DeviceAlreadyExistsError,
	DeviceNotFoundError,
	DeviceService,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
	configure_logging()
	database_engine = getattr(application.state, "database_engine", engine)
	db_models.Base.metadata.create_all(bind=database_engine)
	yield


app = FastAPI(
	title="NetPulse Network Monitoring API",
	version="3.0.0",
	lifespan=lifespan,
)
app.include_router(create_devices_router())


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
	clear_contextvars()
	supplied_id = validate_request_id(request.headers.get("X-Request-ID"))
	request_id = supplied_id or uuid4().hex
	request.state.request_id = request_id
	bind_contextvars(request_id=request_id)

	started_at = time.perf_counter()
	status_code = 500
	try:
		response = await call_next(request)
		status_code = response.status_code
		response.headers["X-Request-ID"] = request_id
		return response
	except Exception as exc:
		logger.exception(
			"request_unhandled_exception",
			error_type=type(exc).__name__,
		)
		raise
	finally:
		route = request.scope.get("route")
		path = getattr(route, "path", request.url.path)
		logger.info(
			"request_completed",
			method=request.method,
			path=path,
			status_code=status_code,
			duration_ms=round((time.perf_counter() - started_at) * 1000, 3),
		)
		clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
	request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
	logger.warning(
		"device_already_exists",
		error_type=type(exc).__name__,
		device_id=safe_device_id(str(exc)),
	)
	return JSONResponse(
		status_code=409,
		content={"detail": f"Device '{exc}' already exists"},
	)


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
	request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
	logger.warning(
		"device_not_found",
		error_type=type(exc).__name__,
		device_id=safe_device_id(str(exc)),
	)
	return JSONResponse(
		status_code=404,
		content={"detail": f"Device '{exc}' not found"},
	)


@app.exception_handler(Exception)
async def unexpected_exception_handler(
	request: Request, exc: Exception
) -> JSONResponse:
	return JSONResponse(
		status_code=500,
		content={"detail": "Internal server error"},
		headers={"X-Request-ID": request.state.request_id},
	)