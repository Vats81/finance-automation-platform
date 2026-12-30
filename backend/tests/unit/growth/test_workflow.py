"""Lead to email to reply to sales, end to end, with no real website, mailbox or AI."""

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
import pytest
from sqlalchemy import select

from app.config.settings import get_settings
from app.growth.agents import outreach, sales
from app.growth.approvals import AlreadyDecided, decide
from app.growth.core import suppress
from app.growth.engine import Engine, enqueue
from app.growth.kpis import kpis
from app.growth.leads import NewLead, add_lead
from app.growth.models import (
    GrowthActionModel,
    GrowthApprovalModel,
    GrowthExecutionModel,
    GrowthLeadModel,
    GrowthMessageModel,
    GrowthOpportunityModel,
    GrowthReportModel,
    GrowthTaskModel,
)
from app.growth.registry import HANDLERS
from app.growth.settings import ensure_agents, load_settings, save_settings
from app.growth.web import Web

# Monday 4 January 2027, 10:00 in India
NOW = datetime(2027, 1, 4, 4, 30, tzinfo=timezone.utc)
ACCOUNT = "hello@finverlo.com"
SITE = "https://www.finverlo.com"


def _engine(db: Any, web: Web | None = None) -> Engine:
    settings = get_settings().model_copy(
        update={"disable_external_side_effects": False, "ai_provider": "console"}
    )
    return Engine(db, settings, HANDLERS, web or Web(enabled=False))


async def _configure(db: Any, *, mode: str = "autonomous", **growth_changes: Any) -> None:
    async with db() as session:
        agents = await ensure_agents(session)
        for key in ("outreach", "sales"):
            agents[key].enabled = True
        agents["outreach"].mode = mode
        growth = await load_settings(session)
        await save_settings(session, growth.model_copy(update=growth_changes))
        await session.commit()


async def _add(db: Any, email: str, segment: str = "firm", **more: Any) -> None:
    async with db() as session:
        await add_lead(
            session,
            NewLead(email=email, company=email.split("@")[1], segment=segment, **more),
            source="import",
            email_status="imported_unverified",
            qualify_score=40,
            now=NOW,
        )
        await session.commit()


async def _batch(db: Any, now: datetime = NOW, account: str = ACCOUNT) -> tuple[list[dict], str]:
    async with db() as session:
        growth = await load_settings(session, lock=True)
        agent = (await ensure_agents(session))["outreach"]
        result = await outreach.next_batch(session, growth, agent, account, now, SITE)
        await session.commit()
        return result


async def _sent(db: Any, item: dict, now: datetime = NOW, outcome: str = "sent") -> None:
    async with db() as session:
        import uuid

        assert await outreach.record_sent(session, uuid.UUID(item["id"]), outcome, "", now)
        await session.commit()


async def _reply(db: Any, email: str, text: str, now: datetime = NOW, kind: str = "replied") -> str | None:
    async with db() as session:
        category = await outreach.receive(
            session, await load_settings(session), email=email, kind=kind, text=text, now=now
        )
        await session.commit()
        return category


async def _all(db: Any, model: Any) -> list[Any]:
    async with db() as session:
        return list((await session.execute(select(model))).scalars())


async def _prepare(engine: Engine, now: datetime = NOW, key: str = "p1") -> None:
    async with engine.sessions() as session:
        await enqueue(session, "outreach", "prepare", key, now=now)
        await session.commit()
    async with engine.sessions() as session:
        task = (
            await session.execute(select(GrowthTaskModel).where(GrowthTaskModel.idempotency_key == key))
        ).scalar_one()
    assert await engine.run_now(task.id, now) == "completed"


async def test_nothing_is_sent_until_the_owner_turns_it_on(db: Any) -> None:
    await _add(db, "info@nova.example")
    assert (await _batch(db))[1] == "The Outreach Agent is switched off."
    await _configure(db, mode="draft")
    await _prepare(_engine(db))
    assert [m.status for m in await _all(db, GrowthMessageModel)] == ["draft"]
    assert (await _batch(db))[0] == []


async def test_each_email_is_handed_out_once_from_the_right_account_at_the_right_time(db: Any) -> None:
    await _add(db, "info@nova.example")
    await _add(db, "info@other.example")
    await _configure(db, daily_send_limit=1)
    await _prepare(_engine(db))
    assert len(await _all(db, GrowthMessageModel)) == 1  # no more drafts than can be sent

    batch, note = await _batch(db, account="someone@gmail.com")
    assert batch == [] and "@finverlo.com" in note
    early = datetime(2027, 1, 4, 0, 0, tzinfo=timezone.utc)  # 05:30 IST
    assert (await _batch(db, early))[0] == []

    batch, _ = await _batch(db)
    assert len(batch) == 1 and "/unsubscribe?t=" in batch[0]["body"] and "no thanks" in batch[0]["body"]
    assert (await _batch(db))[0] == []  # claimed, and the day's limit is used
    await _sent(db, batch[0])
    lead = next(x for x in await _all(db, GrowthLeadModel) if x.email == batch[0]["to"])
    assert lead.status == "contacted"
    assert [d.stage for d in await _all(db, GrowthOpportunityModel)] == ["contacted"]


