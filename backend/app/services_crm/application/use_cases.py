import logging
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from app.services_crm.application.ports import ILeadStore, Lead
from app.services_crm.domain.pipeline import (
    ALLOWED_MOVES,
    CONVERTED_STATUSES,
    OPEN_STATUSES,
    QUALIFIED_SCORE,
    LeadStatus,
    score_lead,
)
from app.shared.application.ports import IEmailSender
from app.shared.domain.exceptions import ConflictException, NotFoundException, ValidationException

logger = logging.getLogger(__name__)

# A consultation can be asked for from today up to this far ahead.
MAX_BOOKING_DAYS = 60
_ACK_WINDOW = timedelta(hours=24)


@dataclass(frozen=True)
class SubmitLeadCommand:
    name: str
    company: str
    email: str
    industry: str
    phone: str | None = None
    company_size: str | None = None
    challenges: str | None = None
    existing_tools: str | None = None
    services: tuple[str, ...] = ()
    budget: str | None = None
    timeline: str | None = None
    preferred_date: date | None = None
    preferred_slot: str | None = None
    source: str | None = None


def _one_line(value: str) -> str:
    return " ".join(value.split())


class SubmitLeadUseCase:
    """Saves the lead first; the emails are best-effort and never lose it or fail the visitor's request.

    The acknowledgement goes to an address a stranger typed, so it carries no text from the form (it cannot be
    used to send someone a message of the sender's choosing) and goes at most once a day per address.
    """

    def __init__(
        self,
        store: ILeadStore,
        email_sender: IEmailSender,
        *,
        inbox_email: str,
        support_email: str,
        now: datetime,
    ) -> None:
        self._store = store
        self._email = email_sender
        self._inbox = inbox_email.strip()
        self._support = support_email.strip()
        self._now = now

    async def execute(self, command: SubmitLeadCommand) -> Lead:
        today = self._now.date()
        if command.preferred_date is not None:
            # one day of slack: the visitor's calendar may be ahead of or behind the server's
            if not today - timedelta(days=1) <= command.preferred_date <= today + timedelta(MAX_BOOKING_DAYS):
                raise ValidationException(f"Pick a date within the next {MAX_BOOKING_DAYS} days.")

        email = command.email.strip().lower()
        already_acknowledged = await self._store.has_recent_from(email, since=self._now - _ACK_WINDOW)
        scored = score_lead(
            email=email,
            phone=command.phone,
            company_size=command.company_size,
            budget=command.budget,
            timeline=command.timeline,
            services=list(command.services),
            challenges=command.challenges,
        )
        lead = await self._store.add(
            Lead(
                id=uuid.uuid4(),
                name=_one_line(command.name),
                company=_one_line(command.company),
                email=email,
                phone=command.phone,
                industry=command.industry,
                company_size=command.company_size,
                challenges=command.challenges,
                existing_tools=command.existing_tools,
                services=list(command.services),
                budget=command.budget,
                timeline=command.timeline,
                preferred_date=command.preferred_date,
                preferred_slot=command.preferred_slot,
                source=command.source,
                status=LeadStatus.NEW.value,
                score=scored.score,
                score_reasons=scored.reasons,
                follow_up_on=today + timedelta(days=1),
            )
        )
        await self._notify_owner(lead)
        if not already_acknowledged:
            await self._acknowledge(lead)
        return lead

    async def _notify_owner(self, lead: Lead) -> None:
        if not self._inbox:
            logger.info("Lead %s saved; CONTACT_INBOX_EMAIL not set, owner not emailed.", lead.id)
            return
        slot = f"{lead.preferred_date} {lead.preferred_slot or ''}".strip() if lead.preferred_date else "none"
        body = "\n".join(
            [
                f"Score: {lead.score}/100",
                f"Name: {lead.name}",
                f"Company: {lead.company} ({lead.industry}, size {lead.company_size or '?'})",
                f"Email: {lead.email}",
                f"Phone: {lead.phone or '(not given)'}",
                f"Services: {', '.join(lead.services) or '(not chosen)'}",
                f"Budget: {lead.budget or '?'}; timeline: {lead.timeline or '?'}",
                f"Preferred call: {slot}",
                "",
                lead.challenges or "(no description)",
            ]
        )
        await self._send(self._inbox, f"New enquiry from {lead.company}", body, lead.id)

    async def _acknowledge(self, lead: Lead) -> None:
        body = (
            "Hello,\n\n"
            "Thank you for asking Finverlo about a consultation. We have your request and will reply to "
            "arrange a time. A preferred slot is not a confirmed booking until we write back.\n\n"
            "Please do not email passwords, bank details or confidential files.\n\n"
            f"If you did not send a request, you can ignore this message or tell us at {self._support}.\n\n"
            "Finverlo"
        )
        await self._send(lead.email, "We have your consultation request", body, lead.id, self._support)

    async def _send(
        self, to: str, subject: str, body: str, lead_id: uuid.UUID, reply_to: str | None = None
    ) -> None:
        try:
            await self._email.send(to=to, subject=subject, body=body, reply_to=reply_to or None)
        except Exception:  # noqa: BLE001 - the lead is already saved
            logger.exception("Lead %s saved but an email failed.", lead_id)


