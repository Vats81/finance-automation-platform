"""Quotations, invoices, payments and the portal: the arithmetic, the allowed moves, who sees what."""

import io
import uuid
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.bootstrap.app_factory import create_app
from app.bootstrap.container import get_clock
from app.identity.api.dependencies import get_current_local_user
from app.services_crm.application.ports import Lead
from app.services_delivery.api.routes import get_delivery_service
from app.services_delivery.application.pdf import render_document, rupees
from app.services_delivery.application.ports import BusinessProfile
from app.services_delivery.application.service import DeliveryService
from app.services_delivery.domain.documents import next_number, payment_status, totals
from app.shared.domain.exceptions import ConflictException, NotFoundException, ValidationException
from tests.fakes.fake_ports import FakeClock
from tests.unit.services_crm.test_services_crm import FakeLeads, FakeOfferings
from tests.unit.services_delivery.fakes import NOW, FakeStore, FakeUsers

ADMIN = uuid.uuid4()
ITEMS = [{"description": "Invoice reading", "quantity": 1, "unit_price_inr": 24999}]


class World:
    def __init__(self) -> None:
        self.store = FakeStore()
        self.leads = FakeLeads()
        self.users = FakeUsers(self.store)
        self.service = self.make_service(NOW)

    def make_service(self, now) -> DeliveryService:
        return DeliveryService(self.store, self.leads, FakeOfferings(), self.users, now=now)  # type: ignore[arg-type]

    async def with_profile(self) -> None:
        await self.store.save_profile(
            BusinessProfile(legal_name="Finverlo Services", address="Pune", gstin="27AAPFU0939F1ZV")
        )

    async def client(self, company: str = "Asha Traders") -> uuid.UUID:
        return (
            await self.service.create_client(ADMIN, company=company, contact_name="Asha", email="a@x.in")
        ).id


@pytest.fixture
def world() -> World:
    return World()


# ---- the arithmetic ----
def test_totals_apply_gst_to_the_subtotal_and_round_half_up_in_paise() -> None:
    assert totals(ITEMS, 18).total_paise == 24999_00 + 4499_82
    assert (
        totals([{"description": "x", "quantity": 3, "unit_price_inr": 1}], 5).gst_paise == 15
    )  # 300 * 5% = 15
    assert totals([{"description": "x", "quantity": 1, "unit_price_inr": 1}], 18).gst_paise == 18  # 100 * 18%
    assert totals(ITEMS, 0).gst_paise == 0


def test_payment_status_and_numbers() -> None:
    assert payment_status(1000, 0) == "unpaid"
    assert payment_status(1000, 400) == "part_paid"
    assert payment_status(1000, 1000) == "paid"
    assert next_number("Q", 2026, []) == "Q-2026-0001"
    assert next_number("Q", 2026, ["Q-2026-0004", "Q-2025-0090", "junk"]) == "Q-2026-0005"


def test_rupees_use_indian_grouping() -> None:
    assert rupees(12345678) == "Rs 1,23,456.78"
    assert rupees(99900) == "Rs 999.00"
    assert rupees(-500) == "-Rs 5.00"


# ---- quotations ----
async def test_a_quotation_needs_business_details_and_a_total_before_it_is_issued(world: World) -> None:
    client_id = await world.client()
    quote = await world.service.create_quote(ADMIN, client_id, title="Proposal", items=ITEMS, gst_percent=18)
    with pytest.raises(ValidationException, match="business details"):
        await world.service.issue_quote(ADMIN, quote.id)
    await world.with_profile()
    free = await world.service.create_quote(
        ADMIN, client_id, title="Free", items=[{"description": "x", "quantity": 1, "unit_price_inr": 0}]
    )
    with pytest.raises(ValidationException, match="more than zero"):
        await world.service.issue_quote(ADMIN, free.id)
    issued = await world.service.issue_quote(ADMIN, quote.id)
    assert issued.number == "Q-2026-0001" and issued.status == "issued"
    second = await world.service.create_quote(ADMIN, client_id, title="Two", items=ITEMS)
    assert (await world.service.issue_quote(ADMIN, second.id)).number == "Q-2026-0002"


async def test_an_issued_quotation_cannot_be_edited_only_withdrawn(world: World) -> None:
    await world.with_profile()
    quote = await world.service.create_quote(ADMIN, await world.client(), title="P", items=ITEMS)
    await world.service.issue_quote(ADMIN, quote.id)
    with pytest.raises(ConflictException):
        await world.service.update_quote(ADMIN, quote.id, title="Changed")
    with pytest.raises(ConflictException):
        await world.service.delete_quote(ADMIN, quote.id)
    assert (await world.service.withdraw_quote(ADMIN, quote.id)).status == "withdrawn"
    with pytest.raises(ConflictException):
        await world.service.issue_quote(ADMIN, quote.id)


