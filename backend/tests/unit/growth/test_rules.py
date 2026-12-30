from datetime import date, datetime, timezone

from app.growth.domain.rules import (
    add_business_days,
    classify_reply,
    clean_line,
    due_slot,
    money_amounts,
    next_run,
    score_lead,
)
from app.growth.leads import parse_lines, parse_xlsx

# 04:30 UTC on Monday 4 January 2027 is 10:00 in India
MONDAY_10AM = datetime(2027, 1, 4, 4, 30, tzinfo=timezone.utc)
HOURS = ("09:00", "18:00")


def test_a_daily_schedule_is_due_once_a_day_after_its_time_in_india() -> None:
    daily = {"type": "daily", "time": "07:00", "days": [0, 1, 2, 3, 4]}
    assert due_slot(daily, MONDAY_10AM, HOURS) == "2027-01-04"
    assert due_slot(daily, datetime(2027, 1, 4, 1, 0, tzinfo=timezone.utc), HOURS) is None  # 06:30 IST
    assert due_slot(daily, datetime(2027, 1, 3, 4, 30, tzinfo=timezone.utc), HOURS) is None  # Sunday
    upcoming = next_run(daily, MONDAY_10AM, HOURS)
    assert upcoming is not None and (upcoming.date(), upcoming.hour) == (date(2027, 1, 5), 7)


def test_an_interval_schedule_keeps_to_business_hours() -> None:
    every_30 = {"type": "interval", "every_minutes": 30, "days": [0], "business_hours": True}
    assert due_slot(every_30, MONDAY_10AM, HOURS) == "2027-01-04#20"
    assert due_slot(every_30, datetime(2027, 1, 4, 14, 0, tzinfo=timezone.utc), HOURS) is None  # 19:30 IST
    upcoming = next_run(every_30, MONDAY_10AM, HOURS)
    assert upcoming is not None and (upcoming.hour, upcoming.minute) == (10, 30)


def test_business_days_skip_weekends() -> None:
    assert add_business_days(date(2027, 1, 1), 3) == date(2027, 1, 6)  # Friday plus three is Wednesday


def test_a_score_explains_itself_and_counts_only_what_is_known() -> None:
    score, reasons, pains = score_lead(
        segment="firm",
        email="info@nova.example",
        website_domain="nova.example",
        text="Bookkeeping and GST work",
        contact_name="",
        location="Bhopal",
    )
    assert score == 35 + 20 + 20 + 10 + 5
    assert pains == ["Bookkeeping work", "GST work"] and len(reasons) == 5
    bare, _, _ = score_lead(
        segment="shop", email="x@gmail.com", website_domain=None, text="", contact_name="", location=""
    )
    assert bare == 28


def test_replies_are_read_and_the_quoted_email_is_ignored() -> None:
    quoted = 'Yes, tell me more.\n\nOn Mon, 4 Jan, Finverlo wrote:\n> Reply "no thanks" to stop'
    assert classify_reply(quoted) == "interested"
    assert classify_reply("No thanks") == "opt_out"
    assert classify_reply("We are not interested at present") == "not_interested"
    assert classify_reply("Automatic reply: I am out of office") == "out_of_office"
    assert classify_reply("Please write next quarter") == "follow_up_later"
    assert classify_reply("Who gave you this address?") == "manual_review"


def test_ai_text_with_numbers_or_links_is_not_used() -> None:
    assert clean_line("Your bookkeeping services for local traders caught my eye.")
    assert clean_line("We cut costs by 40% for firms like yours.") == ""
    assert clean_line("See www.example.com for more about this.") == ""
    assert money_amounts("from ₹15,000 or Rs. 9000") == {15000, 9000}


def test_import_reads_csv_headers_and_pasted_lines() -> None:
    leads, ignored = parse_lines(
        "Company,Email,City\nNova Tools,info@nova.example,Pune\nNo Mail,,Pune", "services"
    )
    assert [(x.company, x.email, x.location) for x in leads] == [("Nova Tools", "info@nova.example", "Pune")]
    assert ignored == 1
    leads, ignored = parse_lines("firm | Rao & Co | rao@nova.example | Bhopal CA\njunk line", "services")
    assert (leads[0].segment, leads[0].company, leads[0].context, ignored) == (
        "firm",
        "Rao & Co",
        "Bhopal CA",
        1,
    )


def test_import_reads_an_excel_file() -> None:
    import io
    import zipfile

    sheet = (
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
        '<row r="1"><c r="A1" t="inlineStr"><is><t>Email</t></is></c>'
        '<c r="C1" t="inlineStr"><is><t>Company</t></is></c></row>'
        '<row r="2"><c r="A2" t="inlineStr"><is><t>info@nova.example</t></is></c>'
        '<c r="C2" t="inlineStr"><is><t>Nova Tools</t></is></c></row></sheetData></worksheet>'
    )
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as book:
        book.writestr("xl/worksheets/sheet1.xml", sheet)
    leads, ignored = parse_xlsx(data.getvalue(), "firm")
    assert [(x.email, x.company, x.segment) for x in leads] == [("info@nova.example", "Nova Tools", "firm")]
    assert ignored == 0