async def test_two_follow_ups_go_out_on_business_days_and_no_more(db: Any) -> None:
    await _add(db, "info@nova.example")
    await _configure(db)
    engine = _engine(db)
    await _prepare(engine)
    await _sent(db, (await _batch(db))[0][0])

    for number, day in enumerate((6, 7, 13, 25), start=2):  # Wed, Thu, next Wed, much later
        moment = datetime(2027, 1, day, 4, 30, tzinfo=timezone.utc)
        await _prepare(engine, moment, key=f"p{number}")
        for item in (await _batch(db, moment))[0]:
            await _sent(db, item, moment)

    sent = sorted((m.step, m.sent_at.day) for m in await _all(db, GrowthMessageModel))
    assert sent == [(0, 4), (1, 7), (2, 13)]


async def test_an_interested_reply_stops_follow_ups_and_reaches_sales_for_approval(db: Any) -> None:
    await _add(db, "info@nova.example")
    await _configure(db)
    engine = _engine(db)
    await _prepare(engine)
    await _sent(db, (await _batch(db))[0][0])

    assert await _reply(db, "info@nova.example", "We are interested. How much would it cost?") == "interested"
    assert await _reply(db, "info@nova.example", "We are interested. How much would it cost?") is None  # once
    later = NOW + timedelta(minutes=5)
    await engine.tick(later)
    approvals = [a for a in await _all(db, GrowthApprovalModel) if a.kind == "reply"]
    assert len(approvals) == 1
    assert (await _batch(db, later))[0] == []  # nothing goes without approval

    async with db() as session:
        approval = await session.get(GrowthApprovalModel, approvals[0].id)
        await decide(session, approval, approve=True, actor="admin", now=later, body="Hello, here is more.")
        with pytest.raises(AlreadyDecided):
            await decide(session, approval, approve=True, actor="admin", now=later)
        await session.commit()
    batch, _ = await _batch(db, later)
    assert [(b["reply"], b["to"]) for b in batch] == [(True, "info@nova.example")]
    assert batch[0]["body"].startswith("Hello, here is more.")


async def test_opting_out_and_bouncing_block_the_address_for_good(db: Any) -> None:
    await _add(db, "a@nova.example")
    await _add(db, "b@other.example")
    await _configure(db)
    await _prepare(_engine(db))
    assert await _reply(db, "a@nova.example", "no thanks") == "opt_out"
    assert await _reply(db, "b@other.example", "", kind="bounced") == "bounced"
    assert (await _batch(db))[0] == []
    async with db() as session:
        again = await add_lead(
            session,
            NewLead(email="a@nova.example"),
            source="import",
            email_status="imported_unverified",
            qualify_score=1,
            now=NOW,
        )
        assert again is None
    assert {m.status for m in await _all(db, GrowthMessageModel) if m.direction == "outbound"} == {
        "cancelled"
    }


async def test_a_suppressed_domain_and_a_colleague_already_written_to_are_skipped(db: Any) -> None:
    await _add(db, "a@nova.example")
    await _add(db, "b@nova.example")
    await _add(db, "c@blocked.example")
    async with db() as session:
        await suppress(session, "@blocked.example", "competitor")
        await session.commit()
    await _configure(db)
    await _prepare(_engine(db))
    assert len(await _all(db, GrowthMessageModel)) == 1


async def test_the_emergency_stop_halts_everything(db: Any) -> None:
    await _add(db, "a@nova.example")
    await _configure(db)
    engine = _engine(db)
    await _prepare(engine)
    await _configure(db, emergency_stop=True)
    assert (await _batch(db))[1] == "The emergency stop is on."
    async with db() as session:
        await enqueue(session, "outreach", "prepare", "after-stop", now=NOW, payload={"manual": True})
        await session.commit()
    assert await engine.tick(NOW) == {"created": 0, "ran": 0}


async def test_a_schedule_slot_runs_once_and_the_report_is_written(db: Any) -> None:
    async with db() as session:
        (await ensure_agents(session))["business_manager"].enabled = True
        await session.commit()
    engine = _engine(db)
    assert await engine.tick(NOW) == {"created": 1, "ran": 1}
    assert await engine.tick(NOW + timedelta(minutes=1)) == {"created": 0, "ran": 0}
    reports = await _all(db, GrowthReportModel)
    assert sorted(r.kind for r in reports) == ["daily", "weekly"]  # a Monday
    assert "Top actions for today" in reports[0].body