async def test_line_items_are_checked(world: World) -> None:
    client_id = await world.client()
    for bad in (
        [],
        [{"description": " ", "quantity": 1, "unit_price_inr": 5}],
        [{"description": "x", "quantity": 0, "unit_price_inr": 5}],
        [{"description": "x", "quantity": 1, "unit_price_inr": -5}],
        [{"description": "x", "quantity": 1.5, "unit_price_inr": 5}],
    ):
        with pytest.raises(ValidationException):
            await world.service.create_quote(ADMIN, client_id, title="P", items=bad)
    with pytest.raises(ValidationException, match="GST"):
        await world.service.create_quote(ADMIN, client_id, title="P", items=ITEMS, gst_percent=40)


async def test_a_draft_is_built_from_the_lead_and_the_price_list_and_reuses_the_client(world: World) -> None:
    lead = await world.leads.add(
        Lead(
            id=uuid.uuid4(),
            name="Asha",
            company="Asha Traders",
            email="asha@ashatraders.in",
            phone=None,
            industry="sme",
            company_size=None,
            challenges="Bills are typed by hand.",
            existing_tools=None,
            services=["workflow-automation", "unknown-slug"],
            budget=None,
            timeline=None,
            preferred_date=None,
            preferred_slot=None,
            source=None,
            status="new",
            score=0,
        )
    )
    await world.with_profile()
    quote = await world.service.draft_quote_from_lead(ADMIN, lead.id)
    assert quote.status == "draft" and quote.title == "Proposal for Asha Traders"
    assert quote.items == [
        {"description": "Business Workflow Automation: first scope", "quantity": 1, "unit_price_inr": 14999}
    ]
    assert quote.gst_percent == 18 and "typed by hand" in (quote.intro or "")
    assert quote.valid_until == NOW.date() + timedelta(days=15)
    again = await world.service.draft_quote_from_lead(ADMIN, lead.id)
    assert again.client_id == quote.client_id and len(world.store.clients) == 1


# ---- invoices and payments ----
async def _issued_invoice(world: World, client_id: uuid.UUID):
    await world.with_profile()
    invoice = await world.service.create_invoice(ADMIN, client_id, items=ITEMS, gst_percent=18)
    return await world.service.issue_invoice(ADMIN, invoice.id)


async def test_an_invoice_is_numbered_dated_and_paid_down_by_recorded_payments(world: World) -> None:
    invoice = await _issued_invoice(world, await world.client())
    assert invoice.number == "INV-2026-0001" and invoice.due_date == NOW.date() + timedelta(days=7)
    total = totals(ITEMS, 18).total_paise
    view = await world.service.record_payment(
        ADMIN, invoice.id, amount_paise=1_000_00, paid_on=NOW.date(), method="upi", reference="UTR1"
    )
    assert (view.paid_paise, view.balance_paise, view.payment_status) == (
        1_000_00,
        total - 1_000_00,
        "part_paid",
    )
    with pytest.raises(ValidationException, match="more than the balance"):
        await world.service.record_payment(
            ADMIN, invoice.id, amount_paise=total, paid_on=NOW.date(), method="cash", reference=None
        )
    view = await world.service.record_payment(
        ADMIN,
        invoice.id,
        amount_paise=total - 1_000_00,
        paid_on=NOW.date(),
        method="bank_transfer",
        reference=None,
    )
    assert view.payment_status == "paid" and view.balance_paise == 0
    with pytest.raises(ConflictException, match="payments"):
        await world.service.void_invoice(ADMIN, invoice.id)


async def test_payment_rules(world: World) -> None:
    invoice = await _issued_invoice(world, await world.client())
    args = dict(paid_on=NOW.date(), method="cash", reference=None)
    with pytest.raises(ValidationException):
        await world.service.record_payment(ADMIN, invoice.id, amount_paise=0, **args)  # type: ignore[arg-type]
    with pytest.raises(ValidationException, match="future"):
        await world.service.record_payment(
            ADMIN,
            invoice.id,
            amount_paise=100,
            paid_on=NOW.date() + timedelta(days=1),
            method="cash",
            reference=None,
        )
    with pytest.raises(ValidationException, match="method"):
        await world.service.record_payment(
            ADMIN, invoice.id, amount_paise=100, paid_on=NOW.date(), method="bitcoin", reference=None
        )
    draft = await world.service.create_invoice(ADMIN, invoice.client_id, items=ITEMS)
    with pytest.raises(ConflictException):
        await world.service.record_payment(ADMIN, draft.id, amount_paise=100, **args)  # type: ignore[arg-type]
    view = await world.service.record_payment(ADMIN, invoice.id, amount_paise=500, **args)  # type: ignore[arg-type]
    payment = (await world.store.payments(invoice.id))[0]
    assert (await world.service.remove_payment(ADMIN, invoice.id, payment.id)).paid_paise == 0
    assert view.paid_paise == 500
    voided = await world.service.void_invoice(ADMIN, invoice.id)
    assert voided.status == "void"


