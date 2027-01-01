"""Payment reminders: who is late, and sending one after a person has looked at it. Nothing goes out on its
own.
"""

import logging
import uuid
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from app.api.rate_limit import limiter
from app.bootstrap.container import get_email_sender, get_uow
from app.bootstrap.unit_of_work import AppUnitOfWork
from app.business.api.dependencies import require_business_role
from app.business.api.permissions import CAN_WRITE
from app.config.settings import get_settings
from app.identity.domain.entities import User
from app.payment_reminders.domain.rules import (
    DueReminder,
    Queue,
    ReminderSettings,
    SentReminder,
    UnpaidBill,
    build_queue,
    compose,
    india_date,
    one_line,
)
from app.payment_reminders.infrastructure.store import IReminderStore, SqlAlchemyReminderStore
from app.sales.application.queries.list_outstanding_sales import (
    ListOutstandingSalesQuery,
    ListOutstandingSalesUseCase,
)
from app.shared.application.ports import IEmailSender
from app.shared.infrastructure.email_sender import ConsoleEmailSender

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/businesses/{business_id}/reminders", tags=["payment reminders"])

DAILY_EMAIL_LIMIT = 50  # per business, so one account cannot burn the platform's sending reputation

Language = Literal["en", "hi"]


async def get_reminder_store(uow: AppUnitOfWork = Depends(get_uow)) -> IReminderStore:
    return SqlAlchemyReminderStore(uow.session)


def get_now() -> datetime:
    return datetime.now(timezone.utc)


class BillOut(BaseModel):
    invoice_number: str
    outstanding: float
    days_late: int
    is_new: bool


class ReminderOut(BaseModel):
    customer_id: uuid.UUID
    name: str
    email: str | None
    phone: str | None
    total: float
    bills: list[BillOut]
    subject: str
    body: str
    last_reminded_at: datetime | None


class QueueOut(BaseModel):
    ready: list[ReminderOut]
    already_reminded: int
    not_late_yet: int
    without_customer: int
    credit_days: int
    stage_days: list[int]
    email_available: bool


class SendBody(BaseModel):
    customer_id: uuid.UUID
    channel: Literal["email", "whatsapp"]
    language: Language = "en"


class SettingsBody(BaseModel):
    credit_days: int = Field(ge=0, le=180)
    stage_days: list[int] = Field(min_length=1, max_length=5)


async def _queue(
    uow: AppUnitOfWork, store: IReminderStore, business_id: uuid.UUID, now: datetime
) -> tuple[Queue, ReminderSettings, list[SentReminder]]:
    sales = await ListOutstandingSalesUseCase(uow).execute(ListOutstandingSalesQuery(business_id=business_id))
    bills = [
        UnpaidBill(
            sale_id=s.id,
            customer_id=s.customer_id,
            invoice_number=s.invoice_number,
            invoice_date=s.invoice_date,
            due_date=s.due_date,
            outstanding=s.outstanding_amount.amount,
        )
        for s in sales
    ]
    settings = await store.settings(business_id)
    history = await store.history(business_id)
    return build_queue(bills, history, settings, india_date(now)), settings, history


async def _describe(
    uow: AppUnitOfWork, business_id: uuid.UUID, reminders: tuple[DueReminder, ...], language: str
) -> list[ReminderOut]:
    business = await uow.businesses.get_by_id(business_id)
    assert business is not None  # the role check has already found it
    customers, _ = await uow.customers.list_for_business(business_id, offset=0, limit=10_000)
    by_id = {c.id: c for c in customers}
    out = []
    for reminder in reminders:
        customer = by_id.get(reminder.customer_id)
        if customer is None:
            continue
        subject, body = compose(
            reminder,
            customer_name=customer.name,
            business_name=business.name,
            currency=business.currency,
            upi_id=business.upi_id,
            language=language,
        )
        out.append(
            ReminderOut(
                customer_id=customer.id,
                name=customer.name,
                email=customer.email.value if customer.email else None,
                phone=customer.phone,
                total=float(reminder.total),
                bills=[
                    BillOut(
                        invoice_number=b.bill.invoice_number,
                        outstanding=float(b.bill.outstanding),
                        days_late=b.days_late,
                        is_new=b.is_new,
                    )
                    for b in reminder.bills
                ],
                subject=subject,
                body=body,
                last_reminded_at=reminder.last_reminded_at,
            )
        )
    return out


