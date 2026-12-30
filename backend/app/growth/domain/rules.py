"""Pure rules: India time and schedules, lead scoring, email wording, reply reading and the pipeline."""

import re
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
SEGMENTS = ("firm", "shop", "services")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
FREE_MAIL = {
    "gmail.com",
    "yahoo.com",
    "yahoo.in",
    "yahoo.co.in",
    "outlook.com",
    "hotmail.com",
    "rediffmail.com",
}


def ist(moment: datetime) -> datetime:
    return moment.astimezone(IST)


def clock_time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def start_of_day(moment: datetime) -> datetime:
    return ist(moment).replace(hour=0, minute=0, second=0, microsecond=0)


def add_business_days(start: date, days: int) -> date:
    current = start
    while days > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:
            days -= 1
    return current


# ------------------------------------------------------------------ schedules


def due_slot(schedule: dict, now: datetime, business: tuple[str, str]) -> str | None:
    """The name of the schedule slot that is due now, or None. One task is created per name."""
    local = ist(now)
    if local.weekday() not in schedule.get("days", [0, 1, 2, 3, 4]):
        return None
    if schedule.get("type") == "interval":
        if schedule.get("business_hours") and not clock_time(business[0]) <= local.time() < clock_time(
            business[1]
        ):
            return None
        every = max(5, int(schedule.get("every_minutes", 30)))
        slot = (local.hour * 60 + local.minute) // every
        return f"{local.date().isoformat()}#{slot}"
    if local.time() < clock_time(schedule.get("time", "09:00")):
        return None
    return local.date().isoformat()


def next_run(schedule: dict, now: datetime, business: tuple[str, str]) -> datetime | None:
    local = ist(now)
    days = schedule.get("days", [0, 1, 2, 3, 4])
    if not days:
        return None
    for offset in range(8):
        day = local.date() + timedelta(days=offset)
        if day.weekday() not in days:
            continue
        if schedule.get("type") == "interval":
            every = max(5, int(schedule.get("every_minutes", 30)))
            first = clock_time(business[0]) if schedule.get("business_hours") else time(0, 0)
            last = clock_time(business[1]) if schedule.get("business_hours") else time(23, 59)
            candidate = datetime.combine(day, first, IST)
            if candidate <= local:
                minutes = (local.hour * 60 + local.minute) // every * every + every
                candidate = local.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
                    minutes=minutes
                )
            if candidate.date() == day and candidate.time() < last:
                return candidate
            continue
        candidate = datetime.combine(day, clock_time(schedule.get("time", "09:00")), IST)
        if candidate > local:
            return candidate
    return None


# ------------------------------------------------------------------ lead scoring

_FIT = {
    "firm": (35, "Accounting or bookkeeping firm: the multi-client view fits them"),
    "services": (25, "Business that could use dashboards or automation"),
    "shop": (20, "Shop: fits GST billing and udhaar tracking"),
}
_PAIN = {
    "manual": "Manual work mentioned",
    "excel": "Works in Excel",
    "mis": "Needs MIS reporting",
    "report": "Reporting work mentioned",
    "reconcil": "Reconciliation work",
    "bookkeep": "Bookkeeping work",
    "invoice": "Invoice handling",
    "gst": "GST work",
    "payroll": "Payroll work",
    "outsourc": "Outsourced finance work",
}


def domain_of(email: str) -> str:
    return email.rsplit("@", 1)[-1].lower()


def score_lead(
    *, segment: str, email: str, website_domain: str | None, text: str, contact_name: str, location: str
) -> tuple[int, list[str], list[str]]:
    """Returns (score 0-100, reasons, pain points). Only what is actually known earns points."""
    fit, reason = _FIT.get(segment, (10, "Unknown kind of business"))
    reasons = [f"+{fit} {reason}"]
    score = fit
    domain = domain_of(email)
    if website_domain and domain.removeprefix("www.") == website_domain.removeprefix("www."):
        score += 20
        reasons.append("+20 Business email on their own domain")
    elif domain not in FREE_MAIL:
        score += 15
        reasons.append("+15 Business email domain")
    else:
        score += 8
        reasons.append("+8 Free email address")
    lowered = text.lower()
    pains = [label for word, label in _PAIN.items() if re.search(rf"\b{word}", lowered)]
    if pains:
        points = min(25, 10 * len(pains))
        score += points
        reasons.append(f"+{points} Signs of need: {', '.join(pains[:3])}")
    if website_domain:
        score += 10
        reasons.append("+10 Has a website")
    if location:
        score += 5
        reasons.append("+5 Location known")
    if contact_name:
        score += 5
        reasons.append("+5 A named contact")
    return min(score, 100), reasons, pains


# ------------------------------------------------------------------ email wording

_SIGN = "\n\n{sender}\nFinverlo · www.finverlo.com"

