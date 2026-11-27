"""Database helpers for CanteenGo (SQLite, standard library only)."""
import os
import sqlite3
from datetime import datetime

from werkzeug.security import generate_password_hash   # comes with Flask

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("CANTEENGO_DB", os.path.join(BASE_DIR, "canteengo.db"))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

# SAMPLE DATA ONLY: fictional stalls and prices for the demo.
# Replace with the real canteen's merchants and menus, or let merchants sign up and enter their own.
DEMO_PASSWORD = "canteen123"          # every sample merchant uses this password
SEED_MERCHANTS = [
    # email, name, category, location_note, map_x, map_y
    ("stall1@example.com", "Aling Nena's Rice Meals", "Rice Meals", "Row 1, left", 1, 1),
    ("stall2@example.com", "Snack Corner", "Snacks", "Row 1, middle", 3, 1),
    ("stall3@example.com", "Brew & Go", "Drinks", "Row 1, right", 5, 1),
    ("stall4@example.com", "Noodle House", "Noodles", "Row 2, left", 1, 3),
    ("stall5@example.com", "Sweet Tooth", "Desserts", "Row 2, middle", 3, 3),
]

SEED_MENU = [
    # merchant index (1-based), name, price, category
    (1, "Chicken Adobo with Rice", 65, "Rice Meals"),
    (1, "Pork Sinigang with Rice", 70, "Rice Meals"),
    (1, "Fried Fish with Rice", 60, "Rice Meals"),
    (2, "Fries", 35, "Snacks"),
    (2, "Siomai (4 pcs)", 30, "Snacks"),
    (2, "Banana Cue", 15, "Snacks"),
    (3, "Iced Coffee", 45, "Drinks"),
    (3, "Milk Tea", 55, "Drinks"),
    (3, "Bottled Water", 15, "Drinks"),
    (4, "Pancit Canton", 40, "Noodles"),
    (4, "Beef Mami", 60, "Noodles"),
    (5, "Halo-Halo", 50, "Desserts"),
    (5, "Leche Flan", 35, "Desserts"),
]

SEED_VARIATIONS = [
    # menu item index (1-based, order of SEED_MENU), group name, kind, [(option, price_delta), ...]
    (1, "Extra rice", "multiple", [("1 extra cup", 15)]),
    (8, "Size", "single", [("Regular", 0), ("Large", 10)]),
    (8, "Add-ons", "multiple", [("Pearls", 10), ("Nata de coco", 10)]),
]


def connect(path=None):
    conn = sqlite3.connect(path or DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _check_not_old_format(conn):
    """Version 1 databases (PIN logins) can't be upgraded automatically: tell the user what to do."""
    cols = [r["name"] for r in conn.execute("PRAGMA table_info(merchants)").fetchall()]
    if cols and "email" not in cols:
        conn.close()
        raise RuntimeError(
            "This canteengo.db was made by an older version of CanteenGo. "
            "Delete the file (or run: python3 db.py) to create a fresh database."
        )


def init_db(path=None, reset=False, seed=True):
    """Create tables (and sample data if the merchants table is empty)."""
    target = path or DB_PATH
    if reset and os.path.exists(target):
        os.remove(target)
    conn = connect(target)
    _check_not_old_format(conn)
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    if seed and conn.execute("SELECT COUNT(*) FROM merchants").fetchone()[0] == 0:
        created = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pw_hash = generate_password_hash(DEMO_PASSWORD)
        conn.executemany(
            "INSERT INTO merchants (email, password_hash, name, category, location_note, map_x, map_y, created_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            [(e, pw_hash, n, c, loc, x, y, created) for e, n, c, loc, x, y in SEED_MERCHANTS],
        )
        conn.executemany(
            "INSERT INTO menu_items (merchant_id, name, price, category) VALUES (?,?,?,?)", SEED_MENU)
        for item_index, group_name, kind, options in SEED_VARIATIONS:
            gid = conn.execute(
                "INSERT INTO variation_groups (menu_item_id, name, kind) VALUES (?,?,?)",
                (item_index, group_name, kind)).lastrowid
            conn.executemany("INSERT INTO variation_options (group_id, name, price_delta) VALUES (?,?,?)",
                             [(gid, n, d) for n, d in options])
    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db(reset=True)
    print("Database created at", DB_PATH)
