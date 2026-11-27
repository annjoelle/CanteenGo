"""Business rules for CanteenGo. No Flask in this file, so the rules are easy to read and test.

app.py calls these functions from its routes. When you add a feature, the rule itself usually goes
here and the route just calls it.

Sections: validators, accounts, stalls and map, products, variations, cart and orders, merchant order actions.
"""
import math
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta

from werkzeug.security import check_password_hash, generate_password_hash

# ---- Rules you can change in one place -----------------------------------
CANTEEN_OPEN = "07:00"
CANTEEN_CLOSE = "18:00"
MIN_LEAD_MINUTES = 10          # pickup must be at least this far in the future
MAX_QTY_PER_ITEM = 10
MAX_ITEMS_PER_ORDER = 20       # different lines in one order
MIN_PASSWORD_LEN = 8
MAX_PRICE = 10000
MAX_GROUPS_PER_ITEM = 5        # variation groups per product
MAX_OPTIONS_PER_GROUP = 10
MAP_GRID_MAX = 9               # map columns/rows run from 0 to this number

# Which status changes a merchant may make: current status -> allowed next statuses
MERCHANT_TRANSITIONS = {
    "pending": {"preparing", "cancelled"},
    "preparing": {"ready", "cancelled"},
    "ready": {"completed"},
}


def allowed_email_domain():
    """If set (e.g. ALLOWED_EMAIL_DOMAIN=university.edu.ph), students must sign up with that email domain."""
    return os.environ.get("ALLOWED_EMAIL_DOMAIN", "").strip().lower().lstrip("@")


def merchant_signup_code():
    """Shared code the team gives to real merchants so strangers can't create stalls. Change it with MERCHANT_SIGNUP_CODE."""
    return os.environ.get("MERCHANT_SIGNUP_CODE", "canteengo-merchant")


class RuleError(Exception):
    """A rule was broken. The message is safe to show to the user."""


def now():
    """Current time. Tests replace this function to freeze the clock."""
    return datetime.now()


# ---- Validators ---------------------------------------------------------------
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
STUDENT_NUMBER_RE = re.compile(r"[A-Za-z0-9-]{3,20}")