async def test_invoice_from_an_accepted_quotation_only(world: World) -> None:
    await world.with_profile()
    client_id = await world.client()
    quote = await world.service.create_quote(ADMIN, client_id, title="P", items=ITEMS, gst_percent=18)
    await world.service.issue_quote(ADMIN, quote.id)
    with pytest.raises(ConflictException, match="accepted"):
        await world.service.invoice_from_quote(ADMIN, quote.id)
    login = world.users.register("asha@x.in")
    await world.service.grant_portal_access(ADMIN, client_id, "asha@x.in")
    client = await world.service.client_for_login(login)
    await world.service.respond_to_quote(client, login, quote.id, accept=True)
    invoice = await world.service.invoice_from_quote(ADMIN, quote.id)
    assert invoice.items == ITEMS and invoice.gst_percent == 18 and invoice.quote_id == quote.id


async def test_the_finance_overview_counts_only_issued_invoices(world: World) -> None:
    client_id = await world.client()
    invoice = await _issued_invoice(world, client_id)
    await world.service.create_invoice(ADMIN, client_id, items=ITEMS)  # a draft: not counted
    await world.service.record_payment(
        ADMIN, invoice.id, amount_paise=100_00, paid_on=NOW.date(), method="upi", reference=None
    )
    overview = await world.service.overview()
    total = totals(ITEMS, 18).total_paise
    assert (overview.invoiced_paise, overview.received_paise, overview.outstanding_paise) == (
        total,
        100_00,
        total - 100_00,
    )
    assert overview.overdue_paise == 0
    later = world.make_service(NOW + timedelta(days=30))
    assert (await later.overview()).overdue_paise == total - 100_00


# ---- the client's view ----
async def test_a_client_sees_only_their_own_issued_documents(world: World) -> None:
    await world.with_profile()
    asha, ravi = await world.client("Asha Traders"), await world.client("Ravi Stores")
    asha_login, ravi_login = world.users.register("asha@x.in"), world.users.register("ravi@x.in")
    await world.service.grant_portal_access(ADMIN, asha, "asha@x.in")
    await world.service.grant_portal_access(ADMIN, ravi, "ravi@x.in")

    mine = await world.service.create_quote(ADMIN, asha, title="Asha's", items=ITEMS)
    theirs = await world.service.create_quote(ADMIN, ravi, title="Ravi's", items=ITEMS)
    await world.service.issue_quote(ADMIN, mine.id)
    await world.service.issue_quote(ADMIN, theirs.id)
    draft = await world.service.create_quote(ADMIN, asha, title="Not yet", items=ITEMS)
    their_invoice = await _issued_invoice(world, ravi)

    me = await world.service.client_for_login(asha_login)
    assert me.id == asha
    assert [q.title for q in await world.service.portal_quotes(me)] == [
        "Asha's"
    ]  # no draft, nothing of Ravi's
    for other in (theirs.id, draft.id, uuid.uuid4()):
        with pytest.raises(NotFoundException):
            await world.service.portal_quote(me, other)
        with pytest.raises(NotFoundException):
            await world.service.respond_to_quote(me, asha_login, other, accept=True)
    with pytest.raises(NotFoundException):
        await world.service.portal_invoice(me, their_invoice.id)
    assert (await world.service.client_for_login(ravi_login)).id == ravi
    with pytest.raises(NotFoundException):
        await world.service.client_for_login(uuid.uuid4())  # a login with no client


async def test_answering_a_quotation(world: World) -> None:
    await world.with_profile()
    client_id = await world.client()
    login = world.users.register("asha@x.in")
    await world.service.grant_portal_access(ADMIN, client_id, "asha@x.in")
    client = await world.service.client_for_login(login)
    quote = await world.service.create_quote(ADMIN, client_id, title="P", items=ITEMS)
    await world.service.issue_quote(ADMIN, quote.id)
    done = await world.service.respond_to_quote(client, login, quote.id, accept=False)
    assert done.status == "declined" and done.decided_at == NOW
    with pytest.raises(ConflictException, match="already"):
        await world.service.respond_to_quote(client, login, quote.id, accept=True)

    expiring = await world.service.create_quote(
        ADMIN, client_id, title="Old", items=ITEMS, valid_until=NOW.date() - timedelta(days=1)
    )
    await world.service.issue_quote(ADMIN, expiring.id)
    with pytest.raises(ConflictException, match="expired"):
        await world.service.respond_to_quote(client, login, expiring.id, accept=True)


