"""Customer ordering: pickup slots, checkout, my orders, cancel (PRD §10)."""

from fastapi import APIRouter, Response

from app.deps import DB, CurrentSession, WriteSession
from app.errors import ApiError
from app.models import OrderStatus, UserRole
from app.orders import service
from app.orders.schemas import CancelRequest, CheckoutRequest, OrderDetailOut, OrderSummaryOut, PickupSlotOut

router = APIRouter(tags=["orders"])


def _require_customer(session) -> int:
    if session.user.role != UserRole.customer.value:
        raise ApiError(403, "customers_only", "Only customer accounts can place orders.")
    return session.user_id


@router.get("/stalls/{stall_id}/pickup-slots", response_model=list[PickupSlotOut])
def pickup_slots(stall_id: int, db: DB) -> list[PickupSlotOut]:
    """Today's slots from now + lead time, with remaining capacity (Asia/Manila)."""
    return service.list_pickup_slots(db, stall_id)


@router.post("/orders", response_model=OrderDetailOut, status_code=201)
def place_order(body: CheckoutRequest, session: WriteSession, db: DB, response: Response) -> OrderDetailOut:
    customer_id = _require_customer(session)
    try:
        result = service.checkout(db, customer_id, body)
        db.commit()
    except Exception:
        db.rollback()
        raise
    if result.replayed:
        response.status_code = 200
    order = service.reload(db, result.order.id)
    return service.detail_out(order, include_pickup=True, replayed=result.replayed)


@router.get("/orders", response_model=list[OrderSummaryOut])
def my_orders(session: CurrentSession, db: DB) -> list[OrderSummaryOut]:
    return service.list_customer_orders(db, session.user_id)


@router.get("/orders/{order_id}", response_model=OrderDetailOut)
def my_order(order_id: int, session: CurrentSession, db: DB) -> OrderDetailOut:
    order = service.get_customer_order(db, session.user_id, order_id)
    return service.detail_out(order, include_pickup=True)


@router.post("/orders/{order_id}/cancel", response_model=OrderDetailOut)
def cancel_my_order(order_id: int, session: WriteSession, db: DB, body: CancelRequest | None = None) -> OrderDetailOut:
    order = service.get_customer_order(db, session.user_id, order_id)
    service.cancel_order(
        db, order, allowed_from=(OrderStatus.placed.value,), actor_id=session.user_id,
        reason=(body.reason if body else None) or "Cancelled by customer",
    )
    db.commit()
    return service.detail_out(service.reload(db, order_id), include_pickup=True)
