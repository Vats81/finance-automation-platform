import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from app.payment_reminders.domain.rules import (
    ReminderSettings,
    SentReminder,
    UnpaidBill,
    build_queue,
    compose,
    money,
)

TODAY = date(2027, 3, 31)
ASHA = uuid.uuid4()


def bill(days_ago: int, *, due: date | None = None, customer: uuid.UUID | None = ASHA, number: str = "INV-1"):
    return UnpaidBill(
        uuid.uuid4(), customer, number, date.fromordinal(TODAY.toordinal() - days_ago), due, Decimal("1200")
    )


def sent(b: UnpaidBill, stage: int, when: datetime) -> SentReminder:
    assert b.customer_id
    return SentReminder(uuid.uuid4(), b.sale_id, b.customer_id, stage, "email", uuid.uuid4(), when)


def test_a_bill_with_no_due_date_is_late_after_the_credit_days() -> None:
    settings = ReminderSettings(credit_days=15, stage_days=(3, 7, 15))
    assert build_queue([bill(17)], [], settings, TODAY).ready == ()  # 2 days late
    assert build_queue([bill(17)], [], settings, TODAY).not_late_yet == 1
    [reminder] = build_queue([bill(18)], [], settings, TODAY).ready  # 3 days late
    assert (reminder.bills[0].days_late, reminder.bills[0].stage) == (3, 3)


def test_a_written_due_date_wins_over_the_credit_days() -> None:
    [reminder] = build_queue([bill(5, due=date(2027, 3, 27))], [], ReminderSettings(), TODAY).ready
    assert reminder.bills[0].days_late == 4


def test_a_very_old_bill_gets_one_reminder_at_the_latest_stage() -> None:
    old = bill(200)
    [reminder] = build_queue([old], [], ReminderSettings(), TODAY).ready
    assert reminder.bills[0].stage == 15
    after = build_queue(
        [old], [sent(old, 15, datetime(2027, 3, 1, tzinfo=timezone.utc))], ReminderSettings(), TODAY
    )
    assert after.ready == () and after.already_reminded == 1


def test_the_next_stage_makes_the_bill_due_again() -> None:
    b = bill(15 + 7)
    history = [sent(b, 3, datetime(2027, 3, 27, tzinfo=timezone.utc))]
    [reminder] = build_queue([b], history, ReminderSettings(), TODAY).ready
    assert reminder.bills[0].stage == 7 and reminder.last_reminded_at == history[0].sent_at


def test_nobody_is_written_to_twice_in_one_day() -> None:
    first, second = bill(40, number="INV-1"), bill(20, number="INV-2")
    this_morning = datetime(2027, 3, 31, 3, 0, tzinfo=timezone.utc)
    queue = build_queue([first, second], [sent(first, 15, this_morning)], ReminderSettings(), TODAY)
    assert queue.ready == () and queue.already_reminded == 1


def test_bills_without_a_customer_are_counted_not_listed() -> None:
    queue = build_queue([bill(40, customer=None)], [], ReminderSettings(), TODAY)
    assert queue.ready == () and queue.without_customer == 1


def test_rupees_use_indian_grouping() -> None:
    assert money(Decimal("1234567.5"), "INR") == "₹12,34,567.50"
    assert money(Decimal("999"), "INR") == "₹999.00"
    assert money(Decimal("100000"), "INR") == "₹1,00,000.00"
    assert money(Decimal("1234.5"), "USD") == "USD 1,234.50"


def test_the_message_lists_the_bills_and_only_mentions_written_due_dates() -> None:
    bills = [bill(40, number="INV-1"), bill(30, due=date(2027, 3, 10), number="INV-2")]
    [reminder] = build_queue(bills, [], ReminderSettings(), TODAY).ready
    subject, body = compose(
        reminder,
        customer_name="Asha\r\nBcc: x@example.com",
        business_name="Gupta Stores",
        currency="INR",
        upi_id="gupta@upi",
        language="en",
    )
    assert subject == "Payment reminder from Gupta Stores: ₹2,400.00"
    assert "Hello Asha Bcc: x@example.com," in body  # kept on one line
    assert "- Bill INV-1 dated 19 Feb 2027: ₹1,200.00\n" in body
    assert "- Bill INV-2 dated 01 Mar 2027: ₹1,200.00 (was due 10 Mar 2027)" in body
    assert "UPI to gupta@upi" in body

    hindi = compose(
        reminder,
        customer_name="Asha",
        business_name="Gupta Stores",
        currency="INR",
        upi_id=None,
        language="hi",
    )[1]
    assert "नमस्ते Asha," in hindi and "UPI" not in hindi
