import hmac
import uuid
from dataclasses import asdict
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from app.api.rate_limit import limiter
from app.bootstrap.container import get_clock, get_email_sender, get_uow
from app.bootstrap.unit_of_work import AppUnitOfWork
from app.config.settings import get_settings
from app.dashboard.api.internal_routes import get_cron_secret
from app.identity.api.dependencies import require_platform_admin
from app.identity.domain.entities import User
from app.services_crm.application.ports import ILeadStore, IOfferingStore, Lead
from app.services_crm.application.use_cases import (
    SubmitLeadCommand,
    SubmitLeadUseCase,
    UpdateLeadCommand,
    build_overview,
    send_follow_up_reminder,
    update_lead,
)
from app.services_crm.domain.pipeline import ALLOWED_MOVES, LeadStatus, temperature
from app.services_crm.infrastructure.store_impl import SqlAlchemyLeadStore, SqlAlchemyOfferingStore
from app.shared.application.ports import IClock, IEmailSender

# Public and unauthenticated. The server may see the host's proxy rather than the visitor, in which case this
# is a limit across all visitors, so it is not set as tight as one person would need.
_LEAD_RATE_LIMIT = "20/hour"
_MAX_LEADS = 5000

public_router = APIRouter(tags=["services"])
admin_router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_platform_admin)])
internal_router = APIRouter(prefix="/internal", tags=["internal"], include_in_schema=False)


async def get_lead_store(uow: AppUnitOfWork = Depends(get_uow)) -> ILeadStore:
    return SqlAlchemyLeadStore(uow.session)


async def get_offering_store(uow: AppUnitOfWork = Depends(get_uow)) -> IOfferingStore:
    return SqlAlchemyOfferingStore(uow.session)


class OfferingResponse(BaseModel):
    slug: str
    name: str
    starting_price_inr: int
    timeline: str
    is_published: bool


class UpdateOfferingBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    starting_price_inr: int = Field(ge=0, le=100_000_000)
    timeline: str = Field(min_length=1, max_length=60)
    is_published: bool


ShortSlug = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,60}$")]


class SubmitLeadBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30, pattern=r"^[0-9+()\- ]*$")
    industry: Literal[
        "accounting",
        "recruitment",
        "real_estate",
        "ecommerce",
        "sme",
        "manufacturing",
        "education",
        "it_consulting",
        "other",
    ]
    company_size: Literal["1-5", "6-20", "21-50", "51-200", "200+"] | None = None
    challenges: str | None = Field(default=None, max_length=3000)
    existing_tools: str | None = Field(default=None, max_length=500)
    services: list[ShortSlug] = Field(default_factory=list, max_length=8)
    budget: Literal["under_25k", "25k_50k", "50k_1l", "1l_5l", "over_5l", "not_sure"] | None = None
    timeline: Literal["asap", "1_3_months", "3_6_months", "exploring"] | None = None
    preferred_date: date | None = None
    preferred_slot: Literal["morning", "afternoon", "evening"] | None = None
    source: str | None = Field(default=None, max_length=60, pattern=r"^[A-Za-z0-9_.\-]*$")
    consent: bool
    website: str | None = Field(default=None, max_length=500)  # honeypot


class ReceivedResponse(BaseModel):
    received: bool = True


class LeadResponse(BaseModel):
    id: uuid.UUID
    name: str
    company: str
    email: str
    phone: str | None
    industry: str
    company_size: str | None
    challenges: str | None
    existing_tools: str | None
    services: list[str]
    budget: str | None
    timeline: str | None
    preferred_date: date | None
    preferred_slot: str | None
    source: str | None
    status: str
    score: int
    score_reasons: list[str]
    temperature: str
    next_statuses: list[str]
    notes: str | None
    follow_up_on: date | None
    estimated_value_inr: int | None
    won_at: datetime | None
    created_at: datetime | None

    @classmethod
    def from_lead(cls, lead: Lead) -> "LeadResponse":
        values = asdict(lead)
        values.pop("updated_at")
        return cls(
            **values,
            temperature=temperature(lead.score),
            next_statuses=sorted(s.value for s in ALLOWED_MOVES[LeadStatus(lead.status)]),
        )


class LeadEventResponse(BaseModel):
    detail: str
    created_at: datetime


