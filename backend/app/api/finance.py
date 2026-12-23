from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from app.api.dependencies import DB, CurrentUser
from app.api.organizations import Paging, WorkspaceScope
from app.core.errors import AppError
from app.db.transactions import persist
from app.schemas.finance import (
    AdjustmentInput,
    FinanceFilters,
    PaymentCorrection,
    PaymentInput,
    TariffInput,
    VoidInput,
)
from app.services.access import authorize_workspace
from app.services.billing import BillingService
from app.services.finance_report import report_content
from app.services.insights import InsightsService

insights_router = APIRouter(tags=["analytics"])

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["finance"])


def billing_service(workspace_id: UUID, db: DB, user: CurrentUser):
    return BillingService(db, authorize_workspace(db, user, workspace_id, lock=True))


Billing = Annotated[BillingService, Depends(billing_service)]
Filters = Annotated[FinanceFilters, Query()]


def month_period(year: int, month: int) -> date:
    if not 2 <= year <= 9998 or not 1 <= month <= 12:
        raise AppError(422, "period_invalid")
    return date(year, month, 1)


def finance_json(data, status_code=200):
    return JSONResponse(
        jsonable_encoder(data, custom_encoder={Decimal: str}), status_code=status_code
    )


@router.get("/formats/{format_id}/tariffs")
def tariffs(format_id: UUID, db: DB, scope: WorkspaceScope):
    return finance_json(BillingService(db, scope).tariffs(format_id))


@router.post("/formats/{format_id}/tariffs", status_code=201)
def create_tariff(format_id: UUID, data: TariffInput, service: Billing):
    return finance_json(service.save_tariff(format_id, data), status_code=201)


@router.put("/formats/{format_id}/tariffs/{tariff_id}")
def update_tariff(
    format_id: UUID, tariff_id: UUID, data: TariffInput, service: Billing
):
    return finance_json(service.save_tariff(format_id, data, tariff_id))


@router.delete("/formats/{format_id}/tariffs/{tariff_id}", status_code=204)
def delete_tariff(format_id: UUID, tariff_id: UUID, service: Billing):
    service.delete_tariff(format_id, tariff_id)


@router.get("/payments")
def directory(service: Billing, page: Paging, filters: Filters, yearly: bool = False):
    result = service.directory(filters, page, yearly)
    persist(service.db)
    return finance_json(result)


@router.get("/payments/export/{kind}")
def export(
    kind: Literal["csv", "xlsx"],
    service: Billing,
    filters: Filters,
    locale: Literal["uk", "en"] = "uk",
):
    month = month_period(filters.year, filters.month)
    rows = service.rows([month], filters)
    persist(service.db)
    filename = f"sova-payments-{month:%Y-%m}.{kind}"
    content, mime = report_content(
        service.workspace.name, month.isoformat()[:7], rows, locale, kind
    )
    return Response(
        content,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


STUDENT_MONTH = "/students/{student_id}/payments/{year}/{month}"


@router.get(STUDENT_MONTH)
def student_month(student_id: UUID, year: int, month: int, service: Billing):
    result = service.view(
        service.student_month(student_id, month_period(year, month)), detail=True
    )
    persist(service.db)
    return finance_json(result)


@router.post(STUDENT_MONTH, status_code=201)
def add_payment(
    student_id: UUID, year: int, month: int, data: PaymentInput, service: Billing
):
    payment_id = service.payment(student_id, month_period(year, month), data)
    persist(service.db)
    return {"id": payment_id}


@router.put(STUDENT_MONTH + "/{payment_id}")
def correct_payment(
    student_id: UUID,
    year: int,
    month: int,
    payment_id: UUID,
    data: PaymentCorrection,
    service: Billing,
):
    result = service.payment(student_id, month_period(year, month), data, payment_id)
    persist(service.db)
    return {"id": result}


@router.post(STUDENT_MONTH + "/{payment_id}/void", status_code=204)
def void_payment(
    student_id: UUID,
    year: int,
    month: int,
    payment_id: UUID,
    data: VoidInput,
    service: Billing,
):
    service.void_payment(payment_id, student_id, month_period(year, month), data)
    persist(service.db)


@router.post(STUDENT_MONTH + "/adjustments", status_code=201)
def adjust(
    student_id: UUID, year: int, month: int, data: AdjustmentInput, service: Billing
):
    result = service.adjust(student_id, month_period(year, month), data)
    persist(service.db)
    return {"id": result}


@insights_router.get("/insights")
def insights(
    db: DB, user: CurrentUser, filters: Filters, workspace_id: UUID | None = None
):
    return finance_json(InsightsService(db, user).year(workspace_id, filters))
