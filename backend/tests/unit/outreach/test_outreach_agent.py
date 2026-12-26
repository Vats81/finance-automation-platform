from datetime import datetime, timedelta, timezone

from app.outreach.application.ports import AgentSettings
from app.outreach.application.service import OutreachAgent
from app.outreach.domain.agent import clean_opening, parse_import
from app.shared.application.ports import AiProviderError, AiResponse, IAiClient
from tests.fakes.fake_outreach_store import FakeOutreachStore

MONDAY = datetime(2026, 12, 28, 2, 0, tzinfo=timezone.utc)  # 7:30 AM in India
SATURDAY = datetime(2027, 1, 2, 2, 0, tzinfo=timezone.utc)


def agent(store: FakeOutreachStore, now: datetime = MONDAY, ai: IAiClient | None = None) -> OutreachAgent:
    return OutreachAgent(store, now=now, site_url="https://www.finverlo.com/", ai=ai)


async def loaded(count: int = 3, **settings: object) -> FakeOutreachStore:
    store = FakeOutreachStore()
    store.settings = AgentSettings(**{"enabled": True, **settings})  # type: ignore[arg-type]
    text = "\n".join(f"a{i}@example.in, Firm {i}, firm" for i in range(count))
    await agent(store).import_prospects(text, "services")
    return store


def statuses(store: FakeOutreachStore) -> list[str]:
    return [p.status for p in sorted(store.rows.values(), key=lambda p: p.position)]


class Ai(IAiClient):
    def __init__(self, answer: str | Exception) -> None:
        self.answer = answer
        self.asked: list[str] = []

    async def send(self, *, system: str, messages: list[dict], tools: list[dict]) -> AiResponse:
        self.asked.append(messages[0]["content"])
        if isinstance(self.answer, Exception):
            raise self.answer
        return AiResponse(text=self.answer, tool_calls=[], stop_reason="end_turn")


def test_the_contact_files_can_be_pasted_as_they_are() -> None:
    text = """type | name | email | role
ad | Nova Tools | Contact@Nova.example | MIS Executive
firm | team | info@x.co.in |
| 3 | Kumar & Co | Pune | kumar@y.in | kumar.in |
plain@z.in, Plain Stores, shop

no address on this line
firm | Again | contact@nova.example |"""
    found, ignored = parse_import(text, "services")

    assert [(p.email, p.name, p.segment) for p in found] == [
        ("contact@nova.example", "Nova Tools", "services"),
        ("info@x.co.in", "team", "firm"),
        ("kumar@y.in", "Kumar & Co", "services"),
        ("plain@z.in", "Plain Stores", "shop"),
    ]
    assert found[0].context == "MIS Executive"
    assert ignored == 2  # the header and the line without an address


async def test_importing_again_adds_nobody_twice() -> None:
    store = await loaded(2)

    result = await agent(store).import_prospects("A0@example.in\nnew@example.in", "shop")

    assert result == {"added": 1, "already_listed": 1, "ignored": 0}
    assert len(store.rows) == 3


async def test_nothing_is_sent_until_the_agent_is_switched_on_or_at_weekends() -> None:
    off = await loaded(enabled=False)
    on = await loaded()

    assert await agent(off).next_batch() == []
    assert await agent(on, SATURDAY).next_batch() == []
    assert statuses(off) == statuses(on) == ["new"] * 3


async def test_a_day_never_goes_over_the_limit_even_if_run_twice() -> None:
    store = await loaded(5, daily_limit=2)

    first = await agent(store).next_batch()
    again = await agent(store, MONDAY + timedelta(hours=3)).next_batch()
    tomorrow = await agent(store, MONDAY + timedelta(days=1)).next_batch()

    assert [m.to for m in first] == ["a0@example.in", "a1@example.in"]
    assert again == []
    assert [m.to for m in tomorrow] == ["a2@example.in", "a3@example.in"]


async def test_every_email_says_how_to_stop_and_unsubscribing_works() -> None:
    store = await loaded(1, sender_name="Asha")
    [email] = await agent(store).next_batch()
    token = next(iter(store.rows.values())).unsubscribe_token

    assert email.body.startswith("Hello Firm 0,")
    assert f"https://www.finverlo.com/unsubscribe?t={token}" in email.body
    assert "Asha" in email.body and "{" not in email.body + email.subject

    await agent(store).unsubscribe(token)
    await agent(store).report(email.id, "first", "sent")  # the send was already on its way

    assert statuses(store) == ["opted_out"]


