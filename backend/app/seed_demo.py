"""Idempotent demo seed: `python -m app.seed_demo`.

Creates fictional demo accounts, three sample stalls from the team's mockup, categories,
menu items and pickup slots. Rerunning it never duplicates records: rows are matched on
their natural keys (email, stall slug, category slug, stall + item name, stall + slot start)
and existing rows are left as they are, so menu edits made in the app survive a reseed.
Demo account passwords come from DEMO_PASSWORD and are reset to it on every run.

All names and data here are fictional sample data for the CS111 demo.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models import Category, MenuItem, PickupSlot, Stall, StaffAssignment, User, UserRole
from app.security import hash_password, normalize_email, verify_password

CATEGORIES = [
    ("meals", "Meals", 1),
    ("snacks", "Snacks", 2),
    ("drinks", "Drinks", 3),
    ("desserts", "Desserts", 4),
]

# Regions are normalized (0..1) boxes on the sample floor plan: two rows of counters.
STALLS = [
    {
        "slug": "snack-corner",
        "name": "Snack Corner",
        "tagline": "Quick bites between classes.",
        "counter_label": "Row 1, left",
        "landmark": "First counter on your left from the main entrance",
        "opens_at": time(7, 0),
        "closes_at": time(17, 0),
        "region": (0.04, 0.08, 0.28, 0.30),
        "photo_alt": "Snack Corner counter with a yellow sign above a glass display of fried snacks",
    },
    {
        "slug": "brew-and-go",
        "name": "Brew & Go",
        "tagline": "Coffee, juice and something to sip on the way.",
        "counter_label": "Row 1, right",
        "landmark": "Beside the water station, near the side exit",
        "opens_at": time(6, 30),
        "closes_at": time(18, 0),
        "region": (0.68, 0.08, 0.28, 0.30),
        "photo_alt": "Brew & Go counter with a chalkboard drinks menu and a coffee machine",
    },
    {
        "slug": "sweet-tooth",
        "name": "Sweet Tooth",
        "tagline": "A sweet end to your school day.",
        "counter_label": "Row 2, middle",
        "landmark": "Centre of the back row, facing the long tables",
        "opens_at": time(9, 0),
        "closes_at": time(17, 0),
        "region": (0.36, 0.56, 0.28, 0.30),
        "photo_alt": "Sweet Tooth counter with an orange awning and a cooler of halo-halo cups",
    },
]

# (stall slug, category slug, name, description, price, available)
MENU = [
    ("snack-corner", "snacks", "Kwek-Kwek", "Orange-battered quail eggs with spiced vinegar.", "25.00", True),
    ("snack-corner", "snacks", "Fishball Cup", "Ten fishballs with sweet or spicy sauce.", "20.00", True),
    ("snack-corner", "snacks", "Lumpiang Shanghai", "Five crispy pork spring rolls with sweet chili dip.", "35.00", True),
    ("snack-corner", "snacks", "Siopao Asado", "Steamed bun with sweet braised pork filling.", "30.00", True),
    ("snack-corner", "meals", "Pancit Canton", "Stir-fried noodles with vegetables and pork.", "45.00", True),
    ("snack-corner", "meals", "Tapsilog", "Beef tapa, garlic rice and fried egg.", "85.00", False),
    ("brew-and-go", "drinks", "Iced Coffee", "Cold brew with milk, lightly sweetened.", "55.00", True),
    ("brew-and-go", "drinks", "Hot Chocolate", "Rich tablea chocolate, served hot.", "40.00", True),
    ("brew-and-go", "drinks", "Calamansi Juice", "Freshly squeezed, served over ice.", "30.00", True),
    ("brew-and-go", "drinks", "Buko Juice", "Young coconut water with strips of coconut meat.", "35.00", True),
    ("brew-and-go", "drinks", "Wintermelon Milk Tea", "With brown sugar pearls.", "65.00", False),
    ("brew-and-go", "snacks", "Ham & Cheese Sandwich", "Toasted on soft white bread.", "45.00", True),
    ("sweet-tooth", "desserts", "Halo-Halo", "A colorful mix of shaved ice, milk, sweet beans and leche flan.", "50.00", True),
    ("sweet-tooth", "desserts", "Leche Flan", "Creamy custard with a golden caramel top.", "35.00", True),
    ("sweet-tooth", "desserts", "Mais con Yelo", "Sweet corn, shaved ice and milk.", "40.00", True),
    ("sweet-tooth", "snacks", "Turon", "Banana and jackfruit spring roll with caramelized sugar.", "20.00", True),
    ("sweet-tooth", "desserts", "Ube Cheese Pandesal", "Soft purple yam roll with melted cheese.", "25.00", False),
]

# (email, display name, role, assigned stall slug or None)
ACCOUNTS = [
    ("student@canteengo.test", "Demo Student", UserRole.customer, None),
    ("student2@canteengo.test", "Second Demo Student", UserRole.customer, None),
    ("sweettooth@canteengo.test", "Sweet Tooth Staff", UserRole.staff, "sweet-tooth"),
    ("snackcorner@canteengo.test", "Snack Corner Staff", UserRole.staff, "snack-corner"),
    ("brewgo@canteengo.test", "Brew & Go Staff", UserRole.staff, "brew-and-go"),
]


def _insert_missing(db: Session, model, rows: list[dict], conflict_cols: list[str]) -> int:
    if not rows:
        return 0
    stmt = insert(model).values(rows).on_conflict_do_nothing(index_elements=conflict_cols).returning(model.id)
    return len(db.execute(stmt).all())


def seed_catalog(db: Session) -> dict[str, int]:
    added = {}
    added["categories"] = _insert_missing(
        db, Category, [{"slug": s, "name": n, "sort_order": o} for s, n, o in CATEGORIES], ["slug"]
    )
    added["stalls"] = _insert_missing(
        db,
        Stall,
        [
            {
                "slug": s["slug"],
                "name": s["name"],
                "tagline": s["tagline"],
                "counter_label": s["counter_label"],
                "landmark": s["landmark"],
                "opens_at": s["opens_at"],
                "closes_at": s["closes_at"],
                "region_x": Decimal(str(s["region"][0])),
                "region_y": Decimal(str(s["region"][1])),
                "region_w": Decimal(str(s["region"][2])),
                "region_h": Decimal(str(s["region"][3])),
                "photo_url": None,
                "photo_alt": s["photo_alt"],
            }
            for s in STALLS
        ],
        ["slug"],
    )
    stall_ids = dict(db.execute(select(Stall.slug, Stall.id)).all())
    category_ids = dict(db.execute(select(Category.slug, Category.id)).all())
    added["menu_items"] = _insert_missing(
        db,
        MenuItem,
        [
            {
                "stall_id": stall_ids[stall],
                "category_id": category_ids[cat],
                "name": name,
                "description": desc,
                "price": Decimal(price),
                "is_available": available,
                "sort_order": i,
            }
            for i, (stall, cat, name, desc, price, available) in enumerate(MENU)
        ],
        ["stall_id", "name"],
    )
    return added


def seed_accounts(db: Session, password: str) -> dict[str, int]:
    created = reset = 0
    password_hash = None
    stall_ids = dict(db.execute(select(Stall.slug, Stall.id)).all())
    for email, name, role, stall_slug in ACCOUNTS:
        email = normalize_email(email)
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password_hash = password_hash or hash_password(password)
            user = User(email=email, display_name=name, role=role.value, password_hash=password_hash)
            db.add(user)
            db.flush()
            created += 1
        elif not verify_password(password, user.password_hash):
            user.password_hash = hash_password(password)
            reset += 1
        if stall_slug:
            _insert_missing(
                db,
                StaffAssignment,
                [{"user_id": user.id, "stall_id": stall_ids[stall_slug]}],
                ["user_id", "stall_id"],
            )
    return {"accounts_created": created, "passwords_reset": reset}


def seed_pickup_slots(db: Session, days: list[date]) -> int:
    """One slot per stall every SLOT_INTERVAL_MINUTES within its hours (Asia/Manila)."""
    s = get_settings()
    step = timedelta(minutes=s.slot_interval_minutes)
    rows = []
    for stall in db.scalars(select(Stall)).all():
        for day in days:
            start = datetime.combine(day, stall.opens_at, tzinfo=s.tz)
            end = datetime.combine(day, stall.closes_at, tzinfo=s.tz)
            while start < end:
                rows.append({"stall_id": stall.id, "starts_at": start, "capacity": s.slot_capacity})
                start += step
    return _insert_missing(db, PickupSlot, rows, ["stall_id", "starts_at"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed CanteenGo demo data (safe to rerun).")
    parser.add_argument("--days", type=int, default=2, help="Days of pickup slots from today (default 2)")
    args = parser.parse_args(argv)

    settings = get_settings()
    if not settings.demo_password:
        print("DEMO_PASSWORD is not set. Copy .env.example to .env (or export it) first.", file=sys.stderr)
        return 1

    today = datetime.now(settings.tz).date()
    with SessionLocal() as db, db.begin():
        summary = seed_catalog(db)
        summary.update(seed_accounts(db, settings.demo_password))
        summary["pickup_slots"] = seed_pickup_slots(db, [today + timedelta(days=i) for i in range(args.days)])

    print("Demo seed complete (new rows only):")
    for key, value in summary.items():
        print(f"  {key}: {value}")
    print("Demo sign-ins: " + ", ".join(a[0] for a in ACCOUNTS))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