async def test_portal_access_rules(world: World) -> None:
    one, two = await world.client("One"), await world.client("Two")
    login = world.users.register("shared@x.in")
    with pytest.raises(ValidationException, match="signed up"):
        await world.service.grant_portal_access(ADMIN, one, "nobody@x.in")
    await world.service.grant_portal_access(ADMIN, one, "shared@x.in")
    with pytest.raises(ConflictException, match="already belongs"):
        await world.service.grant_portal_access(ADMIN, two, "shared@x.in")
    await world.service.revoke_portal_access(ADMIN, one, login)
    with pytest.raises(NotFoundException):
        await world.service.client_for_login(login)
    with pytest.raises(NotFoundException):
        await world.service.revoke_portal_access(ADMIN, one, login)


async def test_changes_are_written_to_the_history(world: World) -> None:
    await world.with_profile()
    quote = await world.service.create_quote(ADMIN, await world.client(), title="P", items=ITEMS)
    await world.service.issue_quote(ADMIN, quote.id)
    details = [e.detail for e in await world.store.events("quote", quote.id)]
    assert details == ["draft created", "issued as Q-2026-0001"]
    assert all(e.actor_user_id == ADMIN for e in world.store.log_rows if e.entity == "quote")


async def test_projects_report_what_changed(world: World) -> None:
    client_id = await world.client()
    project = await world.service.create_project(ADMIN, client_id, name="Invoice reading")
    changed = await world.service.update_project(
        ADMIN, project.id, status="in_progress", status_note="Samples received"
    )
    assert (changed.status, changed.status_note) == ("in_progress", "Samples received")
    with pytest.raises(ValueError):
        await world.service.update_project(ADMIN, project.id, status="finished")
    with pytest.raises(NotFoundException):
        await world.service.update_project(ADMIN, uuid.uuid4(), status="planned")
    assert any("status" in e.detail for e in await world.store.events("project", project.id))


# ---- the documents ----
async def test_the_pdf_shows_who_it_is_from_the_lines_and_the_totals(world: World) -> None:
    await world.with_profile()
    client_id = await world.client()
    invoice = await _issued_invoice(world, client_id)
    client = await world.store.get_client(client_id)
    payments = await world.store.payments(invoice.id)
    pdf = render_document(
        kind="invoice",
        doc=invoice,
        client=client,
        profile=await world.store.get_profile(),
        payments=payments,  # type: ignore[arg-type]
    )
    assert pdf.startswith(b"%PDF")
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    for expected in (
        "TAX INVOICE",
        "INV-2026-0001",
        "Finverlo Services",
        "Asha Traders",
        "Invoice reading",
        "Rs 29,498.82",
    ):
        assert expected in text


# ---- over HTTP ----
class Api:
    def __init__(self, world: World) -> None:
        self.world = world
        app = create_app()
        app.dependency_overrides[get_delivery_service] = lambda: world.service
        app.dependency_overrides[get_clock] = lambda: FakeClock(NOW)
        self.app = app
        self.http = TestClient(app)

    def sign_in(self, user_id: uuid.UUID, *, admin: bool = False) -> None:
        user = type("U", (), {"id": user_id, "is_platform_admin": admin})()
        self.app.dependency_overrides[get_current_local_user] = lambda: user


@pytest.fixture
def api(world: World) -> Api:
    return Api(world)


def test_only_a_platform_admin_can_reach_the_admin_endpoints(api: Api) -> None:
    api.sign_in(uuid.uuid4(), admin=False)
    for method, path in (
        ("get", "/api/v1/admin/clients"),
        ("get", "/api/v1/admin/quotes"),
        ("get", "/api/v1/admin/invoices"),
        ("get", "/api/v1/admin/finance-overview"),
        ("get", "/api/v1/admin/business-profile"),
        ("post", f"/api/v1/admin/quotes/{uuid.uuid4()}/issue"),
        ("get", f"/api/v1/admin/invoices/{uuid.uuid4()}/pdf"),
    ):
        assert getattr(api.http, method)(path).status_code == 403, path
    assert api.http.get("/api/v1/admin/clients").json()["error_code"] == "unauthorized_action"


