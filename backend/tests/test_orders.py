"""Checkout, order lifecycle, pickup scan, isolation and concurrency (R03–R06, R08, new R09)."""

import itertools
import threading
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import func, select

from app import clock
from app.db import SessionLocal
from app.models import MenuItem, Order, OrderStatusEvent, PickupSlot, Stall
from tests.conftest import signed_in

MANILA = ZoneInfo("Asia/Manila")
# A fixed "now": 08:00 today in Manila, so same-day and lead-time rules are deterministic.
FROZEN = datetime.now(MANILA).replace(hour=8, minute=0, second=0, microsecond=0)
_seconds = itertools.count(1)


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: FROZEN)


def stall_id(slug: str) -> int:
    with SessionLocal() as db:
        return db.scalar(select(Stall.id).where(Stall.slug == slug))


def item(slug: str, name: str) -> MenuItem:
    with SessionLocal() as db:
        return db.scalar(select(MenuItem).join(Stall).where(Stall.slug == slug, MenuItem.name == name))


def make_slot(slug: str, minutes: int = 120, capacity: int = 10, day_offset: int = 0) -> int:
    """A dedicated slot (unique second offset) so tests never share capacity."""
    starts = FROZEN + timedelta(days=day_offset, minutes=minutes, seconds=next(_seconds))
    with SessionLocal() as db, db.begin():
        slot = PickupSlot(stall_id=stall_id(slug), starts_at=starts, capacity=capacity)
        db.add(slot)
        db.flush()
        return slot.id


def order_body(slot_id: int, lines=(("Halo-Halo", 2), ("Leche Flan", 1)), slug="sweet-tooth", key=None):
    items = []
    for name, qty in lines:
        it = item(slug, name)
        items.append({"menu_item_id": it.id, "quantity": qty, "unit_price": str(it.price)})
    return {
        "stall_id": stall_id(slug),
        "slot_id": slot_id,
        "items": items,
        "submission_key": key or uuid.uuid4().hex,
    }


def order_count() -> int:
    with SessionLocal() as db:
        return db.scalar(select(func.count()).select_from(Order))


# --- Slots and checkout ------------------------------------------------------


def test_pickup_slots_respect_lead_time_and_capacity():
    student = signed_in("student@canteengo.test")
    soon = make_slot("sweet-tooth", minutes=5)
    later = make_slot("sweet-tooth", minutes=90, capacity=1)
    slots = student.get(f"/api/v1/stalls/{stall_id('sweet-tooth')}/pickup-slots").json()
    ids = {s["id"]: s for s in slots}
    assert soon not in ids, "slots inside the lead time are hidden"
    assert ids[later]["remaining"] == 1 and ids[later]["available"]
    assert student.post("/api/v1/orders", json=order_body(later)).status_code == 201
    slots = student.get(f"/api/v1/stalls/{stall_id('sweet-tooth')}/pickup-slots").json()
    assert next(s for s in slots if s["id"] == later)["available"] is False


def test_checkout_happy_path_and_server_pricing():
    student = signed_in("student@canteengo.test")
    r = student.post("/api/v1/orders", json=order_body(make_slot("sweet-tooth")))
    assert r.status_code == 201, r.text
    order = r.json()
    assert order["reference"].startswith("CG-")
    assert order["status"] == "placed"
    assert order["total"] == "135.00"  # 2 x 50 + 35
    assert order["stall"]["counter_label"] == "Row 2, middle"
    assert len(order["pickup_code"]) == 4 and order["pickup_token"]
    assert [e["to_status"] for e in order["events"]] == ["placed"]
    assert any(o["id"] == order["id"] for o in student.get("/api/v1/orders").json())


def test_retry_returns_same_order_and_changed_payload_conflicts():
    student = signed_in("student@canteengo.test")
    slot = make_slot("sweet-tooth")
    body = order_body(slot)
    first = student.post("/api/v1/orders", json=body)
    again = student.post("/api/v1/orders", json=body)
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["id"] == first.json()["id"] and again.json()["replayed"] is True
    changed = order_body(slot, lines=(("Halo-Halo", 3),), key=body["submission_key"])
    r = student.post("/api/v1/orders", json=changed)
    assert r.status_code == 409 and r.json()["error"]["code"] == "submission_conflict"


def test_price_change_requires_review_and_saves_nothing():
    student = signed_in("student@canteengo.test")
    body = order_body(make_slot("sweet-tooth"))
    body["items"][0]["unit_price"] = "45.00"
    before = order_count()
    r = student.post("/api/v1/orders", json=body)
    assert r.status_code == 409
    err = r.json()["error"]
    assert err["code"] == "price_changed" and err["details"][0]["price"] == "50.00"
    assert order_count() == before


def test_unavailable_and_foreign_items_are_rejected():
    student = signed_in("student@canteengo.test")
    slot = make_slot("sweet-tooth")
    r = student.post("/api/v1/orders", json=order_body(slot, lines=(("Ube Cheese Pandesal", 1),)))
    assert r.status_code == 409 and r.json()["error"]["code"] == "item_unavailable"
    foreign = order_body(slot)
    other = item("brew-and-go", "Iced Coffee")
    foreign["items"].append({"menu_item_id": other.id, "quantity": 1, "unit_price": str(other.price)})
    r = student.post("/api/v1/orders", json=foreign)
    assert r.status_code == 409 and r.json()["error"]["code"] == "item_unavailable"