class UpdateLeadBody(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    status: LeadStatus | None = None
    notes: str | None = Field(default=None, max_length=4000)
    follow_up_on: date | None = None
    clear_follow_up: bool = False
    estimated_value_inr: int | None = Field(default=None, ge=0, le=1_000_000_000)


class PipelineResponse(BaseModel):
    total_leads: int
    qualified_leads: int
    open_leads: int
    won_leads: int
    lost_leads: int
    conversion_rate: float | None
    follow_ups_due: int
    open_value_inr: int
    won_value_inr: int
    by_status: dict[str, int]
    by_source: dict[str, int]
    by_industry: dict[str, int]


@public_router.get("/services/offerings", response_model=list[OfferingResponse])
async def list_published_offerings(
    store: IOfferingStore = Depends(get_offering_store),
) -> list[OfferingResponse]:
    return [OfferingResponse(**_public(o)) for o in await store.list_all() if o.is_published]


def _public(offering: object) -> dict:
    values = asdict(offering)  # type: ignore[call-overload]
    values.pop("position")
    return values


@public_router.post("/leads", response_model=ReceivedResponse, status_code=201)
@limiter.limit(_LEAD_RATE_LIMIT)
async def submit_lead(
    request: Request,
    body: SubmitLeadBody,
    store: ILeadStore = Depends(get_lead_store),
    email_sender: IEmailSender = Depends(get_email_sender),
    clock: IClock = Depends(get_clock),
) -> ReceivedResponse:
    if body.website:
        return ReceivedResponse()  # honeypot: pretend success so a bot learns nothing
    if not body.consent:
        raise HTTPException(status_code=422, detail="Please agree to be contacted about your request.")
    settings = get_settings()
    use_case = SubmitLeadUseCase(
        store,
        email_sender,
        inbox_email=settings.contact_inbox_email,
        support_email=settings.support_email,
        now=clock.now(),
    )
    await use_case.execute(
        SubmitLeadCommand(
            name=body.name,
            company=body.company,
            email=str(body.email),
            industry=body.industry,
            phone=body.phone or None,
            company_size=body.company_size,
            challenges=body.challenges or None,
            existing_tools=body.existing_tools or None,
            services=tuple(dict.fromkeys(body.services)),
            budget=body.budget,
            timeline=body.timeline,
            preferred_date=body.preferred_date,
            preferred_slot=body.preferred_slot,
            source=body.source or None,
        )
    )
    return ReceivedResponse()


@admin_router.get("/leads", response_model=list[LeadResponse])
async def list_leads(
    limit: int = Query(default=500, ge=1, le=_MAX_LEADS), store: ILeadStore = Depends(get_lead_store)
) -> list[LeadResponse]:
    return [LeadResponse.from_lead(lead) for lead in await store.list_all(limit=limit)]


@admin_router.patch("/leads/{lead_id}", response_model=LeadResponse)
async def patch_lead(
    lead_id: uuid.UUID,
    body: UpdateLeadBody,
    admin: User = Depends(require_platform_admin),
    store: ILeadStore = Depends(get_lead_store),
    clock: IClock = Depends(get_clock),
) -> LeadResponse:
    lead = await update_lead(
        store,
        UpdateLeadCommand(
            lead_id=lead_id,
            actor_user_id=admin.id,
            status=body.status,
            notes=body.notes,
            follow_up_on=body.follow_up_on,
            clear_follow_up=body.clear_follow_up,
            estimated_value_inr=body.estimated_value_inr,
        ),
        now=clock.now(),
    )
    return LeadResponse.from_lead(lead)


@admin_router.get("/leads/{lead_id}/history", response_model=list[LeadEventResponse])
async def lead_history(
    lead_id: uuid.UUID, store: ILeadStore = Depends(get_lead_store)
) -> list[LeadEventResponse]:
    return [LeadEventResponse(detail=e.detail, created_at=e.created_at) for e in await store.events(lead_id)]


@admin_router.delete("/leads/{lead_id}", status_code=204)
async def delete_lead(lead_id: uuid.UUID, store: ILeadStore = Depends(get_lead_store)) -> Response:
    if not await store.delete(lead_id):
        raise HTTPException(status_code=404, detail="Lead not found")
    return Response(status_code=204)


@admin_router.get("/pipeline", response_model=PipelineResponse)
async def pipeline_overview(
    store: ILeadStore = Depends(get_lead_store), clock: IClock = Depends(get_clock)
) -> PipelineResponse:
    overview = build_overview(await store.list_all(limit=_MAX_LEADS), clock.now().date())
    return PipelineResponse(**asdict(overview))


@admin_router.get("/service-offerings", response_model=list[OfferingResponse])
async def list_all_offerings(store: IOfferingStore = Depends(get_offering_store)) -> list[OfferingResponse]:
    return [OfferingResponse(**_public(o)) for o in await store.list_all()]


@admin_router.put("/service-offerings/{slug}", response_model=OfferingResponse)
async def update_offering(
    slug: str, body: UpdateOfferingBody, store: IOfferingStore = Depends(get_offering_store)
) -> OfferingResponse:
    offering = await store.update(
        slug,
        starting_price_inr=body.starting_price_inr,
        timeline=body.timeline,
        is_published=body.is_published,
    )
    if offering is None:
        raise HTTPException(status_code=404, detail="Service not found")
    return OfferingResponse(**_public(offering))


@internal_router.post("/leads/remind")
async def remind_follow_ups(
    x_cron_secret: str | None = Header(default=None),
    cron_secret: str = Depends(get_cron_secret),
    store: ILeadStore = Depends(get_lead_store),
    email_sender: IEmailSender = Depends(get_email_sender),
    clock: IClock = Depends(get_clock),
) -> dict[str, int]:
    """Called once a day by the scheduled workflow. Not found until CRON_SECRET is set."""
    if not cron_secret:
        raise HTTPException(status_code=404)
    if not x_cron_secret or not hmac.compare_digest(x_cron_secret.encode(), cron_secret.encode()):
        raise HTTPException(status_code=403)
    settings = get_settings()
    listed = await send_follow_up_reminder(
        store,
        email_sender,
        inbox_email=settings.contact_inbox_email,
        today=clock.now().date(),
        admin_url=f"{settings.frontend_base_url.rstrip('/')}/admin/leads",
    )
    return {"listed": listed}
