from collections.abc import Iterator
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.rate_limit import limiter
from app.bootstrap.app_factory import create_app
from app.bootstrap.container import get_clock
from app.identity.api.dependencies import require_platform_admin
from app.outreach.api.routes import get_outreach_ai, get_outreach_key, get_outreach_store
from tests.fakes.fake_outreach_store import FakeOutreachStore

KEY = "test-outreach-key"
HEADERS = {"X-Outreach-Key": KEY}


class Monday:
    def now(self) -> datetime:
        return datetime(2026, 12, 28, 2, 0, tzinfo=timezone.utc)


@pytest.fixture
def client() -> Iterator[TestClient]:
    limiter.reset()
    app = create_app()
    store = FakeOutreachStore()
    app.dependency_overrides[get_outreach_store] = lambda: store
    app.dependency_overrides[get_outreach_key] = lambda: KEY
    app.dependency_overrides[get_outreach_ai] = lambda: None
    app.dependency_overrides[get_clock] = Monday
    with TestClient(app) as test_client:
        yield test_client


def as_admin(client: TestClient) -> None:
    client.app.dependency_overrides[require_platform_admin] = lambda: object()  # type: ignore[attr-defined]


def test_the_admin_screens_are_closed_to_everyone_else(client: TestClient) -> None:
    assert client.get("/api/v1/admin/outreach").status_code in (401, 403)
    assert client.post("/api/v1/admin/outreach/prospects", json={"text": "a@b.in"}).status_code in (401, 403)


def test_the_connector_needs_its_key(client: TestClient) -> None:
    for headers in ({}, {"X-Outreach-Key": "wrong"}):
        assert client.post("/api/v1/internal/outreach/batch", headers=headers).status_code == 403
        assert client.get("/api/v1/internal/outreach/awaiting-reply", headers=headers).status_code == 403
    client.app.dependency_overrides[get_outreach_key] = lambda: ""  # type: ignore[attr-defined]
    assert client.post("/api/v1/internal/outreach/batch", headers=HEADERS).status_code == 404


def test_from_import_to_unsubscribe(client: TestClient) -> None:
    as_admin(client)
    base, connector = "/api/v1/admin/outreach", "/api/v1/internal/outreach"
    added = client.post(f"{base}/prospects", json={"text": "firm | Rao & Co | rao@example.in"})
    assert added.json() == {"added": 1, "already_listed": 0, "ignored": 0}

    assert client.post(f"{connector}/batch", headers=HEADERS).json() == []  # off by default
    overview = client.get(base).json()
    assert overview["settings"]["enabled"] is False and overview["connector_ready"] is True

    settings = {**overview["settings"], "enabled": True}
    assert client.put(f"{base}/settings", json=settings).status_code == 204
    [email] = client.post(f"{connector}/batch", headers=HEADERS).json()
    sent = {"id": email["id"], "kind": "first", "outcome": "sent"}
    assert client.post(f"{connector}/report", headers=HEADERS, json=sent).status_code == 204
    assert client.get(f"{connector}/awaiting-reply", headers=HEADERS).json() == ["rao@example.in"]

    token = email["body"].rsplit("?t=", 1)[1]
    assert client.post("/api/v1/public/outreach/unsubscribe", json={"token": token}).status_code == 204
    assert client.post("/api/v1/public/outreach/unsubscribe", json={"token": "x" * 32}).status_code == 204
    [row] = client.get(base).json()["prospects"]
    assert row["status"] == "opted_out"
    assert client.delete(f"{base}/prospects/{row['id']}").status_code == 409
    assert client.patch(f"{base}/prospects/{row['id']}", json={"status": "replied"}).status_code == 409


def test_unchanged_wording_is_not_frozen_into_the_settings(client: TestClient) -> None:
    as_admin(client)
    base = "/api/v1/admin/outreach"
    settings = client.get(base).json()["settings"]
    settings["templates"]["shop"]["subject"] = "My own subject"

    assert client.put(f"{base}/settings", json=settings).status_code == 204
    store = client.app.dependency_overrides[get_outreach_store]()  # type: ignore[attr-defined]
    assert list(store.settings.templates) == ["shop"]
