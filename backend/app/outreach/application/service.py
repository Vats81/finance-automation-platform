"""The outreach agent: decides who is written to today, drafts each email and records what happened.

It never sends mail itself. A connector in the owner's own mailbox asks for the day's batch, sends it and
reports back (see frontend/public/outreach-connector.gs). The app's transactional email provider does not
allow cold outreach, and using it would put password resets at risk.
"""

import logging
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from app.outreach.application.ports import AgentSettings, IOutreachStore, Prospect
from app.outreach.domain.agent import (
    AI_SYSTEM_PROMPT,
    DEFAULT_TEMPLATES,
    FOLLOW_UP_BODY,
    clean_opening,
    compose,
    is_sending_day,
    ist_date,
    parse_import,
)
from app.shared.application.ports import AiProviderError, IAiClient

logger = logging.getLogger(__name__)

_AWAITING_REPLY = ("sent", "followed_up")


@dataclass(frozen=True)
class OutgoingEmail:
    id: uuid.UUID
    kind: str  # "first" or "follow_up"
    to: str
    subject: str
    body: str
    sender_name: str


class OutreachAgent:
    def __init__(
        self, store: IOutreachStore, *, now: datetime, site_url: str, ai: IAiClient | None = None
    ) -> None:
        self._store = store
        self._now = now
        self._site_url = site_url.rstrip("/")
        self._ai = ai  # None when no AI provider is configured

    # ------------------------------------------------------------ the owner

    async def import_prospects(self, text: str, default_segment: str) -> dict[str, int]:
        parsed, without_email = parse_import(text, default_segment)
        await self._store.get_settings(lock=True)
        existing = await self._store.list_all()
        known = {p.email for p in existing}
        position = max((p.position for p in existing), default=0)
        fresh = []
        for item in parsed:
            if item.email in known:
                continue
            position += 1
            fresh.append(
                Prospect(
                    email=item.email,
                    name=item.name,
                    segment=item.segment,
                    context=item.context,
                    unsubscribe_token=secrets.token_urlsafe(24),
                    position=position,
                )
            )
        await self._store.add(fresh)
        await self._store.commit()
        return {"added": len(fresh), "already_listed": len(parsed) - len(fresh), "ignored": without_email}

    async def update_settings(self, settings: AgentSettings) -> None:
        await self._store.save_settings(settings)
        await self._store.commit()

    def sent_today(self, prospects: list[Prospect]) -> int:
        today = ist_date(self._now)
        return sum(
            1
            for p in prospects
            for claimed in (p.first_claimed_at, p.follow_up_claimed_at)
            if claimed and ist_date(claimed) == today
        )

    async def preview(self) -> list[OutgoingEmail]:
        """What the next run would send, without claiming anyone or calling the AI."""
        settings = await self._store.get_settings()
        due = self._due(settings, await self._store.list_all())
        return [self._draft(settings, prospect, kind, "") for prospect, kind in due[: settings.daily_limit]]

    # ------------------------------------------------------------ the connector

    async def next_batch(self) -> list[OutgoingEmail]:
        settings = await self._store.get_settings(lock=True)
        if not settings.enabled or not is_sending_day(self._now):
            return []
        prospects = await self._store.list_all()
        room = max(0, settings.daily_limit - self.sent_today(prospects))
        chosen = self._due(settings, prospects)[:room]
        for prospect, kind in chosen:
            prospect.status = "sending"  # claimed before anything is sent, so nobody is written to twice
            if kind == "first":
                prospect.first_claimed_at = self._now
                prospect.subject = self._template(settings, prospect.segment)["subject"]
            else:
                prospect.follow_up_claimed_at = self._now
            await self._store.save(prospect)
        await self._store.commit()

        batch = []
        for prospect, kind in chosen:  # drafted after the commit, so a slow AI call holds no lock
            opening = await self._opening(prospect) if settings.use_ai and kind == "first" else ""
            batch.append(self._draft(settings, prospect, kind, opening))
        return batch

    async def report(self, prospect_id: uuid.UUID, kind: str, outcome: str, error: str = "") -> None:
        """`outcome` is sent, already_written or failed."""
        prospect = await self._store.get(prospect_id)
        if prospect is None:
            return
        waiting = prospect.status == "sending"
        first = kind == "first"
        if outcome == "sent":
            if first:
                prospect.first_sent_at = self._now
            else:
                prospect.follow_up_sent_at = self._now
            if waiting:  # a reply or opt-out that arrived meanwhile wins
                prospect.status = "sent" if first else "followed_up"
        elif waiting and outcome == "already_written" and first:
            prospect.status = "skipped"
            prospect.first_claimed_at = None  # nothing went out, so it doesn't use up today's limit
        elif waiting:
            prospect.status = "failed" if first else "sent"
            prospect.last_error = error[:300]
        await self._store.save(prospect)
        await self._store.commit()

    async def awaiting_reply(self) -> list[str]:
        return [p.email for p in await self._store.list_all() if p.status in _AWAITING_REPLY]

    async def record_inbox(self, *, replied: list[str], opted_out: list[str], bounced: list[str]) -> None:
        by_email = {p.email: p for p in await self._store.list_all()}
        for emails, status in ((bounced, "failed"), (replied, "replied"), (opted_out, "opted_out")):
            for email in emails:
                prospect = by_email.get(email.lower())
                if prospect is None or prospect.status == "opted_out":
                    continue
                self.mark(prospect, status)
                if status == "failed":
                    prospect.last_error = "The email bounced."
                await self._store.save(prospect)
        await self._store.commit()

    def mark(self, prospect: Prospect, status: str) -> None:
        prospect.status = status
        if status == "replied":
            prospect.replied_at = self._now

    async def unsubscribe(self, token: str) -> None:
        prospect = await self._store.find_by_token(token)
        if prospect is not None:
            prospect.status = "opted_out"
            await self._store.save(prospect)
            await self._store.commit()

    # ------------------------------------------------------------ internals

    def _due(self, settings: AgentSettings, prospects: list[Prospect]) -> list[tuple[Prospect, str]]:
        follow_ups: list[tuple[Prospect, str]] = []
        if settings.follow_up_days > 0:
            cutoff = self._now - timedelta(days=settings.follow_up_days)
            follow_ups = [
                (p, "follow_up")
                for p in prospects
                if p.status == "sent"
                and p.follow_up_claimed_at is None
                and p.first_sent_at is not None
                and p.first_sent_at <= cutoff
            ]
        return follow_ups + [(p, "first") for p in prospects if p.status == "new"]

    def _template(self, settings: AgentSettings, segment: str) -> dict[str, str]:
        return settings.templates.get(segment) or DEFAULT_TEMPLATES[segment]

    def _draft(self, settings: AgentSettings, prospect: Prospect, kind: str, opening: str) -> OutgoingEmail:
        template = self._template(settings, prospect.segment)
        first = kind == "first"
        return OutgoingEmail(
            id=prospect.id,
            kind=kind,
            to=prospect.email,
            subject=template["subject"] if first else f"Re: {prospect.subject or template['subject']}",
            body=compose(
                template["body"] if first else FOLLOW_UP_BODY,
                name=prospect.name,
                sender=settings.sender_name,
                opening=opening,
                unsubscribe_url=f"{self._site_url}/unsubscribe?t={prospect.unsubscribe_token}",
            ),
            sender_name=settings.sender_name,
        )

    async def _opening(self, prospect: Prospect) -> str:
        if self._ai is None or not prospect.context:
            return ""
        facts = f"Business name: {prospect.name}\nWhat we know: {prospect.context}"
        try:
            answer = await self._ai.send(
                system=AI_SYSTEM_PROMPT, messages=[{"role": "user", "content": facts}], tools=[]
            )
        except AiProviderError:
            logger.warning("Outreach: the AI service failed, sending without an opening line")
            return ""
        except Exception:  # an AI problem must never stop the day's emails
            logger.exception("Outreach: drafting failed, sending without an opening line")
            return ""
        return clean_opening(answer.text)