def validate_pickup_time(pickup, current=None):
    """Return the pickup time as 'HH:MM' or raise RuleError."""
    current = current or now()
    if not isinstance(pickup, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", pickup):
        raise RuleError("Pickup time must be in HH:MM 24-hour format, e.g. 12:30.")
    if not (CANTEEN_OPEN <= pickup <= CANTEEN_CLOSE):
        raise RuleError(f"Pickup time must be between {CANTEEN_OPEN} and {CANTEEN_CLOSE}.")
    hh, mm = map(int, pickup.split(":"))
    pickup_dt = current.replace(hour=hh, minute=mm, second=0, microsecond=0)
    if pickup_dt < current + timedelta(minutes=MIN_LEAD_MINUTES):
        raise RuleError(f"Pickup time must be at least {MIN_LEAD_MINUTES} minutes from now.")
    return pickup


def clean_text(value, field, max_len=60):
    if not isinstance(value, str) or not value.strip():
        raise RuleError(f"{field} is required.")
    value = value.strip()
    if len(value) > max_len:
        raise RuleError(f"{field} is too long (max {max_len} characters).")
    return value


def clean_email(value, restrict_domain=False):
    if not isinstance(value, str) or not EMAIL_RE.fullmatch(value.strip()):
        raise RuleError("Please enter a valid email address.")
    email = value.strip().lower()
    if len(email) > 100:
        raise RuleError("Email is too long (max 100 characters).")
    domain = allowed_email_domain()
    if restrict_domain and domain and not email.endswith("@" + domain):
        raise RuleError(f"Please sign up with your @{domain} email address.")
    return email


def clean_password(password, confirm=None):
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LEN:
        raise RuleError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    if len(password) > 128:
        raise RuleError("Password is too long (max 128 characters).")
    if confirm is not None and password != confirm:
        raise RuleError("The two passwords do not match.")
    return password


def clean_student_number(value):
    if not isinstance(value, str) or not STUDENT_NUMBER_RE.fullmatch(value.strip()):
        raise RuleError("Student number must be 3-20 letters, numbers or dashes.")
    return value.strip()


def clean_money(value, field, allow_zero=False):
    """Parse a price typed by a user. Rounds to 2 decimals."""
    try:
        amount = float(str(value).strip())
    except ValueError:
        raise RuleError(f"{field} must be a number.")
    if not math.isfinite(amount):
        raise RuleError(f"{field} must be a number.")
    amount = round(amount, 2)
    if amount < 0 or (amount == 0 and not allow_zero):
        raise RuleError(f"{field} must be greater than 0." if not allow_zero else f"{field} cannot be negative.")
    if amount > MAX_PRICE:
        raise RuleError(f"{field} is too high (max {MAX_PRICE}).")
    return amount


def _timestamp():
    return now().strftime("%Y-%m-%d %H:%M:%S")


# ---- Student accounts ---------------------------------------------------------
def create_student(conn, student_number, name, email, password, confirm):
    """Sign up a student. Enrolment is NOT verified (we have no list of real ID numbers)."""
    student_number = clean_student_number(student_number)
    name = clean_text(name, "Name")
    email = clean_email(email, restrict_domain=True)
    password = clean_password(password, confirm)
    if conn.execute("SELECT 1 FROM students WHERE student_number = ?", (student_number,)).fetchone():
        raise RuleError("That student number is already registered. Try logging in instead.")
    if conn.execute("SELECT 1 FROM students WHERE email = ?", (email,)).fetchone():
        raise RuleError("That email is already registered. Try logging in instead.")
    try:
        cur = conn.execute(
            "INSERT INTO students (student_number, name, email, password_hash, created_at) VALUES (?,?,?,?,?)",
            (student_number, name, email, generate_password_hash(password), _timestamp()))
        conn.commit()
    except sqlite3.IntegrityError:        # two sign-ups at the same instant
        raise RuleError("That student number or email is already registered.")
    return get_student(conn, cur.lastrowid)


def get_student(conn, student_id):
    row = conn.execute("SELECT id, student_number, name, email FROM students WHERE id = ?", (student_id,)).fetchone()
    return dict(row) if row else None


def check_student_login(conn, email, password):
    row = conn.execute("SELECT * FROM students WHERE email = ?", ((email or "").strip().lower(),)).fetchone()
    if not row or not isinstance(password, str) or not check_password_hash(row["password_hash"], password):
        raise RuleError("Wrong email or password.")      # same message either way, so it doesn't reveal which emails exist
    return get_student(conn, row["id"])


# ---- Merchant accounts, stalls and the map --------------------------------------
def create_merchant(conn, email, password, confirm, stall_name, category, location_note, signup_code):
    """Sign up a merchant and create their stall. Needs the team's merchant sign-up code."""
    if not isinstance(signup_code, str) or not secrets.compare_digest(
            signup_code.strip().encode(), merchant_signup_code().encode()):
        raise RuleError("Wrong merchant sign-up code. Ask the CanteenGo team for it.")
    email = clean_email(email)
    password = clean_password(password, confirm)
    stall_name = clean_text(stall_name, "Stall name")
    category = clean_text(category, "Category", 30)
    location_note = (location_note or "").strip()[:100]
    if conn.execute("SELECT 1 FROM merchants WHERE email = ?", (email,)).fetchone():
        raise RuleError("That email is already registered. Try logging in instead.")
    try:
        cur = conn.execute(
            "INSERT INTO merchants (email, password_hash, name, category, location_note, created_at) VALUES (?,?,?,?,?,?)",
            (email, generate_password_hash(password), stall_name, category, location_note, _timestamp()))
        conn.commit()
    except sqlite3.IntegrityError:
        raise RuleError("That email is already registered.")
    return get_merchant(conn, cur.lastrowid)


def check_merchant_login(conn, email, password):
    row = conn.execute("SELECT * FROM merchants WHERE email = ?", ((email or "").strip().lower(),)).fetchone()
    if not row or not isinstance(password, str) or not check_password_hash(row["password_hash"], password):
        raise RuleError("Wrong email or password.")
    return get_merchant(conn, row["id"])


MERCHANT_COLUMNS = "id, email, name, category, location_note, map_x, map_y, is_open"


def get_merchant(conn, merchant_id):
    row = conn.execute(f"SELECT {MERCHANT_COLUMNS} FROM merchants WHERE id = ?", (merchant_id,)).fetchone()
    if not row:
        raise RuleError("Merchant not found.")
    return dict(row, is_open=bool(row["is_open"]))


def list_merchants(conn):
    rows = conn.execute(f"SELECT {MERCHANT_COLUMNS} FROM merchants ORDER BY id").fetchall()
    return [dict(r, is_open=bool(r["is_open"])) for r in rows]


def _clean_map_coord(value):
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        n = int(str(value).strip())
    except ValueError:
        raise RuleError("Map column and row must be whole numbers.")
    if not 0 <= n <= MAP_GRID_MAX:
        raise RuleError(f"Map column and row must be between 0 and {MAP_GRID_MAX}.")
    return n


def update_stall(conn, merchant_id, name, category, location_note, map_x, map_y):
    name = clean_text(name, "Stall name")
    category = clean_text(category, "Category", 30)
    location_note = (location_note or "").strip()[:100]
    x, y = _clean_map_coord(map_x), _clean_map_coord(map_y)
    if (x is None) != (y is None):
        raise RuleError("Fill in both the map column and the map row, or leave both empty.")
    if x is not None and conn.execute(
            "SELECT 1 FROM merchants WHERE map_x = ? AND map_y = ? AND id != ?", (x, y, merchant_id)).fetchone():
        raise RuleError("Another stall already uses that map spot. Pick a different column or row.")
    conn.execute("UPDATE merchants SET name = ?, category = ?, location_note = ?, map_x = ?, map_y = ? WHERE id = ?",
                 (name, category, location_note, x, y, merchant_id))
    conn.commit()


def merchant_set_open(conn, merchant_id, is_open):
    conn.execute("UPDATE merchants SET is_open = ? WHERE id = ?", (1 if is_open else 0, merchant_id))
    conn.commit()


# ---- Products ------------------------------------------------------------------
def get_groups(conn, item_id):
    """Variation groups of a product, each with its options."""
    groups = [dict(g) for g in conn.execute(
        "SELECT id, name, kind FROM variation_groups WHERE menu_item_id = ? ORDER BY id", (item_id,)).fetchall()]
    for g in groups:
        g["options"] = [dict(o) for o in conn.execute(
            "SELECT id, name, price_delta FROM variation_options WHERE group_id = ? ORDER BY id", (g["id"],)).fetchall()]
    return groups


def get_menu(conn, merchant_id):
    """Products a stall currently sells (removed ones are hidden), each with its variation groups."""
    rows = conn.execute(
        "SELECT id, name, price, category, available FROM menu_items WHERE merchant_id = ? AND removed = 0 ORDER BY id",
        (merchant_id,)).fetchall()
    items = [dict(r, available=bool(r["available"])) for r in rows]
    for item in items:
        item["groups"] = get_groups(conn, item["id"])
    return items


def get_product(conn, merchant_id, item_id):
    """One product, only if it belongs to this merchant and was not removed."""
    row = conn.execute(
        "SELECT id, name, price, category, available FROM menu_items WHERE id = ? AND merchant_id = ? AND removed = 0",
        (item_id, merchant_id)).fetchone()
    if not row:
        raise RuleError("Product not found.")
    item = dict(row, available=bool(row["available"]))
    item["groups"] = get_groups(conn, item_id)
    return item


def add_product(conn, merchant_id, name, price, category):
    name = clean_text(name, "Product name")
    category = clean_text(category, "Category", 30)
    price = clean_money(price, "Price")
    cur = conn.execute("INSERT INTO menu_items (merchant_id, name, price, category) VALUES (?,?,?,?)",
                       (merchant_id, name, price, category))
    conn.commit()
    return cur.lastrowid


def update_product(conn, merchant_id, item_id, name, price, category):
    get_product(conn, merchant_id, item_id)       # checks ownership
    name = clean_text(name, "Product name")
    category = clean_text(category, "Category", 30)
    price = clean_money(price, "Price")
    conn.execute("UPDATE menu_items SET name = ?, price = ?, category = ? WHERE id = ?", (name, price, category, item_id))
    conn.commit()


def remove_product(conn, merchant_id, item_id):
    """'Delete' = hide. The row stays so old orders and reports still work."""
    get_product(conn, merchant_id, item_id)
    conn.execute("UPDATE menu_items SET removed = 1, available = 0 WHERE id = ?", (item_id,))
    conn.commit()


def merchant_set_availability(conn, merchant_id, item_id, available):
    get_product(conn, merchant_id, item_id)
    conn.execute("UPDATE menu_items SET available = ? WHERE id = ?", (1 if available else 0, item_id))
    conn.commit()


# ---- Variations ------------------------------------------------------------------
def add_group(conn, merchant_id, item_id, name, kind):
    get_product(conn, merchant_id, item_id)
    name = clean_text(name, "Group name", 40)
    if kind not in ("single", "multiple"):
        raise RuleError("Choose whether students pick one option or any number.")
    count = conn.execute("SELECT COUNT(*) FROM variation_groups WHERE menu_item_id = ?", (item_id,)).fetchone()[0]
    if count >= MAX_GROUPS_PER_ITEM:
        raise RuleError(f"A product can have at most {MAX_GROUPS_PER_ITEM} variation groups.")
    conn.execute("INSERT INTO variation_groups (menu_item_id, name, kind) VALUES (?,?,?)", (item_id, name, kind))
    conn.commit()


def _owned_group(conn, merchant_id, group_id):
    row = conn.execute(
        "SELECT g.id, g.menu_item_id FROM variation_groups g JOIN menu_items m ON m.id = g.menu_item_id "
        "WHERE g.id = ? AND m.merchant_id = ? AND m.removed = 0", (group_id, merchant_id)).fetchone()
    if not row:
        raise RuleError("Variation group not found.")
    return row


def item_of_group(conn, merchant_id, group_id):
    """The product a variation group belongs to (only if it is this merchant's)."""
    return _owned_group(conn, merchant_id, group_id)["menu_item_id"]


def delete_group(conn, merchant_id, group_id):
    """Returns the product id so the page can go back to it."""
    item_id = _owned_group(conn, merchant_id, group_id)["menu_item_id"]
    conn.execute("DELETE FROM variation_groups WHERE id = ?", (group_id,))     # its options go too (ON DELETE CASCADE)
    conn.commit()
    return item_id


def add_option(conn, merchant_id, group_id, name, price_delta):
    item_id = _owned_group(conn, merchant_id, group_id)["menu_item_id"]
    name = clean_text(name, "Option name", 40)
    price_delta = clean_money(price_delta if str(price_delta).strip() else "0", "Extra price", allow_zero=True)
    count = conn.execute("SELECT COUNT(*) FROM variation_options WHERE group_id = ?", (group_id,)).fetchone()[0]
    if count >= MAX_OPTIONS_PER_GROUP:
        raise RuleError(f"A group can have at most {MAX_OPTIONS_PER_GROUP} options.")
    conn.execute("INSERT INTO variation_options (group_id, name, price_delta) VALUES (?,?,?)", (group_id, name, price_delta))
    conn.commit()
    return item_id


def delete_option(conn, merchant_id, option_id):
    row = conn.execute(
        "SELECT o.id, g.menu_item_id FROM variation_options o JOIN variation_groups g ON g.id = o.group_id "
        "JOIN menu_items m ON m.id = g.menu_item_id WHERE o.id = ? AND m.merchant_id = ? AND m.removed = 0",
        (option_id, merchant_id)).fetchone()
    if not row:
        raise RuleError("Option not found.")
    conn.execute("DELETE FROM variation_options WHERE id = ?", (option_id,))
    conn.commit()
    return row["menu_item_id"]


def check_option_ids(conn, item_id, option_ids):
    """Check a student's chosen options for a product and return them sorted and de-duplicated.

    Rules: every option must belong to this product, and every 'single' group (that has options)
    needs exactly one choice. Used when adding to the cart AND again at checkout, because a merchant
    may have changed the product in between.
    """
    ids = sorted(set(option_ids))
    groups = conn.execute("SELECT id, name, kind FROM variation_groups WHERE menu_item_id = ? ORDER BY id", (item_id,)).fetchall()
    group_of = {r["id"]: r["group_id"] for r in conn.execute(
        "SELECT o.id, o.group_id FROM variation_options o JOIN variation_groups g ON g.id = o.group_id "
        "WHERE g.menu_item_id = ?", (item_id,)).fetchall()}
    if any(i not in group_of for i in ids):
        raise RuleError("One of your choices is no longer available. Please choose again.")
    for g in groups:
        has_options = any(gid == g["id"] for gid in group_of.values())
        picked = sum(1 for i in ids if group_of[i] == g["id"])
        if g["kind"] == "single" and has_options and picked != 1:
            raise RuleError(f"Please choose one option for '{g['name']}'." if picked == 0
                            else f"Please choose only one option for '{g['name']}'.")
    return ids


def price_line(conn, item_id, base_price, option_ids):
    """Return (options_text, unit_price) for a product with the chosen options. Prices come from the database."""
    if not option_ids:
        return "", base_price
    marks = ",".join("?" * len(option_ids))
    rows = conn.execute(
        f"SELECT o.name AS oname, o.price_delta, g.id AS gid, g.name AS gname FROM variation_options o "
        f"JOIN variation_groups g ON g.id = o.group_id WHERE o.id IN ({marks}) AND g.menu_item_id = ? "
        f"ORDER BY g.id, o.id", (*option_ids, item_id)).fetchall()
    if len(rows) != len(option_ids):
        raise RuleError("One of your choices is no longer available. Please choose again.")
    seen = {}
    for r in rows:
        seen.setdefault(r["gname"], []).append(r["oname"])
    parts = [f"{g}: {', '.join(names)}" for g, names in seen.items()]
    return "; ".join(parts), round(base_price + sum(r["price_delta"] for r in rows), 2)


# ---- Cart and orders -----------------------------------------------------------
def cart_lines(conn, lines):
    """Turn cart lines [{item_id, option_ids, qty}] into display lines with prices from the database.

    Returns (display_lines, total). A line whose product or option disappeared is marked with a
    'problem' message and left out of the total; checkout refuses until the student removes it.
    """
    display, total = [], 0.0
    for index, line in enumerate(lines):
        item = conn.execute("SELECT id, name, price, available, removed FROM menu_items WHERE id = ?",
                            (line["item_id"],)).fetchone()
        entry = {"index": index, "item_id": line["item_id"], "qty": line["qty"], "name": "Unknown item",
                 "options_text": "", "unit_price": 0.0, "subtotal": 0.0, "problem": ""}
        if not item or item["removed"]:
            entry["problem"] = "No longer on the menu. Please remove it."
        else:
            entry["name"] = item["name"]
            try:
                entry["options_text"], entry["unit_price"] = price_line(
                    conn, item["id"], item["price"], check_option_ids(conn, item["id"], line["option_ids"]))
                entry["subtotal"] = round(entry["unit_price"] * line["qty"], 2)
                if not item["available"]:
                    entry["problem"] = "Sold out. Please remove it."
            except RuleError as e:
                entry["unit_price"] = item["price"]
                entry["problem"] = str(e)
        if not entry["problem"]:
            total += entry["subtotal"]
        display.append(entry)
    return display, round(total, 2)


def order_to_dict(conn, row):
    items = conn.execute(
        "SELECT name, options_text, price, qty FROM order_items WHERE order_id = ? ORDER BY id", (row["id"],)).fetchall()
    merchant = conn.execute("SELECT name FROM merchants WHERE id = ?", (row["merchant_id"],)).fetchone()
    return {
        "id": row["id"], "merchant_id": row["merchant_id"],
        "merchant_name": merchant["name"] if merchant else "",
        "student_name": row["student_name"], "student_number": row["student_number"],
        "pickup_time": row["pickup_time"], "status": row["status"], "total": row["total"],
        "created_at": row["created_at"], "items": [dict(i) for i in items],
    }


def create_order(conn, student, merchant_id, pickup_time, lines):
    """Validate everything and save an order. `student` is the logged-in student; `lines` is the cart."""
    current = now()
    pickup_time = validate_pickup_time(pickup_time, current)
    if not lines:
        raise RuleError("Your cart is empty.")
    if len(lines) > MAX_ITEMS_PER_ORDER:
        raise RuleError(f"Too many different items (max {MAX_ITEMS_PER_ORDER}).")

    merchant = get_merchant(conn, merchant_id)
    if not merchant["is_open"]:
        raise RuleError(f"{merchant['name']} is not accepting orders right now.")

    checked, total = [], 0.0
    for line in lines:
        qty = line.get("qty")
        if isinstance(qty, bool) or not isinstance(qty, int) or qty < 1 or qty > MAX_QTY_PER_ITEM:
            raise RuleError(f"Quantity must be between 1 and {MAX_QTY_PER_ITEM}.")
        item = conn.execute(
            "SELECT id, merchant_id, name, price, available, removed FROM menu_items WHERE id = ?",
            (line.get("item_id"),)).fetchone()
        if not item or item["merchant_id"] != merchant_id:
            raise RuleError("An item in your cart does not belong to this merchant.")
        if item["removed"]:
            raise RuleError(f"'{item['name']}' is no longer on the menu. Please remove it from your cart.")
        if not item["available"]:
            raise RuleError(f"'{item['name']}' is sold out. Please remove it from your cart.")
        option_ids = check_option_ids(conn, item["id"], line.get("option_ids", []))
        options_text, unit_price = price_line(conn, item["id"], item["price"], option_ids)
        checked.append((item, options_text, unit_price, qty))
        total += unit_price * qty

    cur = conn.execute(
        "INSERT INTO orders (merchant_id, student_id, student_name, student_number, pickup_time, status, total, created_at) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (merchant_id, student["id"], student["name"], student["student_number"], pickup_time, "pending",
         round(total, 2), current.strftime("%Y-%m-%d %H:%M:%S")))
    order_id = cur.lastrowid
    conn.executemany(
        "INSERT INTO order_items (order_id, menu_item_id, name, options_text, price, qty) VALUES (?,?,?,?,?,?)",
        [(order_id, it["id"], it["name"], text, price, qty) for it, text, price, qty in checked])
    conn.commit()
    return order_to_dict(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())