async def test_the_whole_flow_over_http_with_two_clients(api: Api, world: World) -> None:
    admin, asha_login, ravi_login = (
        uuid.uuid4(),
        world.users.register("asha@x.in"),
        world.users.register("ravi@x.in"),
    )
    api.sign_in(admin, admin=True)
    http = api.http
    assert (
        http.put(
            "/api/v1/admin/business-profile",
            json=dict(
                legal_name="Finverlo Services",
                address="Pune",
                gstin="",
                pan="",
                payment_instructions="UPI x",
                default_terms="",
            ),
        ).status_code
        == 200
    )
    asha = http.post(
        "/api/v1/admin/clients", json=dict(company="Asha Traders", contact_name="Asha", email="asha@x.in")
    ).json()
    ravi = http.post(
        "/api/v1/admin/clients", json=dict(company="Ravi Stores", contact_name="Ravi", email="ravi@x.in")
    ).json()
    for client, email in ((asha, "asha@x.in"), (ravi, "ravi@x.in")):
        assert (
            http.post(f"/api/v1/admin/clients/{client['id']}/portal-users", json={"email": email}).status_code
            == 201
        )
    assert (
        http.post(
            f"/api/v1/admin/clients/{asha['id']}/portal-users", json={"email": "nobody@x.in"}
        ).status_code
        == 422
    )

    items = [{"description": "Dashboard", "quantity": 2, "unit_price_inr": 10000}]
    quote = http.post(
        "/api/v1/admin/quotes",
        json=dict(client_id=asha["id"], title="Dashboards", items=items, gst_percent=18),
    ).json()
    assert quote["status"] == "draft" and quote["totals"]["total_paise"] == 23_600_00
    assert http.post(f"/api/v1/admin/quotes/{quote['id']}/issue").json()["number"] == "Q-2026-0001"
    assert http.patch(f"/api/v1/admin/quotes/{quote['id']}", json={"title": "x"}).status_code == 409
    assert http.get(f"/api/v1/admin/quotes/{quote['id']}/pdf").headers["content-type"] == "application/pdf"

    # Asha's login sees it; Ravi's does not, and cannot touch it
    api.sign_in(asha_login)
    mine = http.get("/api/v1/portal/me").json()
    assert [q["id"] for q in mine["quotes"]] == [quote["id"]] and mine["client"]["company"] == "Asha Traders"
    assert http.get(f"/api/v1/portal/quotes/{quote['id']}/pdf").status_code == 200
    api.sign_in(ravi_login)
    assert http.get("/api/v1/portal/me").json()["quotes"] == []
    assert http.get(f"/api/v1/portal/quotes/{quote['id']}/pdf").status_code == 404
    assert http.post(f"/api/v1/portal/quotes/{quote['id']}/respond", json={"accept": True}).status_code == 404
    api.sign_in(uuid.uuid4())
    assert http.get("/api/v1/portal/me").status_code == 404  # a login with no client account

    api.sign_in(asha_login)
    accepted = http.post(f"/api/v1/portal/quotes/{quote['id']}/respond", json={"accept": True}).json()
    assert accepted["status"] == "accepted"
    assert (
        http.post("/api/v1/admin/clients", json={}).status_code == 403
    )  # the client cannot use admin routes

    api.sign_in(admin, admin=True)
    invoice = http.post(f"/api/v1/admin/quotes/{quote['id']}/invoice").json()
    assert invoice["status"] == "draft"
    invoice = http.post(f"/api/v1/admin/invoices/{invoice['id']}/issue").json()
    paid = http.post(
        f"/api/v1/admin/invoices/{invoice['id']}/payments",
        json=dict(amount_paise=10_000_00, paid_on="2026-12-09", method="upi", reference="UTR9"),
    ).json()
    assert paid["payment_status"] == "part_paid" and paid["balance_paise"] == 13_600_00
    over = http.post(
        f"/api/v1/admin/invoices/{invoice['id']}/payments",
        json=dict(amount_paise=99_999_00, paid_on="2026-12-09", method="upi"),
    )
    assert over.status_code == 422
    overview = http.get("/api/v1/admin/finance-overview").json()
    assert overview["invoiced_paise"] == 23_600_00 and overview["received_paise"] == 10_000_00

    api.sign_in(asha_login)
    shown = http.get("/api/v1/portal/me").json()["invoices"]
    assert [i["number"] for i in shown] == ["INV-2026-0001"] and shown[0]["balance_paise"] == 13_600_00
    api.sign_in(ravi_login)
    assert http.get("/api/v1/portal/me").json()["invoices"] == []
    assert http.get(f"/api/v1/portal/invoices/{invoice['id']}/pdf").status_code == 404
