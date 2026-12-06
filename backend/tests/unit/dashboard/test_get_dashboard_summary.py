import uuid
from datetime import date
from decimal import Decimal

from app.dashboard.application.queries.get_dashboard_summary import (
    GetDashboardSummaryQuery,
    GetDashboardSummaryUseCase,
)
from app.expenses.application.commands.create_expense import CreateExpenseCommand, CreateExpenseUseCase
from app.expenses.domain.value_objects import PaymentMethod
from app.sales.application.commands.create_sale import (
    CreateSaleCommand,
    CreateSaleLineItemInput,
    CreateSaleUseCase,
)
from app.sales.application.commands.record_payment import RecordSalePaymentCommand, RecordSalePaymentUseCase
from app.sales.application.commands.void_sale import VoidSaleCommand, VoidSaleUseCase
from tests.fakes.fake_unit_of_work import FakeUnitOfWork


def make_sale_command(business_id: uuid.UUID, **overrides) -> CreateSaleCommand:
    defaults = dict(
        business_id=business_id,
        invoice_number="INV-001",
        invoice_date=date(2026, 1, 15),
        line_items=[
            CreateSaleLineItemInput(
                line_number=1, description="Widget", quantity=Decimal("1"), unit_price=Decimal("100")
            )
        ],
    )
    defaults.update(overrides)
    return CreateSaleCommand(**defaults)


def make_expense_command(business_id: uuid.UUID, **overrides) -> CreateExpenseCommand:
    defaults = dict(
        business_id=business_id,
        expense_date=date(2026, 1, 15),
        category="Rent",
        description="Office rent",
        amount=Decimal("30"),
        payment_method=PaymentMethod.BANK_TRANSFER,
    )
    defaults.update(overrides)
    return CreateExpenseCommand(**defaults)


async def test_empty_business_returns_all_zeros() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()

    summary = await GetDashboardSummaryUseCase(uow).execute(GetDashboardSummaryQuery(business_id=business_id))

    assert summary.total_revenue == Decimal("0")
    assert summary.total_expenses == Decimal("0")
    assert summary.net_profit == Decimal("0")
    assert summary.outstanding_receivables == Decimal("0")


async def test_computes_revenue_expenses_and_net_profit() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    await CreateSaleUseCase(uow).execute(make_sale_command(business_id))
    await CreateExpenseUseCase(uow).execute(make_expense_command(business_id))

    summary = await GetDashboardSummaryUseCase(uow).execute(GetDashboardSummaryQuery(business_id=business_id))

    assert summary.total_revenue == Decimal("100.00")
    assert summary.total_expenses == Decimal("30.00")
    assert summary.net_profit == Decimal("70.00")


async def test_records_outside_date_range_are_excluded() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    await CreateSaleUseCase(uow).execute(make_sale_command(business_id, invoice_date=date(2025, 6, 1)))
    await CreateExpenseUseCase(uow).execute(make_expense_command(business_id, expense_date=date(2025, 6, 1)))

    summary = await GetDashboardSummaryUseCase(uow).execute(
        GetDashboardSummaryQuery(
            business_id=business_id, start_date=date(2026, 1, 1), end_date=date(2026, 1, 31)
        )
    )

    assert summary.total_revenue == Decimal("0")
    assert summary.total_expenses == Decimal("0")


async def test_voided_sales_and_expenses_are_excluded() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    sale = await CreateSaleUseCase(uow).execute(make_sale_command(business_id))
    await VoidSaleUseCase(uow).execute(VoidSaleCommand(business_id=business_id, sale_id=sale.id))

    summary = await GetDashboardSummaryUseCase(uow).execute(GetDashboardSummaryQuery(business_id=business_id))

    assert summary.total_revenue == Decimal("0")
    assert summary.outstanding_receivables == Decimal("0")


async def test_outstanding_receivables_is_not_period_scoped() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    await CreateSaleUseCase(uow).execute(make_sale_command(business_id, invoice_date=date(2025, 1, 1)))

    summary = await GetDashboardSummaryUseCase(uow).execute(
        GetDashboardSummaryQuery(
            business_id=business_id, start_date=date(2026, 1, 1), end_date=date(2026, 1, 31)
        )
    )

    assert summary.total_revenue == Decimal("0")
    assert summary.outstanding_receivables == Decimal("100.00")


