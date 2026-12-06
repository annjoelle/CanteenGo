from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.config import get_settings


class PickupSlotOut(BaseModel):
    id: int
    starts_at: datetime
    label: str  # e.g. "11:45 AM", Asia/Manila
    capacity: int
    remaining: int
    available: bool


class CheckoutLine(BaseModel):
    menu_item_id: int
    quantity: int = Field(ge=1)
    unit_price: Decimal = Field(gt=0, max_digits=10, decimal_places=2, description="Price the customer last saw")

    @field_validator("quantity")
    @classmethod
    def _max_qty(cls, v: int) -> int:
        limit = get_settings().max_item_quantity
        if v > limit:
            raise ValueError(f"You can order at most {limit} of one item.")
        return v


class CheckoutRequest(BaseModel):
    stall_id: int
    slot_id: int
    items: list[CheckoutLine] = Field(min_length=1, max_length=30)
    submission_key: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")

    @field_validator("items")
    @classmethod
    def _unique_items(cls, v: list[CheckoutLine]) -> list[CheckoutLine]:
        if len({line.menu_item_id for line in v}) != len(v):
            raise ValueError("Each item can appear only once.")
        return v


class OrderLineOut(BaseModel):
    menu_item_id: int | None
    item_name: str
    unit_price: Decimal
    quantity: int
    line_total: Decimal


class StatusEventOut(BaseModel):
    from_status: str | None
    to_status: str
    reason: str | None
    at: datetime


class OrderStallOut(BaseModel):
    id: int
    slug: str
    name: str
    counter_label: str
    landmark: str


class OrderSummaryOut(BaseModel):
    id: int
    reference: str
    status: str
    stall: OrderStallOut
    pickup_at: datetime
    pickup_label: str
    total: Decimal
    item_count: int
    cancel_reason: str | None
    created_at: datetime


class OrderDetailOut(OrderSummaryOut):
    lines: list[OrderLineOut]
    events: list[StatusEventOut]
    # Owner-only, and only while the order can still be collected.
    pickup_token: str | None = None
    pickup_code: str | None = None
    replayed: bool = False  # true when a retried checkout returned the existing order


class CancelRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=300)