def test_slot_rules():
    student = signed_in("student@canteengo.test")
    r = student.post("/api/v1/orders", json=order_body(make_slot("sweet-tooth", minutes=10)))
    assert r.status_code == 409 and r.json()["error"]["code"] == "slot_too_soon"
    r = student.post("/api/v1/orders", json=order_body(make_slot("sweet-tooth", day_offset=1)))
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_slot"
    r = student.post("/api/v1/orders", json=order_body(make_slot("brew-and-go")))  # slot of another stall
    assert r.status_code == 422


def test_full_slot_and_cancellation_releases_it():
    a = signed_in("student@canteengo.test")
    b = signed_in("student2@canteengo.test")
    slot = make_slot("sweet-tooth", capacity=1)
    first = a.post("/api/v1/orders", json=order_body(slot)).json()
    r = b.post("/api/v1/orders", json=order_body(slot))
    assert r.status_code == 409 and r.json()["error"]["code"] == "slot_full"
    assert a.post(f"/api/v1/orders/{first['id']}/cancel").json()["status"] == "cancelled"
    assert b.post("/api/v1/orders", json=order_body(slot)).status_code == 201


def test_paused_stall_rejects_orders():
    student = signed_in("student@canteengo.test")
    slot = make_slot("snack-corner")
    with SessionLocal() as db, db.begin():
        db.get(Stall, stall_id("snack-corner")).is_paused = True
    try:
        r = student.post("/api/v1/orders", json=order_body(slot, lines=(("Kwek-Kwek", 1),), slug="snack-corner"))
        assert r.status_code == 409 and r.json()["error"]["code"] == "stall_paused"
    finally:
        with SessionLocal() as db, db.begin():
            db.get(Stall, stall_id("snack-corner")).is_paused = False


def test_checkout_needs_customer_session_and_csrf():
    staff = signed_in("sweettooth@canteengo.test")
    r = staff.post("/api/v1/orders", json=order_body(make_slot("sweet-tooth")))
    assert r.status_code == 403 and r.json()["error"]["code"] == "customers_only"
    student = signed_in("student@canteengo.test")
    del student.headers["X-CSRF-Token"]
    assert student.post("/api/v1/orders", json=order_body(make_slot("sweet-tooth"))).status_code == 403


# --- Lifecycle, pickup scan, isolation ---------------------------------------


def place(student, slug="sweet-tooth", lines=(("Halo-Halo", 1),)):
    r = student.post("/api/v1/orders", json=order_body(make_slot(slug), lines=lines, slug=slug))
    assert r.status_code == 201, r.text
    return r.json()


def advance(staff, order_id, expected, new, reason=None):
    body = {"expected_status": expected, "status": new}
    if reason:
        body["reason"] = reason
    return staff.patch(f"/api/v1/staff/orders/{order_id}/status", json=body)


def test_full_lifecycle_collected_by_qr_scan():
    student = signed_in("student@canteengo.test")
    staff = signed_in("sweettooth@canteengo.test")
    order = place(student)
    sid = order["stall"]["id"]

    queue = staff.get(f"/api/v1/staff/stalls/{sid}/orders").json()
    card = next(o for o in queue if o["id"] == order["id"])
    assert card["reference"] == order["reference"] and card["total"] == order["total"]
    assert "pickup_token" not in card and "pickup_code" not in card
    assert [o["pickup_at"] for o in queue] == sorted(o["pickup_at"] for o in queue)

    # Not ready yet: scanning changes nothing.
    r = staff.post(f"/api/v1/staff/stalls/{sid}/pickup-scan", json={"token": order["pickup_token"]})
    assert r.status_code == 200 and r.json()["result"] == "not_ready"

    assert advance(staff, order["id"], "placed", "preparing").json()["status"] == "preparing"
    stale = advance(staff, order["id"], "placed", "preparing")
    assert stale.status_code == 409 and stale.json()["error"]["details"]["status"] == "preparing"
    assert advance(staff, order["id"], "preparing", "ready").json()["status"] == "ready"

    r = staff.post(f"/api/v1/staff/stalls/{sid}/pickup-scan", json={"token": order["pickup_token"]})
    assert r.json()["result"] == "collected" and r.json()["order"]["status"] == "collected"
    # Single use.
    r = staff.post(f"/api/v1/staff/stalls/{sid}/pickup-scan", json={"token": order["pickup_token"]})
    assert r.json()["result"] == "not_ready"

    mine = student.get(f"/api/v1/orders/{order['id']}").json()
    assert mine["status"] == "collected" and mine["pickup_token"] is None and mine["pickup_code"] is None
    assert [e["to_status"] for e in mine["events"]] == ["placed", "preparing", "ready", "collected"]


