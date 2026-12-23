from datetime import date
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.account import InputModel
from app.schemas.learning import BillingMode

Money = Annotated[Decimal, Field(max_digits=12, decimal_places=2)]
PositiveMoney = Annotated[Money, Field(gt=0)]
Reason = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
]
Status = Literal[
    "NOT_REQUIRED",
    "UNPAID",
    "PARTIAL",
    "PAID",
    "ADVANCE",
    "NO_CHARGES",
    "MISSING_TARIFF",
]


class TariffInput(InputModel):
    rate: PositiveMoney
    billing_mode: BillingMode
    effective_from: date

    @model_validator(mode="after")
    def monthly_boundary(self):
        if self.billing_mode == "MONTHLY" and self.effective_from.day != 1:
            raise ValueError("Monthly tariffs begin on the first day of a month")
        return self


class PaymentInput(InputModel):
    request_id: UUID
    amount: PositiveMoney
    paid_on: date
    comment: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=500)
    ] = ""


class PaymentCorrection(PaymentInput):
    reason: Reason


class VoidInput(InputModel):
    reason: Reason


class AdjustmentInput(VoidInput):
    request_id: UUID
    amount: Money


class FinanceFilters(BaseModel):
    year: Annotated[int, Field(ge=2, le=9998)]
    month: Annotated[int, Field(ge=1, le=12)] = 1
    q: Annotated[str, Field(max_length=200)] = ""
    status: Status | None = None
    teacher_id: UUID | None = None
    branch_id: UUID | None = None
    format_id: UUID | None = None
    unit_id: UUID | None = None
