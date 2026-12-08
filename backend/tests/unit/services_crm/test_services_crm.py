"""Enquiries for automation services: capture, scoring, the pipeline's rules and who may see them."""

import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.api.rate_limit import limiter
from app.bootstrap.app_factory import create_app
from app.bootstrap.container import get_clock, get_email_sender
from app.dashboard.api.internal_routes import get_cron_secret
from app.identity.api.dependencies import get_current_local_user
from app.services_crm.api.routes import get_lead_store, get_offering_store
from app.services_crm.application.ports import (
    ILeadStore,
    IOfferingStore,
    Lead,
    LeadEvent,
    ServiceOffering,
)
from app.services_crm.application.use_cases import (
    SubmitLeadCommand,
    SubmitLeadUseCase,
    UpdateLeadCommand,
    build_overview,
    send_follow_up_reminder,
    update_lead,
)
from app.services_crm.domain.pipeline import ALLOWED_MOVES, LeadStatus, score_lead, temperature
from app.shared.domain.exceptions import ConflictException, ValidationException
from tests.fakes.fake_ports import FakeClock

NOW = datetime(2026, 12, 8, 6, 0, tzinfo=timezone.utc)
TODAY = NOW.date()


class FakeLeads(ILeadStore):
    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, Lead] = {}
        self.history: list[LeadEvent] = []

    async def add(self, lead):
        self.rows[lead.id] = replace(lead, created_at=NOW)
        return replace(self.rows[lead.id])

    async def get(self, lead_id):
        row = self.rows.get(lead_id)
        return replace(row) if row else None

    async def save(self, lead, *, event, actor_user_id):
        self.rows[lead.id] = replace(lead)
        self.history.append(LeadEvent(uuid.uuid4(), lead.id, actor_user_id, event, NOW))
        return replace(lead)

    async def delete(self, lead_id):
        return self.rows.pop(lead_id, None) is not None

    async def list_all(self, *, limit):
        return [replace(r) for r in self.rows.values()][:limit]

    async def events(self, lead_id):
        return [e for e in self.history if e.lead_id == lead_id]

    async def has_recent_from(self, email, *, since):
        return any(r.email == email and r.created_at >= since for r in self.rows.values())


class FakeOfferings(IOfferingStore):
    def __init__(self) -> None:
        self.rows = [
            ServiceOffering(
                "workflow-automation", "Business Workflow Automation", 14999, "1-3 weeks", True, 0
            ),
            ServiceOffering("hidden-one", "Hidden", 1, "1 week", False, 1),
        ]

    async def list_all(self):
        return list(self.rows)

    async def update(self, slug, *, starting_price_inr, timeline, is_published):
        for i, row in enumerate(self.rows):
            if row.slug == slug:
                self.rows[i] = replace(
                    row, starting_price_inr=starting_price_inr, timeline=timeline, is_published=is_published
                )
                return self.rows[i]
        return None


class Outbox:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[dict] = []
        self.fail = fail

    async def send(self, **message):
        if self.fail:
            raise RuntimeError("mail server down")
        self.sent.append(message)


def _command(**overrides) -> SubmitLeadCommand:
    values = dict(name="Asha", company="Asha Traders", email="Asha@AshaTraders.in", industry="sme")
    values.update(overrides)
    return SubmitLeadCommand(**values)


def _submit(store, outbox) -> SubmitLeadUseCase:
    return SubmitLeadUseCase(
        store, outbox, inbox_email="owner@finverlo.example", support_email="support@finverlo.example", now=NOW
    )


def test_a_ready_buyer_scores_higher_than_a_browser_and_every_point_is_explained() -> None:
    hot = score_lead(
        email="a@company.in",
        phone="9876543210",
        company_size="21-50",
        budget="1l_5l",
        timeline="asap",
        services=["ai-document-processing", "power-bi-dashboards"],
        challenges="We type four hundred supplier invoices into Excel by hand every single month here",
    )
    cold = score_lead(
        email="a@gmail.com",
        phone=None,
        company_size=None,
        budget="not_sure",
        timeline="exploring",
        services=[],
        challenges=None,
    )
    assert hot.score == 95 and temperature(hot.score) == "hot"
    assert cold.score == 10 and temperature(cold.score) == "cold"
    assert sum(int(r.split()[0]) for r in hot.reasons) == hot.score


