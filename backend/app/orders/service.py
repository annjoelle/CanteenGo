"""Pickup slots, authoritative checkout, order views and status changes (PRD §9, decisions §3).

Locking rules
- Checkout takes a transaction-scoped advisory lock on (customer, submission key) so a retried
  submission waits for the first one and then sees its order.
- Checkout and cancellation lock the pickup slot row (FOR UPDATE) while counting/releasing
  capacity, so the last place cannot be booked twice.
- Every status change is a conditional UPDATE against the expected current status; if another
  action got there first, nothing changes and the caller gets the current state.
- Lock order is always slot row, then order row.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session, selectinload

from app import clock
from app.catalog.service import fmt_time
from app.config import get_settings
from app.errors import ApiError
from app.models import (
    FINAL_STATUSES,
    MenuItem,
    Order,
    OrderLine,
    OrderStatus,
    OrderStatusEvent,
    PickupSlot,
    Stall,
)
from app.orders.schemas import (
    CheckoutRequest,
    OrderDetailOut,
    OrderLineOut,
    OrderStallOut,
    OrderSummaryOut,
    PickupSlotOut,
    StatusEventOut,
)
from app.security import token_hash

ACTIVE_STATUSES = (OrderStatus.placed.value, OrderStatus.preparing.value, OrderStatus.ready.value)
FINAL = tuple(s.value for s in FINAL_STATUSES)

# Short pickup code alphabet: no 0/O, 1/I/L, to survive being read aloud or typed.
_CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_CODE_LENGTH = 4


# --- Helpers ---------------------------------------------------------------


def _local(dt: datetime) -> datetime:
    return dt.astimezone(get_settings().tz)


def slot_label(dt: datetime) -> str:
    return fmt_time(_local(dt).time())


def pickup_token_for(reference: str) -> str:
    """Derive the order's QR token. Only its hash is stored; the owner's view re-derives it."""
    secret = get_settings().pickup_token_secret
    if not secret:
        raise RuntimeError("PICKUP_TOKEN_SECRET is not set")
    digest = hmac.new(secret.encode(), f"pickup-v1:{reference}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def _fingerprint(body: CheckoutRequest) -> str:
    payload = {
        "stall": body.stall_id,
        "slot": body.slot_id,
        "items": sorted((line.menu_item_id, line.quantity, str(line.unit_price)) for line in body.items),
    }
    return hashlib.sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


def _earliest_pickup() -> datetime:
    return clock.now() + timedelta(minutes=get_settings().order_lead_minutes)


def _today_bounds() -> tuple[datetime, datetime]:
    local_now = _local(clock.now())
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=1)


def _booked_counts(db: Session, slot_ids: list[int]) -> dict[int, int]:
    if not slot_ids:
        return {}
    rows = db.execute(
        select(Order.slot_id, func.count())
        .where(Order.slot_id.in_(slot_ids), Order.status != OrderStatus.cancelled.value)
        .group_by(Order.slot_id)
    ).all()
    return dict(rows)


# --- Pickup slots ----------------------------------------------------------


def list_pickup_slots(db: Session, stall_id: int) -> list[PickupSlotOut]:
    if db.get(Stall, stall_id) is None:
        raise ApiError(404, "stall_not_found", "We couldn't find that stall.")
    _, day_end = _today_bounds()
    slots = db.scalars(
        select(PickupSlot)
        .where(
            PickupSlot.stall_id == stall_id,
            PickupSlot.starts_at >= _earliest_pickup(),
            PickupSlot.starts_at < day_end,
        )
        .order_by(PickupSlot.starts_at)
    ).all()
    booked = _booked_counts(db, [s.id for s in slots])
    out = []
    for s in slots:
        remaining = max(s.capacity - booked.get(s.id, 0), 0)
        out.append(
            PickupSlotOut(
                id=s.id, starts_at=s.starts_at, label=slot_label(s.starts_at),
                capacity=s.capacity, remaining=remaining, available=remaining > 0,
            )
        )
    return out


# --- Views -----------------------------------------------------------------


def _stall_out(stall: Stall) -> OrderStallOut:
    return OrderStallOut(
        id=stall.id, slug=stall.slug, name=stall.name,
        counter_label=stall.counter_label, landmark=stall.landmark,
    )


def summary_out(order: Order) -> OrderSummaryOut:
    return OrderSummaryOut(
        id=order.id,
        reference=order.reference,
        status=order.status,
        stall=_stall_out(order.stall),
        pickup_at=order.pickup_at,
        pickup_label=slot_label(order.pickup_at),
        total=order.total,
        item_count=sum(line.quantity for line in order.lines),
        cancel_reason=order.cancel_reason,
        created_at=order.created_at,
    )


def detail_out(order: Order, *, include_pickup: bool, replayed: bool = False) -> OrderDetailOut:
    can_collect = include_pickup and order.status not in FINAL
    return OrderDetailOut(
        **summary_out(order).model_dump(),
        lines=[
            OrderLineOut(
                menu_item_id=line.menu_item_id, item_name=line.item_name, unit_price=line.unit_price,
                quantity=line.quantity, line_total=line.unit_price * line.quantity,
            )
            for line in order.lines
        ],
        events=[
            StatusEventOut(from_status=e.from_status, to_status=e.to_status, reason=e.reason, at=e.created_at)
            for e in order.events
        ],
        pickup_token=pickup_token_for(order.reference) if can_collect else None,
        pickup_code=order.pickup_code if can_collect else None,
        replayed=replayed,
    )


def _load_order(db: Session, **filters) -> Order | None:
    stmt = (
        select(Order)
        .options(selectinload(Order.lines), selectinload(Order.events), selectinload(Order.stall))
        .execution_options(populate_existing=True)
    )
    for key, value in filters.items():
        stmt = stmt.where(getattr(Order, key) == value)
    return db.scalar(stmt)


def list_customer_orders(db: Session, customer_id: int) -> list[OrderSummaryOut]:
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.lines), selectinload(Order.stall))
        .where(Order.customer_id == customer_id)
        .order_by(Order.created_at.desc())
        .limit(100)
    ).all()
    return [summary_out(o) for o in orders]


def reload(db: Session, order_id: int) -> Order:
    return _load_order(db, id=order_id)


def get_customer_order(db: Session, customer_id: int, order_id: int) -> Order:
    order = _load_order(db, id=order_id, customer_id=customer_id)
    if order is None:  # ownership-scoped 404
        raise ApiError(404, "order_not_found", "We couldn't find that order.")
    return order


# --- Checkout --------------------------------------------------------------


def _new_pickup_code(db: Session, stall_id: int) -> str:
    for _ in range(20):
        code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(_CODE_LENGTH))
        taken = db.scalar(
            select(Order.id).where(
                Order.stall_id == stall_id, Order.pickup_code == code, Order.status.not_in(FINAL)
            )
        )
        if taken is None:
            return code
    raise ApiError(409, "try_again", "Please try placing your order again.")


@dataclass
class CheckoutResult:
    order: Order
    replayed: bool


def checkout(db: Session, customer_id: int, body: CheckoutRequest) -> CheckoutResult:
    """Create one order atomically, or return the existing one for a retried submission."""
    fingerprint = _fingerprint(body)

    # 1. Serialize submissions with the same key from this customer.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:k, 0))"),
        {"k": f"checkout:{customer_id}:{body.submission_key}"},
    )

    # 2. Retried submission? Return what was created, even if the slot has since filled.
    existing = _load_order(db, customer_id=customer_id, submission_key=body.submission_key)
    if existing is not None:
        if existing.submission_fingerprint != fingerprint:
            raise ApiError(
                409, "submission_conflict",
                "This checkout was already used for a different order. Review your cart and try again.",
            )
        return CheckoutResult(existing, replayed=True)

    # 3. Stall and items.
    stall = db.get(Stall, body.stall_id)
    if stall is None:
        raise ApiError(404, "stall_not_found", "We couldn't find that stall.")
    if stall.is_paused:
        raise ApiError(409, "stall_paused", f"{stall.name} isn't taking new orders right now.")

    ids = [line.menu_item_id for line in body.items]
    items = {i.id: i for i in db.scalars(select(MenuItem).where(MenuItem.id.in_(ids))).all()}
    unavailable, price_changes = [], []
    for line in body.items:
        item = items.get(line.menu_item_id)
        if item is None or item.stall_id != stall.id or not item.is_active:
            unavailable.append({"menu_item_id": line.menu_item_id, "name": item.name if item else None})
        elif not item.is_available:
            unavailable.append({"menu_item_id": item.id, "name": item.name})
        elif item.price != line.unit_price:
            price_changes.append({"menu_item_id": item.id, "name": item.name, "price": str(item.price)})
    if unavailable:
        names = ", ".join(u["name"] or "An item" for u in unavailable)
        raise ApiError(409, "item_unavailable", f"{names} can't be ordered right now. Remove it to continue.", unavailable)
    if price_changes:
        raise ApiError(
            409, "price_changed", "Some prices changed. Check the new total before placing your order.", price_changes
        )

    # 4. Slot: same day, after lead time, with capacity. Locked until commit.
    slot = db.scalar(
        select(PickupSlot).where(PickupSlot.id == body.slot_id, PickupSlot.stall_id == stall.id).with_for_update()
    )
    day_start, day_end = _today_bounds()
    if slot is None or not (day_start <= slot.starts_at < day_end):
        raise ApiError(422, "invalid_slot", "Choose a pickup time for today.", [{"field": "slot_id", "message": "Choose a pickup time for today."}])
    if slot.starts_at < _earliest_pickup():
        raise ApiError(409, "slot_too_soon", "That pickup time is too soon. Choose a later time.")
    if _booked_counts(db, [slot.id]).get(slot.id, 0) >= slot.capacity:
        raise ApiError(409, "slot_full", "That pickup time just filled up. Choose another time.")

    # 5. Write the order, its lines and its first status event together.
    total = sum((items[line.menu_item_id].price * line.quantity for line in body.items), Decimal("0"))
    reference = db.scalar(text("SELECT 'CG-' || nextval('order_reference_seq')"))
    order = Order(
        reference=reference,
        customer_id=customer_id,
        stall_id=stall.id,
        slot_id=slot.id,
        pickup_at=slot.starts_at,
        status=OrderStatus.placed.value,
        total=total,
        submission_key=body.submission_key,
        submission_fingerprint=fingerprint,
        pickup_token_hash=token_hash(pickup_token_for(reference)),
        pickup_code=_new_pickup_code(db, stall.id),
        lines=[
            OrderLine(
                menu_item_id=line.menu_item_id,
                item_name=items[line.menu_item_id].name,
                unit_price=items[line.menu_item_id].price,
                quantity=line.quantity,
            )
            for line in body.items
        ],
    )
    db.add(order)
    db.flush()
    db.add(OrderStatusEvent(order_id=order.id, from_status=None, to_status=OrderStatus.placed.value, actor_user_id=customer_id))
    db.flush()
    return CheckoutResult(order, replayed=False)


# --- Status changes --------------------------------------------------------


def _transition(
    db: Session, order: Order, *, expected: str, new: str, actor_id: int, reason: str | None = None
) -> bool:
    """Conditional status update plus its event, in the caller's transaction. False if stale."""
    values = {"status": new, "updated_at": func.now()}
    if new == OrderStatus.cancelled.value:
        values["cancel_reason"] = reason
    result = db.execute(
        update(Order).where(Order.id == order.id, Order.status == expected).values(**values)
    )
    if result.rowcount != 1:
        return False
    db.add(OrderStatusEvent(order_id=order.id, from_status=expected, to_status=new, actor_user_id=actor_id, reason=reason))
    db.flush()
    return True