def student_orders(conn, student_id):
    rows = conn.execute("SELECT * FROM orders WHERE student_id = ? ORDER BY id DESC", (student_id,)).fetchall()
    return [order_to_dict(conn, r) for r in rows]


def student_cancel(conn, order_id, student_id):
    """A student may cancel only their own order, and only while it is still pending."""
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row or row["student_id"] != student_id:
        raise RuleError("Order not found.")
    if row["status"] != "pending":
        raise RuleError("This order can no longer be cancelled because the merchant already started it.")
    conn.execute("UPDATE orders SET status = 'cancelled' WHERE id = ?", (order_id,))
    conn.commit()


# ---- Merchant order actions -----------------------------------------------------
def merchant_orders(conn, merchant_id):
    rows = conn.execute(
        "SELECT * FROM orders WHERE merchant_id = ? ORDER BY "
        "CASE status WHEN 'pending' THEN 0 WHEN 'preparing' THEN 1 WHEN 'ready' THEN 2 ELSE 3 END, "
        "pickup_time, id", (merchant_id,)).fetchall()
    return [order_to_dict(conn, r) for r in rows]


def merchant_set_status(conn, merchant_id, order_id, new_status):
    row = conn.execute("SELECT * FROM orders WHERE id = ? AND merchant_id = ?", (order_id, merchant_id)).fetchone()
    if not row:
        raise RuleError("Order not found.")
    if new_status not in MERCHANT_TRANSITIONS.get(row["status"], set()):
        raise RuleError(f"Cannot change an order from '{row['status']}' to '{new_status}'.")
    conn.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
    conn.commit()