@router.get("", response_model=QueueOut)
async def list_reminders(
    business_id: uuid.UUID,
    language: Language = "en",
    _actor: User = Depends(require_business_role()),
    uow: AppUnitOfWork = Depends(get_uow),
    store: IReminderStore = Depends(get_reminder_store),
    sender: IEmailSender = Depends(get_email_sender),
    now: datetime = Depends(get_now),
) -> QueueOut:
    queue, settings, _ = await _queue(uow, store, business_id, now)
    return QueueOut(
        ready=await _describe(uow, business_id, queue.ready, language),
        already_reminded=queue.already_reminded,
        not_late_yet=queue.not_late_yet,
        without_customer=queue.without_customer,
        credit_days=settings.credit_days,
        stage_days=list(settings.stage_days),
        email_available=not isinstance(sender, ConsoleEmailSender),
    )


@router.post("/send", status_code=204)
@limiter.limit(get_settings().rate_limit_write)
async def send_reminder(
    request: Request,
    business_id: uuid.UUID,
    body: SendBody,
    actor: User = Depends(require_business_role(*CAN_WRITE)),
    uow: AppUnitOfWork = Depends(get_uow),
    store: IReminderStore = Depends(get_reminder_store),
    sender: IEmailSender = Depends(get_email_sender),
    now: datetime = Depends(get_now),
) -> Response:
    """Email: sends it. WhatsApp: records that the person sent it from their own phone."""
    queue, _, history = await _queue(uow, store, business_id, now)
    due = next((r for r in queue.ready if r.customer_id == body.customer_id), None)
    described = await _describe(uow, business_id, (due,), body.language) if due else []
    if due is None or not described:
        raise HTTPException(409, "Nothing new is due for this customer. Refresh the list.")
    message = described[0]

    if body.channel == "email":
        if isinstance(sender, ConsoleEmailSender):
            raise HTTPException(503, "Email sending is not set up on this server.")
        if not message.email:
            raise HTTPException(422, "Add an email address for this customer first.")
        today = india_date(now)
        sent_today = {
            (h.customer_id, h.sent_at)
            for h in history
            if h.channel == "email" and india_date(h.sent_at) == today
        }
        if len(sent_today) >= DAILY_EMAIL_LIMIT:
            raise HTTPException(429, f"The limit of {DAILY_EMAIL_LIMIT} reminder emails a day is used up.")

    claimed = await store.claim(
        [
            SentReminder(business_id, b.bill.sale_id, due.customer_id, b.stage, body.channel, actor.id, now)
            for b in due.bills
            if b.is_new
        ]
    )
    if not claimed:
        raise HTTPException(409, "This reminder has already been sent.")

    if body.channel == "email":
        assert message.email is not None
        business = await uow.businesses.get_by_id(business_id)
        assert business is not None
        footer = f"\n\n--\nSent through Finverlo for {one_line(business.name)}. Reply to reach them."
        try:
            await sender.send(
                to=message.email,
                subject=message.subject,
                body=message.body + footer,
                reply_to=business.contact_email or actor.email.value,
            )
        except Exception as exc:  # noqa: BLE001 - nothing is recorded if it did not go
            await store.rollback()
            logger.exception("Payment reminder could not be sent for business %s", business_id)
            raise HTTPException(502, "The email could not be sent. Nothing was recorded.") from exc
    await store.commit()
    return Response(status_code=204)


@router.put("/settings", status_code=204)
async def save_settings(
    business_id: uuid.UUID,
    body: SettingsBody,
    _actor: User = Depends(require_business_role(*CAN_WRITE)),
    store: IReminderStore = Depends(get_reminder_store),
) -> Response:
    days = tuple(sorted(set(body.stage_days)))
    if days[0] < 1 or days[-1] > 365:
        raise HTTPException(422, "Reminder days must be between 1 and 365.")
    await store.save_settings(business_id, ReminderSettings(body.credit_days, days))
    return Response(status_code=204)
