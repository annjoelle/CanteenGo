from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.orders.schemas import OrderLineOut, OrderSummaryOut


class StaffOrderOut(OrderSummaryOut):
    """Queue card. Never carries the pickup token, code or any customer ID number."""

    customer_name: str
    lines: list[OrderLineOut]


class StatusChange(BaseModel):
    expected_status: Literal["placed", "preparing", "ready"]
    status: Literal["preparing", "ready", "cancelled"]
    reason: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def _reason_for_cancel(self):
        if self.status == "cancelled" and not (self.reason or "").strip():
            raise ValueError("Give a reason the customer will see.")
        return self


class PickupScan(BaseModel):
    token: str | None = Field(default=None, max_length=200)
    code: str | None = Field(default=None, max_length=12)

    @model_validator(mode="after")
    def _one(self):
        if bool(self.token) == bool(self.code):
            raise ValueError("Scan a QR code or type a pickup code.")
        return self


class PickupScanResult(BaseModel):
    result: Literal["collected", "not_ready"]
    message: str
    order: StaffOrderOut
