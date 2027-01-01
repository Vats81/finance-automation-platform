"""Which unpaid bills are due a reminder, and what it says. No database or web code here.

A bill with no due date counts as due `credit_days` after the bill date. Each reminder day (for example 3, 7
and 15 days late) is used once per bill. A bill already far past several of them gets one reminder, not
several, and a customer is not written to twice on the same day.
"""

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

IST = timezone(timedelta(hours=5, minutes=30))
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_LISTED_BILLS = 10


def india_date(moment: datetime) -> date:
    if moment.tzinfo is None:  # SQLite hands back UTC without saying so
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(IST).date()


@dataclass(frozen=True)
class ReminderSettings:
    credit_days: int = 15
    stage_days: tuple[int, ...] = (3, 7, 15)


@dataclass(frozen=True)
class UnpaidBill:
    sale_id: uuid.UUID
    customer_id: uuid.UUID | None
    invoice_number: str
    invoice_date: date
    due_date: date | None
    outstanding: Decimal


@dataclass(frozen=True)
class SentReminder:
    business_id: uuid.UUID
    sale_id: uuid.UUID
    customer_id: uuid.UUID
    stage: int
    channel: str
    sent_by: uuid.UUID
    sent_at: datetime


@dataclass(frozen=True)
class LateBill:
    bill: UnpaidBill
    days_late: int
    stage: int
    is_new: bool  # not yet reminded at this stage


@dataclass(frozen=True)
class DueReminder:
    customer_id: uuid.UUID
    bills: tuple[LateBill, ...]  # every late bill, oldest first
    last_reminded_at: datetime | None

    @property
    def total(self) -> Decimal:
        return sum((b.bill.outstanding for b in self.bills), Decimal("0"))


@dataclass(frozen=True)
class Queue:
    ready: tuple[DueReminder, ...]
    already_reminded: int  # customers with late bills but nothing new to say yet
    not_late_yet: int  # unpaid bills
    without_customer: int  # unpaid bills with nobody to write to


def build_queue(
    bills: Sequence[UnpaidBill],
    history: Sequence[SentReminder],
    settings: ReminderSettings,
    today: date,
) -> Queue:
    stages = tuple(sorted(settings.stage_days))
    reached: dict[uuid.UUID, int] = {}  # bill -> highest stage already used
    for sent in history:
        reached[sent.sale_id] = max(sent.stage, reached.get(sent.sale_id, 0))

    late: dict[uuid.UUID, list[LateBill]] = {}
    not_late_yet = without_customer = 0
    for bill in bills:
        if bill.customer_id is None:
            without_customer += 1
            continue
        due = bill.due_date or bill.invoice_date + timedelta(days=settings.credit_days)
        days_late = (today - due).days
        passed = [s for s in stages if s <= days_late]
        if not passed:
            not_late_yet += 1
            continue
        late.setdefault(bill.customer_id, []).append(
            LateBill(bill, days_late, passed[-1], passed[-1] > reached.get(bill.sale_id, 0))
        )

    ready: list[DueReminder] = []
    already_reminded = 0
    for customer_id, items in late.items():
        theirs = [s.sent_at for s in history if s.customer_id == customer_id]
        last = max(theirs, default=None)
        if not any(i.is_new for i in items) or (last is not None and india_date(last) >= today):
            already_reminded += 1
            continue
        items.sort(key=lambda i: (i.bill.invoice_date, i.bill.invoice_number))
        ready.append(DueReminder(customer_id, tuple(items), last))
    ready.sort(key=lambda r: r.total, reverse=True)
    return Queue(tuple(ready), already_reminded, not_late_yet, without_customer)


def money(amount: Decimal, currency: str) -> str:
    """Rupees with Indian grouping (12,34,567.00); anything else with its currency code."""
    if currency != "INR":
        return f"{currency} {amount:,.2f}"
    whole, _, paise = f"{abs(amount):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    sign = "-" if amount < 0 else ""
    return f"{sign}₹{','.join([*groups, tail])}.{paise}"


def one_line(text: str, limit: int = 80) -> str:
    """Names are typed by users and go into subject lines: one line, not too long."""
    return " ".join(text.split())[:limit]


def _day(value: date) -> str:
    return f"{value.day:02d} {_MONTHS[value.month - 1]} {value.year}"


_WORDS: Mapping[str, Mapping[str, str]] = {
    "en": {
        "subject": "Payment reminder from {business}: {amount}",
        "hello": "Hello {name},",
        "intro": "A gentle reminder from {business}: {amount} is pending.",
        "bill": "- Bill {number} dated {date}: {amount}",
        "due": " (was due {date})",
        "more": "- and {n} more",
        "upi": "You can pay by UPI to {upi}.",
        "thanks": "Kindly pay when you can. If you have already paid, please ignore this. Thank you!",
    },
    "hi": {
        "subject": "{business} की ओर से भुगतान की याद: {amount}",
        "hello": "नमस्ते {name},",
        "intro": "{business} की ओर से एक विनम्र याद: {amount} बाकी है।",
        "bill": "- {date} का बिल {number}: {amount}",
        "due": " (देय तारीख {date} थी)",
        "more": "- और {n} बिल",
        "upi": "आप {upi} पर UPI से भुगतान कर सकते हैं।",
        "thanks": "कृपया सुविधा से भुगतान करें। यदि आप भुगतान कर चुके हैं तो इसे अनदेखा करें। धन्यवाद!",
    },
}


def compose(
    reminder: DueReminder,
    *,
    customer_name: str,
    business_name: str,
    currency: str,
    upi_id: str | None,
    language: str,
) -> tuple[str, str]:
    """(subject, body). The wording is fixed so the feature cannot be used to send arbitrary mail."""
    words = _WORDS.get(language, _WORDS["en"])
    business = one_line(business_name)
    total = money(reminder.total, currency)
    lines = []
    for item in reminder.bills[:_LISTED_BILLS]:
        bill = item.bill
        line = words["bill"].format(
            number=one_line(bill.invoice_number, 40),
            date=_day(bill.invoice_date),
            amount=money(bill.outstanding, currency),
        )
        # only mention a due date that was actually written on the bill
        lines.append(line + (words["due"].format(date=_day(bill.due_date)) if bill.due_date else ""))
    if len(reminder.bills) > _LISTED_BILLS:
        lines.append(words["more"].format(n=len(reminder.bills) - _LISTED_BILLS))

    parts = [
        words["hello"].format(name=one_line(customer_name)),
        "",
        words["intro"].format(business=business, amount=total),
        "",
        *lines,
        "",
    ]
    if upi_id:
        parts += [words["upi"].format(upi=one_line(upi_id)), ""]
    parts += [words["thanks"], "", business]
    return words["subject"].format(business=business, amount=total), "\n".join(parts)