def test_pickup_code_and_wrong_stall():
    student = signed_in("student@canteengo.test")
    sweet = signed_in("sweettooth@canteengo.test")
    snack = signed_in("snackcorner@canteengo.test")
    order = place(student)
    advance(sweet, order["id"], "placed", "preparing")
    advance(sweet, order["id"], "preparing", "ready")

    other_stall = stall_id("snack-corner")
    r = snack.post(f"/api/v1/staff/stalls/{other_stall}/pickup-scan", json={"token": order["pickup_token"]})
    assert r.status_code == 409 and r.json()["error"]["message"] == "Not an order for this stall."
    assert order["reference"] not in r.text
    r = snack.post(f"/api/v1/staff/stalls/{other_stall}/pickup-scan", json={"code": order["pickup_code"]})
    assert r.status_code == 404

    r = sweet.post(
        f"/api/v1/staff/stalls/{order['stall']['id']}/pickup-scan", json={"code": order["pickup_code"].lower()}
    )
    assert r.json()["result"] == "collected"


def test_cancellation_rules():
    student = signed_in("student@canteengo.test")
    staff = signed_in("sweettooth@canteengo.test")
    order = place(student)
    advance(staff, order["id"], "placed", "preparing")
    r = student.post(f"/api/v1/orders/{order['id']}/cancel")
    assert r.status_code == 409, "customers can only cancel while Placed"

    assert advance(staff, order["id"], "preparing", "cancelled").status_code == 422, "reason required"
    r = advance(staff, order["id"], "preparing", "cancelled", reason="Out of shaved ice")
    assert r.json()["status"] == "cancelled"
    mine = student.get(f"/api/v1/orders/{order['id']}").json()
    assert mine["cancel_reason"] == "Out of shaved ice" and mine["pickup_token"] is None
    assert advance(staff, order["id"], "ready", "cancelled", reason="x").status_code == 422


def test_account_and_stall_isolation():
    student = signed_in("student@canteengo.test")
    other = signed_in("student2@canteengo.test")
    snack = signed_in("snackcorner@canteengo.test")
    order = place(student)
    assert other.get(f"/api/v1/orders/{order['id']}").status_code == 404
    assert other.post(f"/api/v1/orders/{order['id']}/cancel").status_code == 404
    assert all(o["id"] != order["id"] for o in other.get("/api/v1/orders").json())
    assert snack.get(f"/api/v1/staff/stalls/{order['stall']['id']}/orders").status_code == 403
    assert advance(snack, order["id"], "placed", "preparing").status_code == 404
    assert student.get(f"/api/v1/staff/stalls/{order['stall']['id']}/orders").status_code == 403


# --- Concurrency -------------------------------------------------------------


def _race(fns):
    results, barrier = [None] * len(fns), threading.Barrier(len(fns))

    def run(i, fn):
        barrier.wait()
        results[i] = fn()

    threads = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(fns)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def test_two_customers_race_for_the_last_place():
    a = signed_in("student@canteengo.test")
    b = signed_in("student2@canteengo.test")
    slot = make_slot("sweet-tooth", capacity=1)
    ba, bb = order_body(slot), order_body(slot)
    codes = sorted(r.status_code for r in _race([lambda: a.post("/api/v1/orders", json=ba), lambda: b.post("/api/v1/orders", json=bb)]))
    assert codes == [201, 409]


def test_duplicate_submissions_in_parallel_create_one_order():
    student = signed_in("student@canteengo.test")
    body = order_body(make_slot("sweet-tooth"))
    before = order_count()
    results = _race([lambda: student.post("/api/v1/orders", json=body) for _ in range(4)])
    assert sorted(r.status_code for r in results) == [200, 200, 200, 201]
    assert len({r.json()["id"] for r in results}) == 1
    assert order_count() == before + 1


def test_simultaneous_scans_record_one_collected_event():
    student = signed_in("student@canteengo.test")
    s1 = signed_in("sweettooth@canteengo.test")
    s2 = signed_in("sweettooth@canteengo.test")
    order = place(student)
    advance(s1, order["id"], "placed", "preparing")
    advance(s1, order["id"], "preparing", "ready")
    url = f"/api/v1/staff/stalls/{order['stall']['id']}/pickup-scan"
    results = _race([lambda c=c: c.post(url, json={"token": order["pickup_token"]}) for c in (s1, s2)])
    assert sorted(r.json()["result"] for r in results) == ["collected", "not_ready"]
    with SessionLocal() as db:
        n = db.scalar(
            select(func.count()).where(OrderStatusEvent.order_id == order["id"], OrderStatusEvent.to_status == "collected")
        )
    assert n == 1


def test_customer_cancel_races_staff_accept():
    student = signed_in("student@canteengo.test")
    staff = signed_in("sweettooth@canteengo.test")
    order = place(student)
    results = _race([
        lambda: student.post(f"/api/v1/orders/{order['id']}/cancel"),
        lambda: advance(staff, order["id"], "placed", "preparing"),
    ])
    assert sorted(r.status_code for r in results) == [200, 409]
    final = student.get(f"/api/v1/orders/{order['id']}").json()
    assert final["status"] in {"cancelled", "preparing"} and len(final["events"]) == 2
