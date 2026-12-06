"""Stall staff: order queue, status updates, pickup scan (PRD §10, decisions §3)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.deps import DB, CurrentSession, WriteSession
from app.errors import ApiError
from app.models import Order, OrderStatus, PickupSlot, StaffAssignment, UserRole
from app.orders import service
from app.orders.schemas import OrderLineOut
from app.security import token_hash
from app.staff.schemas import PickupScan, PickupScanResult, StaffOrderOut, StatusChange

router = APIRouter(prefix="/staff", tags=["staff"])


def _require_assignment(db: Session, session, stall_id: int) -> None:
    if session.user.role != UserRole.staff.value:
        raise ApiError(403, "staff_only", "This is for stall staff.")
    assigned = db.scalar(
        select(StaffAssignment.id).where(
            StaffAssignment.user_id == session.user_id,
            StaffAssignment.stall_id == stall_id,
            StaffAssignment.is_active.is_(True),
        )
    )
    if assigned is None:
        raise ApiError(403, "not_assigned", "You aren't assigned to this stall.")


def staff_order_out(order: Order) -> StaffOrderOut:
    return StaffOrderOut(
        **service.summary_out(order).model_dump(),
        customer_name=order.customer.display_name,
        lines=[
            OrderLineOut(
                menu_item_id=line.menu_item_id, item_name=line.item_name, unit_price=line.unit_price,
                quantity=line.quantity, line_total=line.unit_price * line.quantity,
            )
            for line in order.lines
        ],
    )


def _orders_query():
    return (
        select(Order)
        .options(selectinload(Order.lines), selectinload(Order.stall), selectinload(Order.customer))
        .execution_options(populate_existing=True)
    )


@router.get("/stalls/{stall_id}/orders", response_model=list[StaffOrderOut])
def stall_orders(
    stall_id: int,
    session: CurrentSession,
    db: DB,
    scope: Annotated[Literal["active", "today"], Query()] = "active",
) -> list[StaffOrderOut]:
    """Active queue sorted by pickup time, or every order picking up today."""
    _require_assignment(db, session, stall_id)
    stmt = _orders_query().where(Order.stall_id == stall_id)
    if scope == "active":
        stmt = stmt.where(Order.status.in_(service.ACTIVE_STATUSES))
    else:
        start, end = service._today_bounds()
        stmt = stmt.where(Order.pickup_at >= start, Order.pickup_at < end)
    return [staff_order_out(o) for o in db.scalars(stmt.order_by(Order.pickup_at, Order.id)).all()]


def _staff_order(db: Session, session, order_id: int) -> Order:
    order = db.scalar(_orders_query().where(Order.id == order_id))
    if order is None:
        raise ApiError(404, "order_not_found", "We couldn't find that order.")
    try:
        _require_assignment(db, session, order.stall_id)
    except ApiError as exc:  # don't reveal other stalls' orders
        raise ApiError(404, "order_not_found", "We couldn't find that order.") from exc
    return order


@router.patch("/orders/{order_id}/status", response_model=StaffOrderOut)
def change_status(order_id: int, body: StatusChange, session: WriteSession, db: DB) -> StaffOrderOut:
    order = _staff_order(db, session, order_id)
    if body.status == OrderStatus.cancelled.value:
        if body.expected_status not in (OrderStatus.placed.value, OrderStatus.preparing.value):
            raise ApiError(422, "invalid_transition", "Only Placed or Preparing orders can be cancelled.")
        service.cancel_order(
            db, order, allowed_from=(body.expected_status,), actor_id=session.user_id, reason=body.reason.strip()
        )
    else:
        service.staff_advance(db, order, expected=body.expected_status, new=body.status, actor_id=session.user_id)
    db.commit()
    return staff_order_out(db.scalar(_orders_query().where(Order.id == order_id)))


@router.post("/stalls/{stall_id}/pickup-scan", response_model=PickupScanResult)
def pickup_scan(stall_id: int, body: PickupScan, session: WriteSession, db: DB) -> PickupScanResult:
    """Hand over an order: its QR token (or short code) must belong to this stall and be Ready."""
    _require_assignment(db, session, stall_id)
    if body.token:
        stmt = select(Order.id, Order.stall_id).where(Order.pickup_token_hash == token_hash(body.token.strip()))
    else:
        stmt = select(Order.id, Order.stall_id).where(
            Order.stall_id == stall_id,
            Order.pickup_code == body.code.strip().upper(),
            Order.status.not_in(service.FINAL),
        )
    found = db.execute(stmt).first()
    if found is None:
        raise ApiError(404, "pickup_not_found", "We couldn't find an active order with that code.")
    if found.stall_id != stall_id:
        raise ApiError(409, "wrong_stall", "Not an order for this stall.")

    # Same lock order as checkout/cancel: slot row, then the order row.
    slot_id = db.scalar(select(Order.slot_id).where(Order.id == found.id))
    db.scalar(select(PickupSlot.id).where(PickupSlot.id == slot_id).with_for_update())
    status = db.scalar(select(Order.status).where(Order.id == found.id).with_for_update())
    order = db.scalar(_orders_query().where(Order.id == found.id))
    if status != OrderStatus.ready.value:
        db.rollback()
        return PickupScanResult(
            result="not_ready",
            message=f"Order {order.reference} is {status.capitalize()}. Nothing was changed.",
            order=staff_order_out(order),
        )
    service.collect(db, order, actor_id=session.user_id)
    db.commit()
    order = db.scalar(_orders_query().where(Order.id == found.id))
    return PickupScanResult(result="collected", message=f"Order {order.reference} collected.", order=staff_order_out(order))
