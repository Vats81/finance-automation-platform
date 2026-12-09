"""Quotations, invoices and projects for automation services: the money arithmetic and the allowed moves.

Pure functions, no I/O. Money is whole paise; rupees only appear on line items (a rupee price per unit).
"""

from dataclasses import dataclass
from datetime import date
from enum import Enum


class QuoteStatus(str, Enum):
    DRAFT = "draft"
    ISSUED = "issued"  # approved by the admin and visible to the client
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"


class InvoiceStatus(str, Enum):
    DRAFT = "draft"
    ISSUED = "issued"
    VOID = "void"


class ProjectStatus(str, Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


PAYMENT_METHODS = ("bank_transfer", "upi", "cash", "cheque", "other")
MAX_GST_PERCENT = 28
MAX_ITEMS = 50
QUOTE_VALID_DAYS = 15

# what the admin can do to a quotation, and what the client can do to an issued one
QUOTE_ADMIN_MOVES: dict[QuoteStatus, frozenset[QuoteStatus]] = {
    QuoteStatus.DRAFT: frozenset({QuoteStatus.ISSUED}),
    QuoteStatus.ISSUED: frozenset({QuoteStatus.WITHDRAWN}),
    QuoteStatus.ACCEPTED: frozenset(),
    QuoteStatus.DECLINED: frozenset(),
    QuoteStatus.WITHDRAWN: frozenset(),
}
QUOTE_CLIENT_MOVES = frozenset({QuoteStatus.ACCEPTED, QuoteStatus.DECLINED})
QUOTE_CLIENT_VISIBLE = frozenset({QuoteStatus.ISSUED, QuoteStatus.ACCEPTED, QuoteStatus.DECLINED})


@dataclass(frozen=True)
class Totals:
    subtotal_paise: int
    gst_paise: int
    total_paise: int


def line_total_paise(item: dict) -> int:
    return int(item["quantity"]) * int(item["unit_price_inr"]) * 100


def totals(items: list[dict], gst_percent: int) -> Totals:
    subtotal = sum(line_total_paise(item) for item in items)
    gst = (subtotal * gst_percent + 50) // 100  # half up, in whole paise
    return Totals(subtotal, gst, subtotal + gst)


def payment_status(total_paise: int, paid_paise: int) -> str:
    if paid_paise <= 0:
        return "unpaid"
    return "paid" if paid_paise >= total_paise else "part_paid"


def quote_is_expired(valid_until: date | None, today: date) -> bool:
    return valid_until is not None and valid_until < today


def next_number(prefix: str, year: int, existing: list[str]) -> str:
    """`Q-2026-0007` after the highest `Q-2026-n` already issued. Other years and odd values are ignored."""
    stem = f"{prefix}-{year}-"
    taken = [int(n[len(stem) :]) for n in existing if n.startswith(stem) and n[len(stem) :].isdigit()]
    return f"{stem}{max(taken, default=0) + 1:04d}"