async def test_submitting_saves_the_lead_tells_the_owner_and_acknowledges_the_sender_once_a_day() -> None:
    store, outbox = FakeLeads(), Outbox()
    text = "BUY CHEAP THINGS http://spam.example"

    lead = await _submit(store, outbox).execute(_command(name=text, challenges=text))

    assert lead.email == "asha@ashatraders.in" and lead.status == "new"
    assert lead.follow_up_on == TODAY + timedelta(days=1)
    owner, ack = outbox.sent
    assert owner["to"] == "owner@finverlo.example" and "Asha Traders" in owner["subject"]
    # nothing the sender typed reaches an address they chose
    assert ack["to"] == "asha@ashatraders.in" and "spam.example" not in ack["subject"] + ack["body"]

    await _submit(store, outbox).execute(_command())
    assert [m["to"] for m in outbox.sent[2:]] == ["owner@finverlo.example"]
    assert len(store.rows) == 2


async def test_a_failing_mail_server_never_loses_the_lead() -> None:
    store = FakeLeads()
    await _submit(store, Outbox(fail=True)).execute(_command())
    assert len(store.rows) == 1


@pytest.mark.parametrize("day", [TODAY - timedelta(days=5), TODAY + timedelta(days=90)])
async def test_a_call_date_in_the_past_or_far_future_is_refused(day: date) -> None:
    store = FakeLeads()
    with pytest.raises(ValidationException):
        await _submit(store, Outbox()).execute(_command(preferred_date=day))
    assert not store.rows


def test_every_stage_has_rules_and_a_new_lead_cannot_jump_to_won() -> None:
    assert set(ALLOWED_MOVES) == set(LeadStatus)
    assert LeadStatus.WON not in ALLOWED_MOVES[LeadStatus.NEW]


async def test_moving_a_lead_records_who_did_it_and_winning_it_stops_the_reminders() -> None:
    store, actor = FakeLeads(), uuid.uuid4()
    lead = await _submit(store, Outbox()).execute(_command())

    async def move(status):
        return await update_lead(store, UpdateLeadCommand(lead.id, actor, status=status), now=NOW)

    with pytest.raises(ConflictException):
        await move(LeadStatus.WON)
    for status in (LeadStatus.DISCOVERY, LeadStatus.PROPOSAL_SENT, LeadStatus.WON):
        updated = await move(status)

    assert updated.won_at == NOW and updated.follow_up_on is None
    assert [e.actor_user_id for e in store.history] == [actor] * 3
    assert (await move(LeadStatus.PROJECT_INITIATED)).won_at == NOW


async def test_the_overview_counts_conversion_only_over_decided_leads() -> None:
    store = FakeLeads()
    for company, status in [("a", "won"), ("b", "lost"), ("c", "lost"), ("d", "new")]:
        lead = await _submit(store, Outbox()).execute(_command(company=company, email=f"{company}@x.in"))
        store.rows[lead.id] = replace(store.rows[lead.id], status=status, estimated_value_inr=1000)

    overview = build_overview(list(store.rows.values()), TODAY + timedelta(days=3))

    assert (overview.total_leads, overview.open_leads, overview.won_leads) == (4, 1, 1)
    assert overview.conversion_rate == pytest.approx(1 / 3)
    assert (overview.open_value_inr, overview.won_value_inr, overview.follow_ups_due) == (1000, 1000, 1)
    assert build_overview([], TODAY).conversion_rate is None


async def test_the_reminder_lists_only_what_is_due() -> None:
    store, outbox = FakeLeads(), Outbox()
    await _submit(store, Outbox()).execute(_command())
    args = dict(inbox_email="owner@finverlo.example", admin_url="https://x/admin/leads")

    assert await send_follow_up_reminder(store, outbox, today=TODAY, **args) == 0
    assert await send_follow_up_reminder(store, outbox, today=TODAY + timedelta(days=1), **args) == 1
    assert "Asha Traders" in outbox.sent[0]["body"]


# ---- through the API ----