async def test_wording_the_owner_wrote_cannot_drop_the_way_to_stop() -> None:
    store = await loaded(1, templates={"firm": {"subject": "Hi", "body": "Only {name} and {other}."}})

    [email] = await agent(store).next_batch()

    assert email.body.startswith("Only Firm 0 and {other}.")
    assert "/unsubscribe?t=" in email.body


async def test_a_failed_or_unreported_send_is_not_retried() -> None:
    store = await loaded(2)
    first, _unreported = await agent(store).next_batch()
    await agent(store).report(first.id, "first", "failed", "Invalid address")

    later = await agent(store, MONDAY + timedelta(days=1)).next_batch()

    assert later == []
    assert statuses(store) == ["failed", "sending"]


async def test_someone_already_written_to_is_skipped_and_does_not_use_up_the_day() -> None:
    store = await loaded(3, daily_limit=1)
    [email] = await agent(store).next_batch()
    await agent(store).report(email.id, "first", "already_written")

    [replacement] = await agent(store).next_batch()

    assert replacement.to == "a1@example.in"
    assert statuses(store) == ["skipped", "sending", "new"]


async def test_one_follow_up_only_and_never_after_a_reply() -> None:
    store = await loaded(2, follow_up_days=4)
    for email in await agent(store).next_batch():
        await agent(store).report(email.id, "first", "sent")
    await agent(store).record_inbox(replied=["A1@example.in"], opted_out=[], bounced=[])

    too_soon = await agent(store, MONDAY + timedelta(days=1)).next_batch()
    due = await agent(store, MONDAY + timedelta(days=4)).next_batch()
    await agent(store).report(due[0].id, "follow_up", "sent")
    never_again = await agent(store, MONDAY + timedelta(days=30)).next_batch()

    assert too_soon == never_again == []
    assert [(m.to, m.kind) for m in due] == [("a0@example.in", "follow_up")]
    assert due[0].subject.startswith("Re: ")
    assert statuses(store) == ["followed_up", "replied"]


async def test_bounces_and_opt_outs_from_the_inbox_stop_further_mail() -> None:
    store = await loaded(2, follow_up_days=1)
    for email in await agent(store).next_batch():
        await agent(store).report(email.id, "first", "sent")

    await agent(store).record_inbox(replied=[], opted_out=["a0@example.in"], bounced=["a1@example.in"])
    await agent(store).record_inbox(replied=["a0@example.in"], opted_out=[], bounced=[])

    assert statuses(store) == ["opted_out", "failed"]
    assert await agent(store).awaiting_reply() == []
    assert await agent(store, MONDAY + timedelta(days=9)).next_batch() == []


async def test_the_ai_writes_one_line_only_when_switched_on() -> None:
    ai = Ai("I saw that you are hiring for reporting work.")
    store = FakeOutreachStore()
    store.settings = AgentSettings(enabled=True, use_ai=True)
    await agent(store).import_prospects("ad | Nova Tools | c@nova.example | MIS Executive", "services")

    [email] = await agent(store, ai=ai).next_batch()

    assert "Hello Nova Tools,\n\nI saw that you are hiring for reporting work.\n\n" in email.body
    assert "MIS Executive" in ai.asked[0] and "c@nova.example" not in ai.asked[0]


async def test_an_ai_failure_or_a_suspicious_line_is_left_out() -> None:
    for answer in (AiProviderError("down"), RuntimeError("boom"), "We doubled sales for 40 firms!"):
        store = FakeOutreachStore()
        store.settings = AgentSettings(enabled=True, use_ai=True)
        await agent(store).import_prospects("ad | Nova Tools | c@nova.example | MIS Executive", "services")

        [email] = await agent(store, ai=Ai(answer)).next_batch()

        assert email.body.startswith("Hello Nova Tools,\n\nFinverlo builds")


def test_only_plain_short_sentences_are_accepted_from_the_ai() -> None:
    assert clean_opening('"You make wire mesh in Kolkata."') == "You make wire mesh in Kolkata."
    for bad in (
        "",
        "NONE",
        "Too short",
        "x" * 201,
        "See www.example.com for more today",
        "Two lines here\nand a second one",
        "Save 30 percent on your reporting",
        None,
    ):
        assert clean_opening(bad) == ""


async def test_the_preview_claims_nobody() -> None:
    store = await loaded(3, enabled=False, daily_limit=2)

    assert len(await agent(store).preview()) == 2
    assert statuses(store) == ["new"] * 3