DEFAULT_TEMPLATES: list[dict] = [
    {
        "segment": "firm",
        "step": 0,
        "name": "Accounting firms",
        "subject": "Free beta: all your clients' books in one place",
        "body": "Hello {name},\n\n{opening}Finverlo is a bookkeeping and reporting tool for firms "
        "that look after "
        "several clients.\n\n- Each client's books kept separate, with roles for your staff\n"
        "- Every client's revenue, expenses and profit in one view\n"
        "- Import clients' spreadsheets and scan supplier bills\n- Works in rupees\n\n"
        "It is free during the private beta, and we set it up with you.\n\n"
        "Join the beta: https://www.finverlo.com/beta" + _SIGN,
    },
    {
        "segment": "shop",
        "step": 0,
        "name": "Shops",
        "subject": "Free beta: GST bills, udhaar and the day's hisaab",
        "body": "Hello {name},\n\n{opening}Finverlo helps shops keep the day's work in one place.\n\n"
        "- Make GST bills\n- Track udhaar\n- See the day's hisaab\n\n"
        "It is free during the private beta, and we set it up with you.\n\n"
        "Join the beta: https://www.finverlo.com/beta" + _SIGN,
    },
    {
        "segment": "services",
        "step": 0,
        "name": "Automation services",
        "subject": "Your reports, ready without the manual work",
        "body": "Hello {name},\n\n{opening}Finverlo builds Power BI dashboards and business automation.\n\n"
        "- Dashboards: sales, money owed, stock and expenses on one screen\n"
        "- Daily reports that reach you by email\n"
        "- Invoice entry, approvals and payment reminders without the retyping\n\n"
        "See a sample dashboard (made-up figures): https://www.finverlo.com/demos/power-bi\n\n"
        "Interested? Just reply to this email." + _SIGN,
    },
]
for _segment in SEGMENTS:
    DEFAULT_TEMPLATES.append(
        {
            "segment": _segment,
            "step": 1,
            "name": "First follow-up",
            "subject": "Re: {subject}",
            "body": "Hello {name},\n\nI wrote a few days ago about Finverlo. If it is useful, just "
            "reply and I will "
            "take it from there." + _SIGN,
        }
    )
    DEFAULT_TEMPLATES.append(
        {
            "segment": _segment,
            "step": 2,
            "name": "Last follow-up",
            "subject": "Re: {subject}",
            "body": "Hello {name},\n\nThis is my last note about Finverlo. If the timing is wrong, "
            "that is fine; "
            "reply whenever it suits you." + _SIGN,
        }
    )


def compose(template: str, *, name: str, sender: str, opening: str = "", subject: str = "") -> str:
    """Plain replacement, so other braces in the owner's wording are left alone."""
    text = template.replace("{opening}", f"{opening}\n\n" if opening else "")
    return text.replace("{name}", name or "team").replace("{sender}", sender).replace("{subject}", subject)


def with_opt_out(body: str, url: str) -> str:
    return f'{body}\n\nNot interested? Reply "no thanks", or stop these emails here: {url}'


def clean_line(text: str | None) -> str:
    """An AI-written sentence is used only if it is short, plain and claims no numbers or links."""
    line = (text or "").strip().strip('"').strip()
    if not 15 <= len(line) <= 200 or line.upper().startswith("NONE"):
        return ""
    if "\n" in line or re.search(r"https?:|www\.|@|\d|₹|[{}\[\]<>]", line):
        return ""
    return line


def money_amounts(text: str) -> set[int]:
    """Rupee figures written in a text, to check an AI draft quotes only approved prices."""
    found = re.findall(r"(?:₹|\bRs\.?|\bINR)\s*([\d,]+)", text)
    return {int(f.replace(",", "")) for f in found if f.replace(",", "")}


# ------------------------------------------------------------------ replies

CATEGORIES = ("interested", "not_interested", "follow_up_later", "out_of_office", "opt_out", "manual_review")
_OPT_OUT = re.compile(
    r"\b(no thanks|unsubscribe|remove me|stop (emailing|mailing|sending)|do not (email|contact))\b", re.I
)
_OOO = re.compile(r"\b(out of (the )?office|automatic reply|auto[- ]?reply|on leave|currently away)\b", re.I)
_NO = re.compile(r"\b(not interested|no requirement|not required|no need|we already (use|have))\b", re.I)
_LATER = re.compile(
    r"\b((next|after a) (week|month|quarter|year)|later|after (march|april|diwali|audit)|busy right now)\b",
    re.I,
)
_YES = re.compile(
    r"\b(interested|tell me more|send (me )?(the )?(details|pricing|quote)|demo|call me|"
    r"let'?s (talk|connect)|how much)\b",
    re.I,
)


def own_words(body: str) -> str:
    """The part of a reply the person typed. Our quoted email mentions "no thanks" itself."""
    head = re.split(r"\n\s*(?:On [\s\S]{0,200}?wrote:|-----\s*Original|From: |Not interested\? Reply)", body)[
        0
    ]
    return "\n".join(line for line in head.splitlines() if not line.strip().startswith(">")).strip()


def classify_reply(text: str) -> str:
    """Keyword reading. Opt-outs and auto-replies are decided here and never left to AI."""
    words = own_words(text)
    if _OOO.search(words):
        return "out_of_office"
    if _OPT_OUT.search(words):
        return "opt_out"
    if _NO.search(words):
        return "not_interested"
    if _LATER.search(words):
        return "follow_up_later"
    if _YES.search(words):
        return "interested"
    return "manual_review"


# ------------------------------------------------------------------ pipeline

STAGES = [
    "new_lead",
    "contacted",
    "replied",
    "qualified",
    "demo_scheduled",
    "demo_completed",
    "proposal_sent",
    "negotiation",
    "closed_won",
    "closed_lost",
]
CLOSED = ("closed_won", "closed_lost")
NEXT_ACTION = {
    "new_lead": "Send the first email",
    "contacted": "Wait for a reply or the follow-up",
    "replied": "Answer their questions and ask about need and timeline",
    "qualified": "Offer a demonstration",
    "demo_scheduled": "Prepare the demonstration agenda",
    "demo_completed": "Send a proposal",
    "proposal_sent": "Follow up on the proposal",
    "negotiation": "Agree scope and price",
    "closed_won": "Start onboarding",
    "closed_lost": "",
}