def _stale(db: Session, order: Order) -> ApiError:
    db.rollback()
    fresh = db.get(Order, order.id, populate_existing=True)
    return ApiError(
        409, "status_conflict",
        f"This order is already {fresh.status.capitalize()}. The view has been refreshed.",
        {"status": fresh.status},
    )


def cancel_order(db: Session, order: Order, *, allowed_from: tuple[str, ...], actor_id: int, reason: str | None) -> None:
    """Cancel under the slot lock, so released capacity and new bookings never race."""
    db.scalar(select(PickupSlot.id).where(PickupSlot.id == order.slot_id).with_for_update())
    current = db.scalar(select(Order.status).where(Order.id == order.id))
    if current not in allowed_from:
        raise _stale(db, order)
    if not _transition(db, order, expected=current, new=OrderStatus.cancelled.value, actor_id=actor_id, reason=reason):
        raise _stale(db, order)


# Staff may move an order forward one step. Collected only happens through a pickup scan.
STAFF_STEPS = {
    OrderStatus.placed.value: OrderStatus.preparing.value,
    OrderStatus.preparing.value: OrderStatus.ready.value,
}


def staff_advance(db: Session, order: Order, *, expected: str, new: str, actor_id: int) -> None:
    if STAFF_STEPS.get(expected) != new:
        raise ApiError(422, "invalid_transition", f"An order can't go from {expected} to {new}.")
    if not _transition(db, order, expected=expected, new=new, actor_id=actor_id):
        raise _stale(db, order)


def collect(db: Session, order: Order, *, actor_id: int) -> None:
    if not _transition(db, order, expected=OrderStatus.ready.value, new=OrderStatus.collected.value, actor_id=actor_id):
        raise _stale(db, order)