@dataclass(frozen=True)
class UpdateLeadCommand:
    lead_id: uuid.UUID
    actor_user_id: uuid.UUID
    status: LeadStatus | None = None
    notes: str | None = None
    follow_up_on: date | None = None
    clear_follow_up: bool = False
    estimated_value_inr: int | None = None


async def update_lead(store: ILeadStore, command: UpdateLeadCommand, *, now: datetime) -> Lead:
    lead = await store.get(command.lead_id)
    if lead is None:
        raise NotFoundException("Lead not found")
    changes: list[str] = []
    if command.status is not None and command.status.value != lead.status:
        if command.status not in ALLOWED_MOVES[LeadStatus(lead.status)]:
            raise ConflictException(f"A lead cannot move from {lead.status} to {command.status.value}.")
        changes.append(f"status {lead.status} -> {command.status.value}")
        lead.status = command.status.value
        if command.status == LeadStatus.WON:
            lead.won_at = now
        elif command.status not in CONVERTED_STATUSES:
            lead.won_at = None
        if command.status not in OPEN_STATUSES:
            lead.follow_up_on = None
    if command.notes is not None and (command.notes or None) != lead.notes:
        lead.notes = command.notes or None
        changes.append("notes edited")
    if command.clear_follow_up and lead.follow_up_on is not None:
        lead.follow_up_on = None
        changes.append("follow-up cleared")
    elif command.follow_up_on is not None and command.follow_up_on != lead.follow_up_on:
        lead.follow_up_on = command.follow_up_on
        changes.append(f"follow-up on {command.follow_up_on}")
    if command.estimated_value_inr is not None and command.estimated_value_inr != lead.estimated_value_inr:
        lead.estimated_value_inr = command.estimated_value_inr
        changes.append(f"estimated value {command.estimated_value_inr}")
    if not changes:
        return lead
    return await store.save(lead, event="; ".join(changes), actor_user_id=command.actor_user_id)


def follow_ups_due(leads: list[Lead], today: date) -> list[Lead]:
    return [
        lead
        for lead in leads
        if lead.follow_up_on is not None and lead.follow_up_on <= today and lead.status in OPEN_STATUSES
    ]


@dataclass(frozen=True)
class PipelineOverview:
    total_leads: int
    qualified_leads: int
    open_leads: int
    won_leads: int
    lost_leads: int
    # won / (won + lost): leads still open are not counted either way. None until something is decided.
    conversion_rate: float | None
    follow_ups_due: int
    open_value_inr: int
    won_value_inr: int
    by_status: dict[str, int]
    by_source: dict[str, int]
    by_industry: dict[str, int]


def build_overview(leads: list[Lead], today: date) -> PipelineOverview:
    won = [lead for lead in leads if lead.status in CONVERTED_STATUSES]
    lost = [lead for lead in leads if lead.status == LeadStatus.LOST]
    open_ = [lead for lead in leads if lead.status in OPEN_STATUSES]
    decided = len(won) + len(lost)
    return PipelineOverview(
        total_leads=len(leads),
        qualified_leads=sum(1 for lead in leads if lead.score >= QUALIFIED_SCORE),
        open_leads=len(open_),
        won_leads=len(won),
        lost_leads=len(lost),
        conversion_rate=len(won) / decided if decided else None,
        follow_ups_due=len(follow_ups_due(leads, today)),
        open_value_inr=sum(lead.estimated_value_inr or 0 for lead in open_),
        won_value_inr=sum(lead.estimated_value_inr or 0 for lead in won),
        by_status=dict(Counter(lead.status for lead in leads)),
        by_source=dict(Counter(lead.source or "website" for lead in leads)),
        by_industry=dict(Counter(lead.industry for lead in leads)),
    )


async def send_follow_up_reminder(
    store: ILeadStore, email_sender: IEmailSender, *, inbox_email: str, today: date, admin_url: str
) -> int:
    """One email to the owner listing the leads waiting on them. Returns how many were listed."""
    due = follow_ups_due(await store.list_all(limit=5000), today)
    if not due or not inbox_email.strip():
        return 0
    lines = [f"- {lead.company} ({lead.name}), {lead.status}, due {lead.follow_up_on}" for lead in due]
    await email_sender.send(
        to=inbox_email.strip(),
        subject=f"{len(due)} follow-up(s) due",
        body="\n".join([*lines, "", f"Open the pipeline: {admin_url}"]),
    )
    return len(due)
