import json
import re
from collections.abc import Generator

import pytest
import structlog
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.database import Base, create_session_dependency, get_session
from app.dependencies import get_device_service
from app.logging_config import configure_logging
from app.main import app


@pytest.fixture
def client(tmp_path) -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'request-tracing.db'}",
        connect_args={"check_same_thread": False},
    )
    session_factory = sessionmaker(
        bind=test_engine,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=test_engine)
    app.state.database_engine = test_engine
    app.dependency_overrides[get_session] = create_session_dependency(session_factory)
    try:
        with TestClient(app, raise_server_exceptions=False) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_session, None)
        del app.state.database_engine
        test_engine.dispose()


def _json_events(output: str) -> list[dict[str, object]]:
    records = []
    for line in output.splitlines():
        if not line.startswith("{"):
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(record, dict) and "event" in record:
            records.append(record)
    return records


def _device_payload() -> dict[str, str]:
    return {
        "device_id": "RTR-401",
        "name": "Branch Router",
        "device_type": "router",
        "ip_address": "192.168.10.41",
        "status": "online",
    }


def test_generated_supplied_and_invalid_request_ids(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    generated = client.get("/health")
    supplied = client.get("/health", headers={"X-Request-ID": "lab-trace-401"})
    invalid = client.get("/health", headers={"X-Request-ID": "bad value!"})

    assert re.fullmatch(r"[0-9a-f]{32}", generated.headers["X-Request-ID"])
    assert supplied.headers["X-Request-ID"] == "lab-trace-401"
    assert re.fullmatch(r"[0-9a-f]{32}", invalid.headers["X-Request-ID"])
    assert invalid.headers["X-Request-ID"] != "bad value!"
    assert "bad value!" not in capsys.readouterr().out


def test_route_service_and_alert_events_share_request_id(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    headers = {"X-Request-ID": "lab-trace-401"}
    created = client.post("/devices", json=_device_payload(), headers=headers)
    changed = client.patch(
        "/devices/RTR-401/status",
        json={"status": "offline"},
        headers=headers,
    )
    repeated = client.patch(
        "/devices/RTR-401/status",
        json={"status": "offline"},
        headers=headers,
    )
    alerts = client.get("/alerts", headers=headers)

    assert created.status_code == 201
    assert changed.status_code == repeated.status_code == 200
    assert created.headers["X-Request-ID"] == "lab-trace-401"
    assert len(alerts.json()) == 1

    output = capsys.readouterr().out
    records = _json_events(output)
    relevant = [
        record
        for record in records
        if record.get("event")
        in {
            "device_registration_requested",
            "device_registered",
            "device_status_changed",
            "offline_alert_created",
        }
    ]
    assert {record.get("event") for record in relevant} == {
        "device_registration_requested",
        "device_registered",
        "device_status_changed",
        "offline_alert_created",
    }
    assert all(record.get("request_id") == "lab-trace-401" for record in relevant)
    assert all(record.get("device_id") == "RTR-401" for record in relevant)
    assert all(record.get("timestamp") and record.get("level") for record in relevant)
    assert sum(record.get("event") == "offline_alert_created" for record in records) == 1
    assert "192.168.10.41" not in output


def test_domain_errors_have_one_safe_warning_and_request_completion(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    response = client.get(
        "/devices/NO-SUCH",
        headers={"X-Request-ID": "lab-trace-404"},
    )
    assert response.status_code == 404
    assert response.json() == {"detail": "Device 'NO-SUCH' not found"}
    assert response.headers["X-Request-ID"] == "lab-trace-404"

    records = _json_events(capsys.readouterr().out)
    warnings = [
        record
        for record in records
        if record.get("event") == "device_not_found"
        and record.get("request_id") == "lab-trace-404"
    ]
    completed = [
        record
        for record in records
        if record.get("event") == "request_completed"
        and record.get("request_id") == "lab-trace-404"
    ]
    assert len(warnings) == 1
    assert warnings[0].get("level") == "warning"
    assert warnings[0].get("error_type") == "DeviceNotFoundError"
    assert warnings[0].get("device_id") == "NO-SUCH"
    assert len(completed) == 1
    assert completed[0].get("status_code") == 404
    assert completed[0].get("path") == "/devices/{device_id}"
    assert isinstance(completed[0].get("duration_ms"), (int, float))


def test_duplicate_registration_logs_one_conflict_warning(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    headers = {"X-Request-ID": "lab-trace-409"}
    first = client.post("/devices", json=_device_payload(), headers=headers)
    duplicate = client.post("/devices", json=_device_payload(), headers=headers)

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.headers["X-Request-ID"] == "lab-trace-409"
    assert duplicate.json() == {"detail": "Device 'RTR-401' already exists"}

    output = capsys.readouterr().out
    records = _json_events(output)
    warnings = [
        record
        for record in records
        if record.get("event") == "device_already_exists"
        and record.get("request_id") == "lab-trace-409"
    ]
    completed = [
        record
        for record in records
        if record.get("event") == "request_completed"
        and record.get("request_id") == "lab-trace-409"
        and record.get("status_code") == 409
    ]
    assert len(warnings) == 1
    assert warnings[0].get("error_type") == "DeviceAlreadyExistsError"
    assert warnings[0].get("device_id") == "RTR-401"
    assert len(completed) == 1
    assert "192.168.10.41" not in output


def test_device_list_filters_and_pagination(client: TestClient) -> None:
    devices = [
        {
            "device_id": "SW-02",
            "name": "Cisco Edge Switch",
            "device_type": "switch",
            "ip_address": "10.20.60.21",
            "status": "online",
        },
        {
            "device_id": "RTR-01",
            "name": "Branch Router",
            "device_type": "router",
            "ip_address": "192.168.60.12",
            "status": "offline",
        },
        {
            "device_id": "SRV-01",
            "name": "Database Server",
            "device_type": "server",
            "ip_address": "172.16.60.32",
            "status": "offline",
        },
        {
            "device_id": "RTR-03",
            "name": "Cisco Core Router",
            "device_type": "router",
            "ip_address": "192.168.60.11",
            "status": "online",
        },
    ]
    for device in devices:
        assert client.post("/devices", json=device).status_code == 201

    all_devices = client.get("/devices").json()
    assert [device["device_id"] for device in all_devices] == [
        "RTR-01",
        "RTR-03",
        "SRV-01",
        "SW-02",
    ]
    assert [
        device["device_id"]
        for device in client.get("/devices", params={"status": "offline"}).json()
    ] == ["RTR-01", "SRV-01"]
    assert [
        device["device_id"]
        for device in client.get(
            "/devices", params={"device_type": "router"}
        ).json()
    ] == ["RTR-01", "RTR-03"]
    assert [
        device["device_id"]
        for device in client.get("/devices", params={"search": "cIsCo"}).json()
    ] == ["RTR-03", "SW-02"]
    assert [
        device["device_id"]
        for device in client.get(
            "/devices", params={"limit": 2, "offset": 1}
        ).json()
    ] == ["RTR-03", "SRV-01"]
    assert len(client.get("/devices", params={"offset": 1}).json()) == 3

    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        assert client.get("/devices", params=params).status_code == 422


def test_unexpected_error_is_logged_and_response_keeps_request_id(
    client: TestClient,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail_service() -> None:
        raise RuntimeError("test-only failure")

    app.dependency_overrides[get_device_service] = fail_service
    try:
        response = client.get(
            "/devices",
            headers={"X-Request-ID": "lab-trace-error"},
        )
    finally:
        app.dependency_overrides.pop(get_device_service, None)

    assert response.status_code == 500
    assert response.headers["X-Request-ID"] == "lab-trace-error"
    records = _json_events(capsys.readouterr().out)
    errors = [
        record
        for record in records
        if record.get("event") == "request_unhandled_exception"
        and record.get("request_id") == "lab-trace-error"
    ]
    completed = [
        record
        for record in records
        if record.get("event") == "request_completed"
        and record.get("request_id") == "lab-trace-error"
    ]
    assert len(errors) == 1
    assert errors[0].get("level") == "error"
    assert errors[0].get("error_type") == "RuntimeError"
    assert len(completed) == 1
    assert completed[0].get("status_code") == 500


def test_configured_json_redaction_masks_sensitive_fields(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging()
    structlog.get_logger("tests.redaction").info(
        "redaction_safety_check",
        token="DEMO-DO-NOT-USE",
        API_KEY="FAKE-KEY-FOR-TESTS",
        device_id="RTR-TEST",
    )

    output = capsys.readouterr().out
    records = _json_events(output)
    record = next(item for item in records if item.get("event") == "redaction_safety_check")
    assert record.get("token") == "***"
    assert record.get("API_KEY") == "***"
    assert record.get("device_id") == "RTR-TEST"
    assert "DEMO-DO-NOT-USE" not in output
    assert "FAKE-KEY-FOR-TESTS" not in output