async def test_fully_paid_sales_excluded_from_outstanding_receivables() -> None:
    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    sale = await CreateSaleUseCase(uow).execute(make_sale_command(business_id))
    await RecordSalePaymentUseCase(uow).execute(
        RecordSalePaymentCommand(business_id=business_id, sale_id=sale.id, amount=Decimal("100"))
    )

    summary = await GetDashboardSummaryUseCase(uow).execute(GetDashboardSummaryQuery(business_id=business_id))

    assert summary.outstanding_receivables == Decimal("0")
    assert summary.total_revenue == Decimal("100.00")


async def test_purchases_show_in_the_summary_without_touching_net_profit() -> None:
    from app.purchases.application.commands.create_purchase import (
        CreatePurchaseCommand,
        CreatePurchaseLineItemInput,
        CreatePurchaseUseCase,
    )
    from app.purchases.application.commands.void_purchase import VoidPurchaseCommand, VoidPurchaseUseCase

    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    await CreateSaleUseCase(uow).execute(make_sale_command(business_id))  # revenue 100
    await CreateExpenseUseCase(uow).execute(make_expense_command(business_id))  # expense 30

    def purchase(number: str, day: date, cost: str, tax: str | None = None) -> CreatePurchaseCommand:
        return CreatePurchaseCommand(
            business_id=business_id,
            purchase_number=number,
            vendor_id=None,
            vendor_name="Supplier",
            purchase_date=day,
            line_items=[
                CreatePurchaseLineItemInput(
                    line_number=1, description="Flour", quantity=Decimal("2"), unit_cost=Decimal(cost)
                )
            ],
            tax=Decimal(tax) if tax else None,
        )

    use_case = CreatePurchaseUseCase(uow)
    await use_case.execute(purchase("P-1", date(2026, 1, 10), "50", "5"))  # 105, in January
    await use_case.execute(purchase("P-2", date(2026, 2, 10), "20"))  # 40, in February
    voided = await use_case.execute(purchase("P-3", date(2026, 1, 20), "500"))
    await VoidPurchaseUseCase(uow).execute(
        VoidPurchaseCommand(business_id=business_id, purchase_id=voided.id)
    )

    january = await GetDashboardSummaryUseCase(uow).execute(
        GetDashboardSummaryQuery(
            business_id=business_id, start_date=date(2026, 1, 1), end_date=date(2026, 1, 31)
        )
    )
    everything = await GetDashboardSummaryUseCase(uow).execute(
        GetDashboardSummaryQuery(business_id=business_id)
    )

    assert january.total_purchases == Decimal("105.00")  # only January's, and not the voided one
    assert everything.total_purchases == Decimal("145.00")
    assert everything.outstanding_payables == Decimal(
        "145.00"
    )  # nothing paid yet; a point in time, not a period
    assert january.outstanding_payables == Decimal("145.00")
    assert everything.net_profit == Decimal(
        "70.00"
    )  # revenue 100 minus expenses 30: purchases are not subtracted


async def test_revenue_is_counted_before_tax_and_the_tax_is_reported_separately() -> None:
    from app.dashboard.application.queries.get_dashboard_trend import (
        GetDashboardTrendQuery,
        GetDashboardTrendUseCase,
    )

    uow = FakeUnitOfWork()
    business_id = uuid.uuid4()
    # 100 sold, 10 off, 18% tax on the 90 left = 16.20: the customer pays 106.20, the shop earned 90
    await CreateSaleUseCase(uow).execute(
        make_sale_command(business_id, discount=Decimal("10"), tax=Decimal("16.20"))
    )

    summary = await GetDashboardSummaryUseCase(uow).execute(GetDashboardSummaryQuery(business_id=business_id))
    trend = await GetDashboardTrendUseCase(uow).execute(
        GetDashboardTrendQuery(
            business_id=business_id,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
            granularity="month",
        )
    )

    assert summary.total_revenue == Decimal("90.00")
    assert summary.gst_collected == Decimal("16.20")
    assert summary.net_profit == Decimal("90.00")
    assert summary.outstanding_receivables == Decimal("106.20")  # the customer still owes the tax too
    assert sum(p.revenue for p in trend.points) == Decimal("90.00")