async def test_work_that_cannot_run_fails_honestly_and_retries_are_limited(db: Any) -> None:
    async with db() as session:
        (await ensure_agents(session))["lead_generation"].enabled = True
        await session.commit()
    engine = _engine(db)  # web reading off: a set-up problem, not worth retrying
    await engine.tick(NOW)
    task = (await _all(db, GrowthTaskModel))[0]
    assert (task.status, task.attempts) == ("failed", 1) and task.error
    assert [a.title for a in await _all(db, GrowthActionModel)] == ["Lead Generation Agent failed"]
    async with db() as session:  # a second task failing the same way adds nothing
        await enqueue(session, "lead_generation", "discover", "again", now=NOW, payload={"manual": True})
        await session.commit()
    await engine.tick(NOW)
    assert len(await _all(db, GrowthActionModel)) == 1

    async def boom(_ctx: Any) -> str:
        raise RuntimeError("temporary")

    flaky = Engine(db, engine.settings, {("sales", "review"): boom}, engine.web)
    async with db() as session:
        (await ensure_agents(session))["sales"].enabled = True
        await enqueue(session, "sales", "review", "r1", now=NOW)
        await session.commit()
    moment = NOW
    for _ in range(3):
        await flaky.tick(moment)
        moment += timedelta(minutes=40)
    retried = next(t for t in await _all(db, GrowthTaskModel) if t.idempotency_key == "r1")
    assert (retried.status, retried.attempts) == ("failed", 3)
    assert len([e for e in await _all(db, GrowthExecutionModel) if e.task_id == retried.id]) == 3


async def test_a_chain_of_agents_cannot_go_on_for_ever(db: Any) -> None:
    async with db() as session:
        assert await enqueue(session, "sales", "review", "deep", depth=5) is None
        assert await enqueue(session, "sales", "review", "same") is not None
        assert await enqueue(session, "sales", "review", "same") is None


async def test_lead_discovery_uses_only_what_a_site_publishes(db: Any) -> None:
    pages = {
        "/": '<meta property="og:site_name" content="Nova Accounting"><title>Nova</title>'
        '<p>Bookkeeping and GST for small firms in Pune</p><a href="/contact">Contact</a>',
        "/contact": "<p>Write to info@nova.example or ceo@elsewhere.example</p>",
    }

    def site(request: httpx.Request) -> httpx.Response:
        body = pages.get(request.url.path)
        return httpx.Response(200 if body else 404, text=body or "", headers={"content-type": "text/html"})

    async def resolve(_host: str) -> list[str]:
        return ["93.184.216.34"]

    async with db() as session:
        agents = await ensure_agents(session)
        agents["lead_generation"].enabled = True
        agents["lead_generation"].config = {
            "websites": ["https://nova.example"],
            "queries": [],
            "segment": "firm",
            "new_leads_per_run": 5,
            "qualify_score": 60,
        }
        await session.commit()
    await _engine(db, Web(transport=httpx.MockTransport(site), resolve=resolve)).tick(NOW)
    [lead] = await _all(db, GrowthLeadModel)
    assert (lead.email, lead.email_status, lead.status) == (
        "info@nova.example",
        "published_on_website",
        "qualified",
    )
    assert lead.source_urls == ["https://nova.example/contact"]


async def test_proposals_use_published_prices_and_discounts_need_approval(db: Any) -> None:
    await _add(db, "a@nova.example")
    async with db() as session:
        lead = (await session.execute(select(GrowthLeadModel))).scalar_one()
        deal = GrowthOpportunityModel(
            lead_id=lead.id, stage="qualified", created_at=NOW, last_activity_at=NOW
        )
        session.add(deal)
        await session.flush()
        with pytest.raises(ValueError, match="published service"):
            await sales.make_document(
                session, deal, kind="proposal", slugs=["made-up"], discount_pct=0, sender="Finverlo", now=NOW
            )
        document = await sales.make_document(
            session, deal, kind="proposal", slugs=["power-bi"], discount_pct=10, sender="Finverlo", now=NOW
        )
        await session.commit()
    assert "₹15,000" in document.body and document.amount_inr == 13500
    assert [a.kind for a in await _all(db, GrowthApprovalModel)] == ["discount"]

    prices = [type("P", (), {"starting_price_inr": 15000})()]
    assert sales.draft_is_safe("Dashboards start from ₹15,000.", prices)  # type: ignore[arg-type]
    assert not sales.draft_is_safe("We can do it for ₹9,000.", prices)  # type: ignore[arg-type]
    assert not sales.draft_is_safe("We guarantee results.", prices)  # type: ignore[arg-type]


async def test_numbers_come_from_records_and_unknown_stays_unknown(db: Any) -> None:
    async with db() as session:
        numbers = await kpis(session, await load_settings(session), NOW)
    assert (numbers["total_leads"], numbers["emails_sent"], numbers["pipeline_value_inr"]) == (0, 0, 0)
    assert numbers["reply_rate"] is None and numbers["cac_inr"] is None


async def test_a_reply_takes_the_waiting_approval_with_the_cancelled_email(db: Any) -> None:
    await _add(db, "info@nova.example")
    await _configure(db, mode="approval")
    await _prepare(_engine(db))
    assert [a.status for a in await _all(db, GrowthApprovalModel)] == ["pending"]
    await _reply(db, "info@nova.example", "We are not interested at present")
    assert [a.status for a in await _all(db, GrowthApprovalModel)] == ["rejected"]
