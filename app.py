"""CanteenGo (Flask version 2: accounts, product management, variations).

Run:   python3 app.py          then open http://localhost:5000
or:    flask --app app run --debug

Layout:
  app.py        routes: what each URL does (this file)
  services.py   business rules: validation, accounts, pricing, order status flow
  db.py         database connection and sample data
  templates/    HTML pages (Jinja)
  static/       CSS
"""
import os
from datetime import timedelta
from functools import wraps

from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for

import db
import services
from services import RuleError

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")   # signs the session cookie
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"     # stops other websites from submitting our forms for the user
app.config["DATABASE"] = db.DB_PATH

db.init_db(app.config["DATABASE"])   # creates tables and sample data if the database is empty


# ---- Database helpers ------------------------------------------------------
def get_db():
    """One database connection per request, closed automatically afterwards."""
    if "db" not in g:
        g.db = db.connect(app.config["DATABASE"])
    return g.db


@app.teardown_appcontext
def close_db(exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


# ---- Who is logged in ----------------------------------------------------------
def current_student():
    """The logged-in student (a dict) or None. Looked up once per request."""
    if "student" not in g:
        g.student = None
        if session.get("student_id"):
            g.student = services.get_student(get_db(), session["student_id"])
            if g.student is None:
                session.pop("student_id", None)
    return g.student


def current_merchant():
    """The logged-in merchant (a dict) or None."""
    if "merchant" not in g:
        g.merchant = None
        if session.get("merchant_id"):
            try:
                g.merchant = services.get_merchant(get_db(), session["merchant_id"])
            except RuleError:
                session.pop("merchant_id", None)
    return g.merchant


def safe_next():
    """Where to go after logging in. Only same-site paths are allowed (blocks redirects to other websites)."""
    target = request.values.get("next", "")
    if target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return ""


def student_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_student() is None:
            flash("Please log in to continue.", "error")
            back = request.full_path.rstrip("?") if request.method == "GET" else url_for("cart")
            return redirect(url_for("student_login", next=back))
        return view(*args, **kwargs)
    return wrapper


def merchant_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_merchant() is None:
            flash("Please log in as a merchant.", "error")
            return redirect(url_for("merchant_login"))
        return view(*args, **kwargs)
    return wrapper


def int_field(name):
    """Read a whole-number form field or stop with a 400 error."""
    try:
        return int(request.form[name])
    except (KeyError, ValueError):
        abort(400)


def rule_or_flash(action, *args, success=None, **kwargs):
    """Run a services function; show its error (or a success message) as a flash message.
    Returns (ok, result)."""
    try:
        result = action(get_db(), *args, **kwargs)
    except RuleError as e:
        flash(str(e), "error")
        return False, None
    if success:
        flash(success)
    return True, result


@app.context_processor
def inject_globals():
    _, lines = get_cart()
    merchant = current_merchant()
    return {"cart_count": sum(line["qty"] for line in lines), "current_student": current_student(),
            "current_merchant_name": merchant["name"] if merchant else None}


# ---- Cart (kept in the browser session) ---------------------------------------
def get_cart():
    """Returns (merchant_id, lines). A line is {"item_id": int, "option_ids": [int], "qty": int}."""
    cart = session.get("cart") or {"merchant_id": None, "lines": []}
    return cart["merchant_id"], cart["lines"]


def save_cart(merchant_id, lines):
    session["cart"] = {"merchant_id": merchant_id, "lines": lines}


# ---- Student accounts -------------------------------------------------------------
@app.route("/signup", methods=["GET", "POST"])
def student_signup():
    if request.method == "POST":
        ok, student = rule_or_flash(
            services.create_student, request.form.get("student_number"), request.form.get("name"),
            request.form.get("email"), request.form.get("password"), request.form.get("confirm"),
            success="Account created. Welcome!")
        if ok:
            session["student_id"] = student["id"]
            return redirect(safe_next() or url_for("map_page"))
    return render_template("student_signup.html", next=safe_next(), form=request.form,
                           email_domain=services.allowed_email_domain())


@app.route("/login", methods=["GET", "POST"])
def student_login():
    if request.method == "POST":
        ok, student = rule_or_flash(services.check_student_login, request.form.get("email"), request.form.get("password"))
        if ok:
            session["student_id"] = student["id"]
            return redirect(safe_next() or url_for("map_page"))
    return render_template("student_login.html", next=safe_next(), form=request.form)


@app.route("/logout")
def student_logout():
    session.pop("student_id", None)
    flash("You are logged out.")
    return redirect(url_for("map_page"))


# ---- Student pages -----------------------------------------------------------
@app.route("/")
def map_page():
    merchants = services.list_merchants(get_db())
    placed = [m for m in merchants if m["map_x"] is not None]
    unplaced = [m for m in merchants if m["map_x"] is None]
    if placed:
        max_x = max(m["map_x"] for m in placed) + 1
        max_y = max(m["map_y"] for m in placed) + 1
        for m in placed:   # position on the map as a percentage
            m["left"] = m["map_x"] / max_x * 100
            m["top"] = m["map_y"] / max_y * 100
    return render_template("map.html", placed=placed, unplaced=unplaced)


@app.route("/menu")
def stall_list():
    return render_template("stalls.html", merchants=services.list_merchants(get_db()))


@app.route("/menu/<int:merchant_id>")
def menu(merchant_id):
    conn = get_db()
    try:
        merchant = services.get_merchant(conn, merchant_id)
    except RuleError:
        abort(404)
    cart_merchant, lines = get_cart()
    return render_template("menu.html", merchant=merchant, items=services.get_menu(conn, merchant_id),
                           other_stall_in_cart=bool(lines) and cart_merchant != merchant_id)


@app.route("/cart/add", methods=["POST"])
def cart_add():
    conn = get_db()
    item_id = int_field("menu_item_id")
    item = conn.execute("SELECT id, merchant_id, name, available, removed FROM menu_items WHERE id = ?", (item_id,)).fetchone()
    if not item or item["removed"]:
        abort(404)
    menu_url = url_for("menu", merchant_id=item["merchant_id"])
    merchant = services.get_merchant(conn, item["merchant_id"])
    if not item["available"] or not merchant["is_open"]:
        flash("That item is not available right now.", "error")
        return redirect(menu_url)

    # Read the chosen options: one form field per variation group, "group_<id>"
    chosen = []
    for group in services.get_groups(conn, item_id):
        try:
            chosen += [int(v) for v in request.form.getlist(f"group_{group['id']}")]
        except ValueError:
            abort(400)
    try:
        option_ids = services.check_option_ids(conn, item_id, chosen)
    except RuleError as e:
        flash(str(e), "error")
        return redirect(menu_url)

    cart_merchant, lines = get_cart()
    if cart_merchant != item["merchant_id"]:
        lines = []                                   # one stall per order: start a fresh cart
    for line in lines:                               # same product + same options = add to the quantity
        if line["item_id"] == item_id and line["option_ids"] == option_ids:
            if line["qty"] >= services.MAX_QTY_PER_ITEM:
                flash(f"Maximum {services.MAX_QTY_PER_ITEM} of one item.", "error")
                return redirect(menu_url)
            line["qty"] += 1
            break
    else:
        if len(lines) >= services.MAX_ITEMS_PER_ORDER:
            flash(f"Your cart is full (max {services.MAX_ITEMS_PER_ORDER} different items).", "error")
            return redirect(menu_url)
        lines.append({"item_id": item_id, "option_ids": option_ids, "qty": 1})
    save_cart(item["merchant_id"], lines)
    flash(f"Added {item['name']}.")
    return redirect(menu_url)


@app.route("/cart")
def cart():
    merchant_id, lines = get_cart()
    if not lines:
        return render_template("cart.html", display=[], total=0, merchant=None)
    conn = get_db()
    display, total = services.cart_lines(conn, lines)
    return render_template("cart.html", display=display, total=total, merchant=services.get_merchant(conn, merchant_id),
                           has_problem=any(d["problem"] for d in display), suggested_time=_suggested_time())


def _suggested_time():
    return (services.now() + timedelta(minutes=20)).strftime("%H:%M")


@app.route("/cart/update", methods=["POST"])
def cart_update():
    index = int_field("index")
    action = request.form.get("action")
    merchant_id, lines = get_cart()
    if 0 <= index < len(lines):
        line = lines[index]
        if action == "inc":
            line["qty"] = min(line["qty"] + 1, services.MAX_QTY_PER_ITEM)
        elif action == "dec":
            line["qty"] -= 1
        if action == "remove" or line["qty"] <= 0:
            del lines[index]
        save_cart(merchant_id, lines)
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
@student_required
def checkout():
    merchant_id, lines = get_cart()
    ok, _ = rule_or_flash(services.create_order, current_student(), merchant_id,
                          request.form.get("pickup_time", ""), lines, success="Order placed!")
    if not ok:
        return redirect(url_for("cart"))
    session.pop("cart", None)
    return redirect(url_for("my_orders"))


@app.route("/orders")
@student_required
def my_orders():
    return render_template("orders.html", orders=services.student_orders(get_db(), current_student()["id"]))


@app.route("/orders/<int:order_id>/cancel", methods=["POST"])
@student_required
def cancel_order(order_id):
    rule_or_flash(services.student_cancel, order_id, current_student()["id"], success="Order cancelled.")
    return redirect(url_for("my_orders"))


# ---- Merchant accounts -----------------------------------------------------------
@app.route("/merchant/signup", methods=["GET", "POST"])
def merchant_signup():
    if request.method == "POST":
        ok, merchant = rule_or_flash(
            services.create_merchant, request.form.get("email"), request.form.get("password"),
            request.form.get("confirm"), request.form.get("stall_name"), request.form.get("category"),
            request.form.get("location_note"), request.form.get("signup_code"),
            success="Stall created. Add your products next, and set your map spot in Stall settings.")
        if ok:
            session["merchant_id"] = merchant["id"]
            return redirect(url_for("merchant_products"))
    return render_template("merchant_signup.html", form=request.form)


@app.route("/merchant/login", methods=["GET", "POST"])
def merchant_login():
    if request.method == "POST":
        ok, merchant = rule_or_flash(services.check_merchant_login, request.form.get("email"), request.form.get("password"))
        if ok:
            session["merchant_id"] = merchant["id"]
            return redirect(url_for("merchant_dashboard"))
    return render_template("merchant_login.html", form=request.form)


@app.route("/merchant/logout")
def merchant_logout():
    session.pop("merchant_id", None)
    return redirect(url_for("merchant_login"))


# ---- Merchant: orders ----------------------------------------------------------------
# Buttons shown for each order status: (new status, label, css class)
NEXT_STEPS = {
    "pending": [("preparing", "Start preparing", ""), ("cancelled", "Cancel (unavailable)", "danger")],
    "preparing": [("ready", "Mark ready", ""), ("cancelled", "Cancel (unavailable)", "danger")],
    "ready": [("completed", "Picked up & paid", "")],
}


@app.route("/merchant")
@merchant_required
def merchant_dashboard():
    merchant = current_merchant()
    return render_template("merchant_dashboard.html", merchant=merchant, next_steps=NEXT_STEPS,
                           orders=services.merchant_orders(get_db(), merchant["id"]))


@app.route("/merchant/orders/<int:order_id>/status", methods=["POST"])
@merchant_required
def merchant_order_status(order_id):
    rule_or_flash(services.merchant_set_status, current_merchant()["id"], order_id, request.form.get("status", ""))
    return redirect(url_for("merchant_dashboard"))


@app.route("/merchant/open", methods=["POST"])
@merchant_required
def merchant_open():
    services.merchant_set_open(get_db(), current_merchant()["id"], request.form.get("is_open") == "1")
    return redirect(url_for("merchant_dashboard"))


# ---- Merchant: stall settings ---------------------------------------------------------
@app.route("/merchant/settings", methods=["GET", "POST"])
@merchant_required
def merchant_settings():
    merchant = current_merchant()
    if request.method == "POST":
        ok, _ = rule_or_flash(services.update_stall, merchant["id"], request.form.get("name"),
                              request.form.get("category"), request.form.get("location_note"),
                              request.form.get("map_x"), request.form.get("map_y"), success="Stall details saved.")
        if ok:
            return redirect(url_for("merchant_settings"))
        merchant = {**merchant, "name": request.form.get("name", ""), "category": request.form.get("category", ""),
                    "location_note": request.form.get("location_note", ""),
                    "map_x": request.form.get("map_x", ""), "map_y": request.form.get("map_y", "")}
    return render_template("merchant_settings.html", merchant=merchant, grid_max=services.MAP_GRID_MAX)


# ---- Merchant: products ---------------------------------------------------------------
@app.route("/merchant/products")
@merchant_required
def merchant_products():
    return render_template("merchant_products.html", merchant=current_merchant(),
                           items=services.get_menu(get_db(), current_merchant()["id"]))


@app.route("/merchant/products/add", methods=["POST"])
@merchant_required
def merchant_product_add():
    ok, item_id = rule_or_flash(services.add_product, current_merchant()["id"], request.form.get("name"),
                                request.form.get("price"), request.form.get("category"),
                                success="Product added. You can now add variations to it.")
    return redirect(url_for("merchant_product_edit", item_id=item_id) if ok else url_for("merchant_products"))


@app.route("/merchant/products/<int:item_id>", methods=["GET", "POST"])
@merchant_required
def merchant_product_edit(item_id):
    conn, mid = get_db(), current_merchant()["id"]
    if request.method == "POST":
        ok, _ = rule_or_flash(services.update_product, mid, item_id, request.form.get("name"),
                              request.form.get("price"), request.form.get("category"), success="Product saved.")
        return redirect(url_for("merchant_product_edit", item_id=item_id))
    try:
        item = services.get_product(conn, mid, item_id)
    except RuleError:
        abort(404)
    return render_template("merchant_product_edit.html", merchant=current_merchant(), item=item,
                           max_groups=services.MAX_GROUPS_PER_ITEM, max_options=services.MAX_OPTIONS_PER_GROUP)


@app.route("/merchant/products/<int:item_id>/remove", methods=["POST"])
@merchant_required
def merchant_product_remove(item_id):
    ok, _ = rule_or_flash(services.remove_product, current_merchant()["id"], item_id, success="Product removed from your menu.")
    return redirect(url_for("merchant_products"))


@app.route("/merchant/products/<int:item_id>/availability", methods=["POST"])
@merchant_required
def merchant_product_availability(item_id):
    rule_or_flash(services.merchant_set_availability, current_merchant()["id"], item_id,
                  request.form.get("available") == "1")
    return redirect(url_for("merchant_products"))


# ---- Merchant: variations ---------------------------------------------------------------
@app.route("/merchant/products/<int:item_id>/groups/add", methods=["POST"])
@merchant_required
def merchant_group_add(item_id):
    rule_or_flash(services.add_group, current_merchant()["id"], item_id, request.form.get("name"),
                  request.form.get("kind"), success="Variation group added. Now add its options.")
    return redirect(url_for("merchant_product_edit", item_id=item_id))


def back_to_product_of_group(group_id):
    """Redirect to the product page that owns a variation group (or the product list if it isn't ours)."""
    try:
        item_id = services.item_of_group(get_db(), current_merchant()["id"], group_id)
    except RuleError:
        return redirect(url_for("merchant_products"))
    return redirect(url_for("merchant_product_edit", item_id=item_id))


@app.route("/merchant/groups/<int:group_id>/delete", methods=["POST"])
@merchant_required
def merchant_group_delete(group_id):
    ok, item_id = rule_or_flash(services.delete_group, current_merchant()["id"], group_id, success="Variation group deleted.")
    return redirect(url_for("merchant_product_edit", item_id=item_id) if ok else url_for("merchant_products"))


@app.route("/merchant/groups/<int:group_id>/options/add", methods=["POST"])
@merchant_required
def merchant_option_add(group_id):
    ok, item_id = rule_or_flash(services.add_option, current_merchant()["id"], group_id, request.form.get("name"),
                                request.form.get("price_delta", ""), success="Option added.")
    return redirect(url_for("merchant_product_edit", item_id=item_id)) if ok else back_to_product_of_group(group_id)


@app.route("/merchant/options/<int:option_id>/delete", methods=["POST"])
@merchant_required
def merchant_option_delete(option_id):
    ok, item_id = rule_or_flash(services.delete_option, current_merchant()["id"], option_id, success="Option deleted.")
    return redirect(url_for("merchant_product_edit", item_id=item_id) if ok else url_for("merchant_products"))


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", "5000")))
