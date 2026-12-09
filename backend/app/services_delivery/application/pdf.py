"""A quotation or an invoice as a PDF, from the business details, the client and the document."""

import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services_delivery.application.ports import BusinessProfile, Client, Invoice, Payment, Quote
from app.services_delivery.domain.documents import line_total_paise, totals

_INK = colors.HexColor("#0f172a")
_MUTED = colors.HexColor("#64748b")
_RULE = colors.HexColor("#cbd5e1")
_BAND = colors.HexColor("#f1f5f9")


def rupees(paise: int) -> str:
    """12345678 paise -> 'Rs 1,23,456.78' (Indian grouping; the PDF's built-in font has no rupee sign)."""
    whole, frac = divmod(abs(paise), 100)
    digits = str(whole)
    head, tail = digits[:-3], digits[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return f"{'-' if paise < 0 else ''}Rs {','.join([*groups, tail])}.{frac:02d}"


def _day(value: date | None) -> str:
    return value.strftime("%d %b %Y") if value else ""


def _para(text: str | None, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(text or "").replace("\n", "<br/>"), style)


def render_document(
    *,
    kind: str,
    doc: Quote | Invoice,
    client: Client,
    profile: BusinessProfile,
    payments: list[Payment] | None = None,
) -> bytes:
    styles = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=9.5, leading=13, textColor=_INK)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11, textColor=_MUTED)
    heading = ParagraphStyle("heading", parent=body, fontSize=18, leading=22, fontName="Helvetica-Bold")
    bold = ParagraphStyle("bold", parent=body, fontName="Helvetica-Bold")

    is_quote = kind == "quote"
    title = "QUOTATION" if is_quote else ("TAX INVOICE" if profile.gstin.strip() else "INVOICE")
    figures = totals(doc.items, doc.gst_percent)
    paid = sum(p.amount_paise for p in payments or [])

    out = io.BytesIO()
    page = SimpleDocTemplate(
        out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm
    )
    story: list = []

    seller = [Paragraph(escape(profile.legal_name or "Business name not set"), bold)]
    for line in (
        profile.address,
        f"GSTIN: {profile.gstin}" if profile.gstin else "",
        f"PAN: {profile.pan}" if profile.pan else "",
    ):
        if line.strip():
            seller.append(_para(line, small))
    meta = [Paragraph(title, heading), Paragraph(escape(doc.number or "DRAFT"), bold)]
    if is_quote:
        assert isinstance(doc, Quote)
        meta.append(Paragraph(f"Valid until {_day(doc.valid_until)}", small))
    else:
        assert isinstance(doc, Invoice)
        meta.append(Paragraph(f"Date {_day(doc.issue_date)}   Due {_day(doc.due_date)}", small))
    header = Table([[seller, meta]], colWidths=[95 * mm, 79 * mm])
    header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    story += [header, Spacer(1, 6 * mm)]

    billed = [
        Paragraph("Prepared for" if is_quote else "Bill to", small),
        Paragraph(escape(client.company), bold),
    ]
    for line in (client.contact_name, client.address or "", f"GSTIN: {client.gstin}" if client.gstin else ""):
        if line.strip():
            billed.append(_para(line, body))
    story += [Table([[billed]], colWidths=[174 * mm]), Spacer(1, 5 * mm)]

    if is_quote:
        assert isinstance(doc, Quote)
        story.append(Paragraph(escape(doc.title), bold))
        if doc.intro:
            story += [Spacer(1, 2 * mm), _para(doc.intro, body)]
        story.append(Spacer(1, 4 * mm))

    rows: list[list] = [["#", "Description", "Qty", "Rate", "Amount"]]
    for index, item in enumerate(doc.items, start=1):
        rows.append(
            [
                str(index),
                _para(item["description"], body),
                str(item["quantity"]),
                rupees(int(item["unit_price_inr"]) * 100),
                rupees(line_total_paise(item)),
            ]
        )
    table = Table(rows, colWidths=[9 * mm, 91 * mm, 14 * mm, 28 * mm, 32 * mm], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _BAND),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, _RULE),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    story += [table, Spacer(1, 3 * mm)]

    summary = [["Subtotal", rupees(figures.subtotal_paise)]]
    if doc.gst_percent:
        summary.append([f"GST @ {doc.gst_percent}%", rupees(figures.gst_paise)])
    summary.append(["Total", rupees(figures.total_paise)])
    if not is_quote and paid:
        summary += [["Paid", rupees(-paid)], ["Balance due", rupees(max(figures.total_paise - paid, 0))]]
    total_row = 2 if doc.gst_percent else 1
    sums = Table(summary, colWidths=[40 * mm, 35 * mm], hAlign="RIGHT")
    sums.setStyle(
        TableStyle(
            [
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("FONTNAME", (0, total_row), (-1, total_row), "Helvetica-Bold"),
                ("LINEABOVE", (0, total_row), (-1, total_row), 0.6, _INK),
            ]
        )
    )
    story += [sums, Spacer(1, 6 * mm)]

    notes = doc.terms if is_quote and isinstance(doc, Quote) else getattr(doc, "notes", None)
    if notes:
        story += [
            Paragraph("Notes and terms" if is_quote else "Notes", bold),
            _para(notes, small),
            Spacer(1, 3 * mm),
        ]
    if not is_quote and profile.payment_instructions.strip():
        story += [Paragraph("How to pay", bold), _para(profile.payment_instructions, small)]
    if is_quote:
        story += [
            Spacer(1, 3 * mm),
            _para("Prices exclude third-party licences and usage fees unless stated.", small),
        ]

    page.build(story)
    return out.getvalue()