class Api:
    def __init__(self) -> None:
        self.leads, self.offerings, self.outbox = FakeLeads(), FakeOfferings(), Outbox()
        app = create_app()
        app.dependency_overrides[get_lead_store] = lambda: self.leads
        app.dependency_overrides[get_offering_store] = lambda: self.offerings
        app.dependency_overrides[get_email_sender] = lambda: self.outbox
        app.dependency_overrides[get_clock] = lambda: FakeClock(NOW)
        app.dependency_overrides[get_cron_secret] = lambda: "s3cret"
        self.app = app
        self.client = TestClient(app)

    def sign_in(self, *, admin: bool) -> None:
        user = type("U", (), {"id": uuid.uuid4(), "is_platform_admin": admin})()
        self.app.dependency_overrides[get_current_local_user] = lambda: user


@pytest.fixture
def api():
    limiter.reset()
    yield Api()
    limiter.reset()


BODY = {
    "name": "Asha",
    "company": "Asha Traders",
    "email": "asha@ashatraders.in",
    "industry": "sme",
    "services": ["workflow-automation"],
    "consent": True,
}


def test_the_public_form_needs_consent_and_quietly_drops_bots(api: Api) -> None:
    assert api.client.post("/api/v1/leads", json={**BODY, "consent": False}).status_code == 422
    assert api.client.post("/api/v1/leads", json={**BODY, "industry": "pirates"}).status_code == 422
    assert api.client.post("/api/v1/leads", json={**BODY, "website": "x"}).status_code == 201
    assert not api.leads.rows
    assert api.client.post("/api/v1/leads", json=BODY).status_code == 201
    assert len(api.leads.rows) == 1


def test_only_published_services_are_public(api: Api) -> None:
    slugs = [o["slug"] for o in api.client.get("/api/v1/services/offerings").json()]
    assert slugs == ["workflow-automation"]


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/api/v1/admin/leads"),
        ("get", "/api/v1/admin/pipeline"),
        ("patch", f"/api/v1/admin/leads/{uuid.uuid4()}"),
        ("delete", f"/api/v1/admin/leads/{uuid.uuid4()}"),
        ("get", f"/api/v1/admin/leads/{uuid.uuid4()}/history"),
        ("get", "/api/v1/admin/service-offerings"),
        ("put", "/api/v1/admin/service-offerings/workflow-automation"),
    ],
)
def test_the_admin_endpoints_refuse_visitors_and_ordinary_users(api: Api, method: str, path: str) -> None:
    assert getattr(api.client, method)(path).status_code in (401, 403)
    api.sign_in(admin=False)
    assert getattr(api.client, method)(path).status_code == 403


def test_the_admin_can_work_a_lead_and_change_a_price(api: Api) -> None:
    api.client.post("/api/v1/leads", json=BODY)
    api.sign_in(admin=True)
    (lead,) = api.client.get("/api/v1/admin/leads").json()
    url = f"/api/v1/admin/leads/{lead['id']}"
    assert lead["next_statuses"] == ["contacted", "discovery", "lost"]

    moved = api.client.patch(url, json={"status": "contacted", "notes": "Rang them"})
    assert moved.status_code == 200 and moved.json()["status"] == "contacted"
    assert api.client.patch(url, json={"status": "won"}).status_code == 409
    assert "new -> contacted" in api.client.get(f"{url}/history").json()[0]["detail"]
    assert api.client.get("/api/v1/admin/pipeline").json()["total_leads"] == 1

    price = {"starting_price_inr": 19999, "timeline": "2 weeks", "is_published": True}
    assert (
        api.client.put("/api/v1/admin/service-offerings/workflow-automation", json=price).status_code == 200
    )
    assert api.client.get("/api/v1/services/offerings").json()[0]["starting_price_inr"] == 19999
    assert api.client.put("/api/v1/admin/service-offerings/nope", json=price).status_code == 404

    assert api.client.delete(url).status_code == 204
    assert api.client.get("/api/v1/admin/leads").json() == []


def test_the_reminder_endpoint_needs_the_secret(api: Api) -> None:
    assert api.client.post("/api/v1/internal/leads/remind").status_code == 403
    ok = api.client.post("/api/v1/internal/leads/remind", headers={"X-Cron-Secret": "s3cret"})
    assert ok.status_code == 200 and ok.json() == {"listed": 0}
