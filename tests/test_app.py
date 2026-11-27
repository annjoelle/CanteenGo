"""Automated tests for CanteenGo (Flask version 2).

Run from the project folder:   python3 -m unittest discover -s tests -v

Each test gets a fresh temporary database and a frozen clock (10:00 on 2026-11-26), so the tests
pass at any time of day. Test names TC01... are meant to be copied into QA's test-case table.

Sample data used by the tests (see db.py): stall 1 = stall1@example.com / canteen123 sells item 1
(Chicken Adobo, 65, with an optional "Extra rice" +15); stall 3 sells item 8 (Milk Tea, 55, with a required
"Size" Regular/Large +10 and optional "Add-ons" Pearls +10 / Nata de coco +10).
"""
import os
import sys
import tempfile
import unittest
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db  # noqa: E402
import services  # noqa: E402
from app import app  # noqa: E402
from services import RuleError  # noqa: E402

FROZEN_NOW = datetime(2026, 11, 26, 10, 0)
MARIA = dict(student_number="2024-0001", name="Maria Santos", email="maria@example.com",
             password="password123", confirm="password123")
JUAN = dict(student_number="2024-0002", name="Juan Cruz", email="juan@example.com",
            password="password123", confirm="password123")
MILK_TEA = 8
ADOBO = 1


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        app.config.update(DATABASE=self.db_path, TESTING=True)
        db.init_db(self.db_path, reset=True)
        self._real_now = services.now
        services.now = lambda: FROZEN_NOW
        # Faster password hashing in tests only (the real app uses Werkzeug's strong default)
        self._real_hash = services.generate_password_hash
        fast = lambda pw: self._real_hash(pw, method="pbkdf2:sha256:1000")
        services.generate_password_hash = db.generate_password_hash = fast
        self._env = {k: os.environ.get(k) for k in ("ALLOWED_EMAIL_DOMAIN", "MERCHANT_SIGNUP_CODE")}
        os.environ.pop("ALLOWED_EMAIL_DOMAIN", None)
        os.environ.pop("MERCHANT_SIGNUP_CODE", None)
        self.student = app.test_client()     # each client has its own cookies, like a separate browser
        self.merchant = app.test_client()

    def tearDown(self):
        services.now = self._real_now
        services.generate_password_hash = db.generate_password_hash = self._real_hash
        for k, v in self._env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    # -- database helpers
    def query(self, sql, params=()):
        conn = db.connect(self.db_path)
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def order_status(self, order_id):
        return self.query("SELECT status FROM orders WHERE id = ?", (order_id,))[0]["status"]

    def order_count(self):
        return self.query("SELECT COUNT(*) AS n FROM orders")[0]["n"]

    def option_id(self, item_id, group_name, option_name):
        return self.query(
            "SELECT o.id FROM variation_options o JOIN variation_groups g ON g.id = o.group_id "
            "WHERE g.menu_item_id = ? AND g.name = ? AND o.name = ?", (item_id, group_name, option_name))[0]["id"]

    def group_id(self, item_id, group_name):
        return self.query("SELECT id FROM variation_groups WHERE menu_item_id = ? AND name = ?",
                          (item_id, group_name))[0]["id"]

    # -- action helpers
    def signup(self, client=None, **over):
        data = {**MARIA, **over}
        return (client or self.student).post("/signup", data=data, follow_redirects=True)

    def login_student(self, client=None, **over):
        data = {"email": MARIA["email"], "password": MARIA["password"], **over}
        return (client or self.student).post("/login", data=data, follow_redirects=True)

    def login_merchant(self, n=1, password="canteen123", client=None):
        return (client or self.merchant).post("/merchant/login", follow_redirects=True,
                                              data={"email": f"stall{n}@example.com", "password": password})

    def add_to_cart(self, item_id=ADOBO, choices=(), client=None):
        """choices = [(group name, option name), ...]"""
        data = {"menu_item_id": item_id}
        for group_name, option_name in choices:
            data.setdefault(f"group_{self.group_id(item_id, group_name)}", []).append(
                self.option_id(item_id, group_name, option_name))
        return (client or self.student).post("/cart/add", data=data, follow_redirects=True)

    def checkout(self, pickup="12:00", client=None):
        return (client or self.student).post("/checkout", data={"pickup_time": pickup}, follow_redirects=True)

    def place_order(self, item_id=ADOBO, times=2, choices=(), pickup="12:00", account=MARIA, client=None):
        """Sign up (if needed), fill the cart and check out. Returns the page the student lands on."""
        client = client or self.student
        if "student_id" not in self.session_of(client):
            self.signup(client, **account)
        for _ in range(times):
            self.add_to_cart(item_id, choices, client)
        return self.checkout(pickup, client)

    def session_of(self, client):
        with client.session_transaction() as sess:
            return dict(sess)

    def set_status(self, order_id, status):
        return self.merchant.post(f"/merchant/orders/{order_id}/status", data={"status": status}, follow_redirects=True)


# ===================================================================== pages, menu, map
class TestMenuAndMap(BaseTest):
    def test_TC01_map_shows_all_placed_stalls(self):
        page = self.student.get("/").get_data(as_text=True)
        for name in ["Aling Nena&#39;s Rice Meals", "Snack Corner", "Brew &amp; Go", "Noodle House", "Sweet Tooth"]:
            self.assertIn(name, page)

    def test_TC02_menu_for_merchant(self):
        page = self.student.get("/menu/1").get_data(as_text=True)
        self.assertIn("Chicken Adobo with Rice", page)
        self.assertIn("₱65.00", page)

    def test_TC03_unknown_merchant_menu_404(self):
        self.assertEqual(self.student.get("/menu/999").status_code, 404)

    def test_TC04_all_pages_load(self):
        for path in ["/", "/menu", "/menu/1", "/cart", "/login", "/signup", "/merchant/login", "/merchant/signup"]:
            self.assertEqual(self.student.get(path).status_code, 200, msg=path)

    def test_TC05_path_traversal_blocked(self):
        self.assertEqual(self.student.get("/static/..%2fapp.py").status_code, 404)

    def test_TC06_malformed_form_gives_400(self):
        self.assertEqual(self.student.post("/cart/add", data={"menu_item_id": "abc"}).status_code, 400)
        self.assertEqual(self.student.post("/cart/add", data={}).status_code, 400)
        self.assertEqual(self.student.post("/cart/add", data={"menu_item_id": ADOBO, f"group_{self.group_id(ADOBO, 'Extra rice')}": "x"}).status_code, 400)


class TestPickupValidation(unittest.TestCase):
    NOW = datetime(2026, 11, 26, 10, 0)

    def test_TC07_valid_time_accepted(self):
        self.assertEqual(services.validate_pickup_time("12:30", self.NOW), "12:30")

    def test_TC08_bad_format_rejected(self):
        for bad in ["noon", "25:00", "12:60", "1230", "", None, 1230]:
            with self.assertRaises(RuleError, msg=repr(bad)):
                services.validate_pickup_time(bad, self.NOW)

    def test_TC09_outside_canteen_hours_rejected(self):
        for bad in ["06:59", "18:01", "23:00"]:
            with self.assertRaises(RuleError, msg=bad):
                services.validate_pickup_time(bad, self.NOW)

    def test_TC10_too_soon_or_past_rejected(self):
        for bad in ["09:00", "10:05"]:
            with self.assertRaises(RuleError, msg=bad):
                services.validate_pickup_time(bad, self.NOW)
        self.assertEqual(services.validate_pickup_time("10:10", self.NOW), "10:10")  # boundary: exactly 10 minutes


# ===================================================================== student accounts
class TestStudentAccounts(BaseTest):
    def test_TC11_signup_creates_account_and_logs_in(self):
        page = self.signup().get_data(as_text=True)
        self.assertIn("Account created", page)
        self.assertIn("Maria Santos", page)                       # name shown in the navigation bar
        self.assertEqual(len(self.query("SELECT id FROM students")), 1)

    def test_TC12_password_is_stored_hashed(self):
        self.signup()
        stored = self.query("SELECT password_hash FROM students")[0]["password_hash"]
        self.assertNotIn("password123", stored)
        self.assertTrue(stored.startswith(("scrypt:", "pbkdf2:")))

    def test_TC13_duplicate_email_rejected(self):
        self.signup()
        page = self.signup(app.test_client(), student_number="2024-0099").get_data(as_text=True)
        self.assertIn("email is already registered", page)
        self.assertEqual(len(self.query("SELECT id FROM students")), 1)

    def test_TC14_duplicate_student_number_rejected_ignoring_case(self):
        self.signup(student_number="ab-123")
        page = self.signup(app.test_client(), student_number="AB-123", email="other@example.com").get_data(as_text=True)
        self.assertIn("student number is already registered", page)

    def test_TC15_weak_or_mismatched_password_rejected(self):
        self.assertIn("at least 8", self.signup(password="short", confirm="short").get_data(as_text=True))
        self.assertIn("do not match", self.signup(confirm="different123").get_data(as_text=True))
        self.assertEqual(len(self.query("SELECT id FROM students")), 0)

    def test_TC16_invalid_email_or_student_number_rejected(self):
        for bad in ["nope", "a@b", "a b@c.com", ""]:
            self.signup(email=bad)
        for bad in ["12", "ab cd", "x" * 21, "<script>"]:
            self.signup(student_number=bad)
        self.assertEqual(len(self.query("SELECT id FROM students")), 0)

    def test_TC17_email_domain_restriction(self):
        os.environ["ALLOWED_EMAIL_DOMAIN"] = "university.edu.ph"
        self.assertIn("@university.edu.ph", self.signup().get_data(as_text=True))
        self.assertEqual(len(self.query("SELECT id FROM students")), 0)
        self.signup(email="maria@university.edu.ph")
        self.assertEqual(len(self.query("SELECT id FROM students")), 1)

    def test_TC18_login_logout(self):
        self.signup()
        self.student.get("/logout")
        self.assertNotIn("student_id", self.session_of(self.student))
        page = self.login_student().get_data(as_text=True)
        self.assertIn("Maria Santos", page)
        self.assertIn("student_id", self.session_of(self.student))

    def test_TC19_wrong_password_or_unknown_email_rejected_with_same_message(self):
        self.signup()
        other = app.test_client()
        a = self.login_student(other, password="wrongpass1").get_data(as_text=True)
        b = self.login_student(other, email="nobody@example.com").get_data(as_text=True)
        self.assertIn("Wrong email or password", a)
        self.assertIn("Wrong email or password", b)
        self.assertNotIn("student_id", self.session_of(other))

    def test_TC20_my_orders_requires_login(self):
        response = self.student.get("/orders")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_TC21_checkout_requires_login_and_cart_is_kept(self):
        self.add_to_cart()
        response = self.student.post("/checkout", data={"pickup_time": "12:00"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.order_count(), 0)
        self.assertIn("Chicken Adobo", self.student.get("/cart").get_data(as_text=True))   # cart still there
        self.assertIn("Log in to place your order", self.student.get("/cart").get_data(as_text=True))

    def test_TC22_login_redirects_back_but_never_to_another_website(self):
        self.signup()
        self.student.get("/logout")
        r = self.student.post("/login", data={"email": MARIA["email"], "password": MARIA["password"], "next": "/cart"})
        self.assertTrue(r.headers["Location"].endswith("/cart"))
        self.student.get("/logout")
        for evil in ["http://evil.example/", "//evil.example/", "/\\evil.example"]:
            r = self.student.post("/login", data={"email": MARIA["email"], "password": MARIA["password"], "next": evil})
            self.assertNotIn("evil", r.headers["Location"], msg=evil)
            self.student.get("/logout")


# ===================================================================== placing orders
class TestOrders(BaseTest):
    def test_TC23_place_valid_order(self):
        page = self.place_order().get_data(as_text=True)
        self.assertIn("Order placed!", page)
        row = self.query("SELECT status, total, student_name, student_number FROM orders")[0]
        self.assertEqual((row["status"], row["total"]), ("pending", 130.0))     # 2 x 65
        self.assertEqual((row["student_name"], row["student_number"]), ("Maria Santos", "2024-0001"))

    def test_TC24_browser_cannot_set_price(self):
        self.signup()
        self.student.post("/cart/add", data={"menu_item_id": ADOBO, "price": 0})
        self.checkout()
        self.assertEqual(self.query("SELECT total FROM orders")[0]["total"], 65.0)

    def test_TC25_empty_cart_rejected(self):
        self.signup()
        self.assertIn("Your cart is empty", self.checkout().get_data(as_text=True))
        self.assertEqual(self.order_count(), 0)

    def test_TC26_bad_pickup_time_rejected(self):
        self.signup()
        self.add_to_cart()
        for bad in ["09:00", "23:00", "abc", ""]:
            self.checkout(bad)
        self.assertEqual(self.order_count(), 0)

    def test_TC27_bad_quantity_rejected(self):
        conn = db.connect(self.db_path)
        student = services.get_student(conn, services.create_student(conn, "2024-7", "A", "a@x.com", "password123", "password123")["id"])
        for q in [0, -1, 11, "2", 1.5, True]:
            with self.assertRaises(RuleError, msg=repr(q)):
                services.create_order(conn, student, 1, "12:00", [{"item_id": ADOBO, "option_ids": [], "qty": q}])
        conn.close()

    def test_TC28_item_from_other_merchant_or_unknown_item_rejected(self):
        conn = db.connect(self.db_path)
        student = services.create_student(conn, "2024-7", "A", "a@x.com", "password123", "password123")
        for item_id in (4, 9999):       # item 4 belongs to merchant 2
            with self.assertRaises(RuleError, msg=item_id):
                services.create_order(conn, student, 1, "12:00", [{"item_id": item_id, "option_ids": [], "qty": 1}])
        conn.close()

    def test_TC29_sold_out_item_rejected(self):
        self.login_merchant()
        self.merchant.post(f"/merchant/products/{ADOBO}/availability", data={"available": "0"})
        self.assertIn("not available", self.add_to_cart().get_data(as_text=True))
        conn = db.connect(self.db_path)
        student = services.create_student(conn, "2024-7", "A", "a@x.com", "password123", "password123")
        with self.assertRaises(RuleError):          # even if someone bypasses the button
            services.create_order(conn, student, 1, "12:00", [{"item_id": ADOBO, "option_ids": [], "qty": 1}])
        conn.close()

    def test_TC30_closed_merchant_rejects_orders(self):
        self.login_merchant()
        self.merchant.post("/merchant/open", data={"is_open": "0"})
        self.add_to_cart()
        self.assertEqual(self.session_of(self.student).get("cart"), None)
        conn = db.connect(self.db_path)
        student = services.create_student(conn, "2024-7", "A", "a@x.com", "password123", "password123")
        with self.assertRaises(RuleError):
            services.create_order(conn, student, 1, "12:00", [{"item_id": ADOBO, "option_ids": [], "qty": 1}])
        conn.close()

    def test_TC31_student_sees_only_own_orders(self):
        self.place_order(account=MARIA)
        juan = app.test_client()
        self.place_order(account=JUAN, client=juan)
        self.assertEqual(self.query("SELECT COUNT(*) AS n FROM orders")[0]["n"], 2)
        conn = db.connect(self.db_path)
        maria_id = self.query("SELECT id FROM students WHERE email = 'maria@example.com'")[0]["id"]
        self.assertEqual(len(services.student_orders(conn, maria_id)), 1)
        conn.close()

    def test_TC32_html_in_name_is_escaped_on_display(self):
        self.place_order(account={**MARIA, "name": "<b>x</b>"})
        self.login_merchant()
        page = self.merchant.get("/merchant").get_data(as_text=True)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", page)
        self.assertNotIn("<b>x</b>", page)

    def test_TC33_cart_quantity_buttons_and_limit(self):
        for _ in range(13):
            self.add_to_cart()
        page = self.student.get("/cart").get_data(as_text=True)
        self.assertIn("<span>10</span>", page)                       # capped at 10
        self.student.post("/cart/update", data={"index": 0, "action": "dec"})
        self.assertIn("<span>9</span>", self.student.get("/cart").get_data(as_text=True))
        self.student.post("/cart/update", data={"index": 0, "action": "remove"})
        self.assertIn("Your cart is empty", self.student.get("/cart").get_data(as_text=True))

    def test_TC34_cart_holds_one_stall_at_a_time(self):
        self.add_to_cart(ADOBO)
        self.add_to_cart(4)                                          # item 4 is another stall's
        lines = self.session_of(self.student)["cart"]["lines"]
        self.assertEqual([l["item_id"] for l in lines], [4])


class TestCancelAndStatus(BaseTest):
    def place(self):
        self.place_order()
        return self.query("SELECT id FROM orders")[0]["id"]

    def test_TC35_student_can_cancel_pending(self):
        oid = self.place()
        self.student.post(f"/orders/{oid}/cancel")
        self.assertEqual(self.order_status(oid), "cancelled")

    def test_TC36_student_cannot_cancel_after_preparing(self):
        oid = self.place()
        self.login_merchant()
        self.set_status(oid, "preparing")
        page = self.student.post(f"/orders/{oid}/cancel", follow_redirects=True).get_data(as_text=True)
        self.assertIn("can no longer be cancelled", page)
        self.assertEqual(self.order_status(oid), "preparing")

    def test_TC37_student_cannot_cancel_someone_elses_order(self):
        oid = self.place()
        juan = app.test_client()
        self.signup(juan, **JUAN)
        juan.post(f"/orders/{oid}/cancel")
        self.assertEqual(self.order_status(oid), "pending")

    def test_TC38_full_happy_path(self):
        oid = self.place()
        self.login_merchant()
        for status in ["preparing", "ready", "completed"]:
            self.set_status(oid, status)
            self.assertEqual(self.order_status(oid), status)
        self.assertIn("completed", self.student.get("/orders").get_data(as_text=True))

    def test_TC39_invalid_transition_rejected(self):
        oid = self.place()
        self.login_merchant()
        self.assertIn("Cannot change an order", self.set_status(oid, "completed").get_data(as_text=True))
        self.assertEqual(self.order_status(oid), "pending")

    def test_TC40_merchant_can_cancel_unavailable_order(self):
        oid = self.place()
        self.login_merchant()
        self.set_status(oid, "cancelled")
        self.assertEqual(self.order_status(oid), "cancelled")

    def test_TC41_merchant_cannot_touch_other_merchants_order(self):
        oid = self.place()               # belongs to stall 1
        self.login_merchant(2)
        self.set_status(oid, "preparing")
        self.assertEqual(self.order_status(oid), "pending")

    def test_TC42_merchant_sees_only_own_orders(self):
        self.place()
        self.login_merchant(2)
        page = self.merchant.get("/merchant").get_data(as_text=True)
        self.assertNotIn("Maria Santos", page)
        self.assertIn("No orders yet", page)


# ===================================================================== merchant accounts
class TestMerchantAccounts(BaseTest):
    SIGNUP = dict(stall_name="Lola's Halo-Halo", category="Desserts", location_note="Canteen 2",
                  email="lola@example.com", password="password123", confirm="password123",
                  signup_code="canteengo-merchant")

    def signup_merchant(self, client=None, **over):
        return (client or self.merchant).post("/merchant/signup", data={**self.SIGNUP, **over}, follow_redirects=True)

    def test_TC43_merchant_signup_creates_stall_and_logs_in(self):
        page = self.signup_merchant().get_data(as_text=True)
        self.assertIn("Stall created", page)
        self.assertEqual(len(self.query("SELECT id FROM merchants WHERE email = 'lola@example.com'")), 1)
        self.assertIn("Lola&#39;s Halo-Halo", self.student.get("/menu").get_data(as_text=True))   # stall shows up for students

    def test_TC44_wrong_signup_code_rejected(self):
        self.assertIn("Wrong merchant sign-up code", self.signup_merchant(signup_code="guess").get_data(as_text=True))
        self.assertEqual(len(self.query("SELECT id FROM merchants")), 5)

    def test_TC45_custom_signup_code_from_environment(self):
        os.environ["MERCHANT_SIGNUP_CODE"] = "secret-2026"
        self.signup_merchant()                                  # default code no longer works
        self.assertEqual(len(self.query("SELECT id FROM merchants")), 5)
        self.signup_merchant(signup_code="secret-2026")
        self.assertEqual(len(self.query("SELECT id FROM merchants")), 6)

    def test_TC46_duplicate_email_and_weak_password_rejected(self):
        self.assertIn("already registered", self.signup_merchant(email="stall1@example.com").get_data(as_text=True))
        self.assertIn("at least 8", self.signup_merchant(password="short", confirm="short").get_data(as_text=True))
        self.assertEqual(len(self.query("SELECT id FROM merchants")), 5)

    def test_TC47_merchant_login_with_email_and_password(self):
        page = self.login_merchant().get_data(as_text=True)
        self.assertIn("Aling Nena", page)
        self.assertIn("merchant_id", self.session_of(self.merchant))

    def test_TC48_wrong_password_rejected(self):
        page = self.login_merchant(password="nope12345").get_data(as_text=True)
        self.assertIn("Wrong email or password", page)
        self.assertNotIn("merchant_id", self.session_of(self.merchant))

    def test_TC49_merchant_pages_need_login(self):
        for path in ["/merchant", "/merchant/products", "/merchant/settings", f"/merchant/products/{ADOBO}"]:
            response = self.merchant.get(path)
            self.assertEqual(response.status_code, 302, msg=path)
            self.assertIn("/merchant/login", response.headers["Location"])

    def test_TC50_merchant_actions_need_login(self):
        self.merchant.post("/merchant/open", data={"is_open": "0"})
        self.merchant.post(f"/merchant/products/{ADOBO}/availability", data={"available": "0"})
        self.merchant.post(f"/merchant/products/{ADOBO}/remove")
        self.assertEqual(self.query("SELECT is_open FROM merchants WHERE id = 1")[0]["is_open"], 1)
        row = self.query("SELECT available, removed FROM menu_items WHERE id = ?", (ADOBO,))[0]
        self.assertEqual((row["available"], row["removed"]), (1, 0))

    def test_TC51_new_stall_without_map_spot_is_listed_under_not_on_map(self):
        self.signup_merchant()
        page = self.student.get("/").get_data(as_text=True)
        self.assertIn("Stalls not on the map yet", page)
        self.assertIn("Lola&#39;s Halo-Halo", page)

    def test_TC52_merchant_can_place_stall_on_map_and_edit_details(self):
        self.signup_merchant()
        self.merchant.post("/merchant/settings", data={"name": "Lola's Best Halo-Halo", "category": "Desserts",
                                                      "location_note": "Canteen 2", "map_x": "7", "map_y": "2"})
        row = self.query("SELECT name, map_x, map_y FROM merchants WHERE email = 'lola@example.com'")[0]
        self.assertEqual((row["name"], row["map_x"], row["map_y"]), ("Lola's Best Halo-Halo", 7, 2))
        self.assertNotIn("Stalls not on the map yet", self.student.get("/").get_data(as_text=True))

    def test_TC53_map_spot_validation(self):
        self.login_merchant(1)
        base = {"name": "A", "category": "B", "location_note": ""}
        taken = self.merchant.post("/merchant/settings", data={**base, "map_x": "3", "map_y": "1"}, follow_redirects=True)
        self.assertIn("already uses that map spot", taken.get_data(as_text=True))          # (3,1) is stall 2's spot
        for bad in [{"map_x": "10", "map_y": "1"}, {"map_x": "-1", "map_y": "1"}, {"map_x": "a", "map_y": "1"},
                    {"map_x": "4", "map_y": ""}]:
            self.merchant.post("/merchant/settings", data={**base, **bad})
        row = self.query("SELECT map_x, map_y FROM merchants WHERE id = 1")[0]
        self.assertEqual((row["map_x"], row["map_y"]), (1, 1))                              # unchanged


# ===================================================================== products
class TestProducts(BaseTest):
    def setUp(self):
        super().setUp()
        self.login_merchant(1)

    def add_product(self, **over):
        data = {"name": "Tapsilog", "price": "85", "category": "Rice Meals", **over}
        return self.merchant.post("/merchant/products/add", data=data, follow_redirects=True)

    def test_TC54_add_product_shows_on_student_menu(self):
        self.assertIn("Product added", self.add_product().get_data(as_text=True))
        self.assertIn("Tapsilog", self.student.get("/menu/1").get_data(as_text=True))
        self.assertEqual(self.query("SELECT price FROM menu_items WHERE name = 'Tapsilog'")[0]["price"], 85.0)

    def test_TC55_invalid_product_input_rejected(self):
        before = len(self.query("SELECT id FROM menu_items"))
        for bad in [{"price": "0"}, {"price": "-5"}, {"price": "abc"}, {"price": "nan"}, {"price": "inf"},
                    {"price": "100000"}, {"price": ""}, {"name": "  "}, {"name": "x" * 61}, {"category": ""}]:
            self.add_product(**bad)
        self.assertEqual(len(self.query("SELECT id FROM menu_items")), before)

    def test_TC56_price_is_rounded_to_two_decimals(self):
        self.add_product(price="12.345")
        self.assertEqual(self.query("SELECT price FROM menu_items WHERE name = 'Tapsilog'")[0]["price"], 12.35)

    def test_TC57_edit_product(self):
        self.merchant.post(f"/merchant/products/{ADOBO}", data={"name": "Adobo Special", "price": "75", "category": "Rice Meals"})
        row = self.query("SELECT name, price FROM menu_items WHERE id = ?", (ADOBO,))[0]
        self.assertEqual((row["name"], row["price"]), ("Adobo Special", 75.0))
        self.assertIn("Adobo Special", self.student.get("/menu/1").get_data(as_text=True))

    def test_TC58_edit_with_invalid_price_changes_nothing(self):
        self.merchant.post(f"/merchant/products/{ADOBO}", data={"name": "Hacked", "price": "-1", "category": "x"})
        self.assertEqual(self.query("SELECT name FROM menu_items WHERE id = ?", (ADOBO,))[0]["name"], "Chicken Adobo with Rice")

    def test_TC59_remove_hides_product_but_keeps_order_history(self):
        self.place_order(times=1)
        oid = self.query("SELECT id FROM orders")[0]["id"]
        self.merchant.post(f"/merchant/products/{ADOBO}/remove")
        self.assertNotIn("Chicken Adobo", self.student.get("/menu/1").get_data(as_text=True))
        self.assertNotIn("Chicken Adobo", self.merchant.get("/merchant/products").get_data(as_text=True))
        self.assertEqual(self.add_to_cart().status_code, 404)                                   # can't be added any more
        self.assertIn("Chicken Adobo", self.student.get("/orders").get_data(as_text=True))   # history intact
        self.assertEqual(self.query("SELECT removed FROM menu_items WHERE id = ?", (ADOBO,))[0]["removed"], 1)
        self.assertEqual(self.order_status(oid), "pending")

    def test_TC60_product_removed_after_adding_to_cart_blocks_checkout(self):
        self.signup()
        self.add_to_cart()
        self.merchant.post(f"/merchant/products/{ADOBO}/remove")
        cart = self.student.get("/cart").get_data(as_text=True)
        self.assertIn("No longer on the menu", cart)
        self.assertIn("no longer on the menu", self.checkout().get_data(as_text=True))
        self.assertEqual(self.order_count(), 0)

    def test_TC61_cannot_edit_remove_or_toggle_another_merchants_product(self):
        self.merchant.post("/merchant/products/4", data={"name": "Hacked", "price": "1", "category": "x"})
        self.merchant.post("/merchant/products/4/remove")
        self.merchant.post("/merchant/products/4/availability", data={"available": "0"})
        row = self.query("SELECT name, available, removed FROM menu_items WHERE id = 4")[0]
        self.assertEqual((row["name"], row["available"], row["removed"]), ("Fries", 1, 0))
        self.assertEqual(self.merchant.get("/merchant/products/4").status_code, 404)

    def test_TC62_sold_out_switch_toggles_availability(self):
        self.merchant.post(f"/merchant/products/{ADOBO}/availability", data={"available": "0"})
        self.assertIn("Sold out", self.student.get("/menu/1").get_data(as_text=True))
        self.merchant.post(f"/merchant/products/{ADOBO}/availability", data={"available": "1"})
        self.assertEqual(self.query("SELECT available FROM menu_items WHERE id = ?", (ADOBO,))[0]["available"], 1)


# ===================================================================== variations
class TestVariations(BaseTest):
    def setUp(self):
        super().setUp()
        self.login_merchant(3)        # stall 3 sells Milk Tea (item 8)

    def test_TC63_student_menu_shows_variation_choices(self):
        page = self.student.get("/menu/3").get_data(as_text=True)
        for text in ["Size", "Regular", "Large", "(+₱10.00)", "Add-ons", "Pearls"]:
            self.assertIn(text, page)

    def test_TC64_required_choice_missing_is_rejected(self):
        page = self.add_to_cart(MILK_TEA).get_data(as_text=True)
        self.assertIn("Please choose one option for", page)
        self.assertIsNone(self.session_of(self.student).get("cart"))

    def test_TC65_price_includes_option_extras_and_is_saved_on_the_order(self):
        choices = [("Size", "Large"), ("Add-ons", "Pearls"), ("Add-ons", "Nata de coco")]
        self.place_order(item_id=MILK_TEA, times=2, choices=choices)
        order = self.query("SELECT total FROM orders")[0]
        self.assertEqual(order["total"], 170.0)                               # 2 x (55 + 10 + 10 + 10)
        line = self.query("SELECT name, options_text, price, qty FROM order_items")[0]
        self.assertEqual((line["price"], line["qty"]), (85.0, 2))
        self.assertEqual(line["options_text"], "Size: Large; Add-ons: Pearls, Nata de coco")

    def test_TC66_optional_group_can_be_skipped(self):
        self.place_order(item_id=MILK_TEA, times=1, choices=[("Size", "Regular")])
        self.assertEqual(self.query("SELECT total FROM orders")[0]["total"], 55.0)

    def test_TC67_same_product_with_different_options_makes_separate_lines(self):
        self.signup()
        self.add_to_cart(MILK_TEA, [("Size", "Regular")])
        self.add_to_cart(MILK_TEA, [("Size", "Large")])
        self.add_to_cart(MILK_TEA, [("Size", "Large")])                      # same as line 2: quantity goes up
        lines = self.session_of(self.student)["cart"]["lines"]
        self.assertEqual([l["qty"] for l in lines], [1, 2])

    def test_TC68_merchant_order_screen_shows_chosen_options(self):
        self.place_order(item_id=MILK_TEA, times=1, choices=[("Size", "Large")])
        page = self.merchant.get("/merchant").get_data(as_text=True)
        self.assertIn("Size: Large", page)

    def test_TC69_option_from_another_product_rejected(self):
        wrong = self.option_id(ADOBO, "Extra rice", "1 extra cup")
        r = self.student.post("/cart/add", data={"menu_item_id": MILK_TEA,
                                                  f"group_{self.group_id(MILK_TEA, 'Size')}": wrong}, follow_redirects=True)
        self.assertIn("no longer available", r.get_data(as_text=True))
        self.assertIsNone(self.session_of(self.student).get("cart"))

    def test_TC70_two_choices_in_a_single_group_rejected(self):
        gid = self.group_id(MILK_TEA, "Size")
        both = [self.option_id(MILK_TEA, "Size", "Regular"), self.option_id(MILK_TEA, "Size", "Large")]
        r = self.student.post("/cart/add", data={"menu_item_id": MILK_TEA, f"group_{gid}": both}, follow_redirects=True)
        self.assertIn("only one option", r.get_data(as_text=True))

    def test_TC71_merchant_can_add_group_and_options_and_students_see_them(self):
        self.merchant.post(f"/merchant/products/{MILK_TEA}/groups/add", data={"name": "Sugar level", "kind": "single"})
        gid = self.group_id(MILK_TEA, "Sugar level")
        self.merchant.post(f"/merchant/groups/{gid}/options/add", data={"name": "50%", "price_delta": ""})
        self.merchant.post(f"/merchant/groups/{gid}/options/add", data={"name": "100%", "price_delta": "0"})
        page = self.student.get("/menu/3").get_data(as_text=True)
        self.assertIn("Sugar level", page)
        self.assertIn("50%", page)
        self.assertIn("Please choose one option for &#39;Sugar level&#39;", self.add_to_cart(MILK_TEA, [("Size", "Regular")]).get_data(as_text=True))

    def test_TC72_invalid_group_or_option_input_rejected(self):
        groups = len(self.query("SELECT id FROM variation_groups"))
        self.merchant.post(f"/merchant/products/{MILK_TEA}/groups/add", data={"name": "X", "kind": "bogus"})
        self.merchant.post(f"/merchant/products/{MILK_TEA}/groups/add", data={"name": " ", "kind": "single"})
        self.assertEqual(len(self.query("SELECT id FROM variation_groups")), groups)
        gid = self.group_id(MILK_TEA, "Size")
        options = len(self.query("SELECT id FROM variation_options"))
        for bad in [{"name": "Huge", "price_delta": "-5"}, {"name": "Huge", "price_delta": "abc"},
                    {"name": "", "price_delta": "5"}, {"name": "Huge", "price_delta": "99999"}]:
            self.merchant.post(f"/merchant/groups/{gid}/options/add", data=bad)
        self.assertEqual(len(self.query("SELECT id FROM variation_options")), options)

    def test_TC73_group_and_option_limits(self):
        for i in range(10):
            self.merchant.post(f"/merchant/products/{MILK_TEA}/groups/add", data={"name": f"G{i}", "kind": "multiple"})
        self.assertEqual(len(self.query("SELECT id FROM variation_groups WHERE menu_item_id = ?", (MILK_TEA,))), services.MAX_GROUPS_PER_ITEM)
        gid = self.group_id(MILK_TEA, "Add-ons")
        for i in range(15):
            self.merchant.post(f"/merchant/groups/{gid}/options/add", data={"name": f"O{i}", "price_delta": "1"})
        self.assertEqual(len(self.query("SELECT id FROM variation_options WHERE group_id = ?", (gid,))), services.MAX_OPTIONS_PER_GROUP)

    def test_TC74_deleting_an_option_after_adding_to_cart_blocks_checkout(self):
        self.signup()
        self.add_to_cart(MILK_TEA, [("Size", "Large")])
        oid = self.option_id(MILK_TEA, "Size", "Large")
        self.merchant.post(f"/merchant/options/{oid}/delete")
        self.assertIn("no longer available", self.student.get("/cart").get_data(as_text=True))
        self.assertIn("no longer available", self.checkout().get_data(as_text=True))
        self.assertEqual(self.order_count(), 0)

    def test_TC75_deleting_a_group_removes_its_options_and_keeps_old_orders(self):
        self.place_order(item_id=MILK_TEA, times=1, choices=[("Size", "Large")])
        gid = self.group_id(MILK_TEA, "Size")
        self.merchant.post(f"/merchant/groups/{gid}/delete")
        self.assertEqual(self.query("SELECT id FROM variation_options WHERE group_id = ?", (gid,)), [])
        self.assertIn("Size: Large", self.student.get("/orders").get_data(as_text=True))       # history keeps its text

    def test_TC76_merchant_cannot_change_variations_of_another_merchants_product(self):
        other = app.test_client()
        self.login_merchant(1, client=other)                       # stall 1 tries to touch stall 3's Milk Tea
        before = len(self.query("SELECT id FROM variation_groups"))
        other.post(f"/merchant/products/{MILK_TEA}/groups/add", data={"name": "Evil", "kind": "single"})
        gid = self.group_id(MILK_TEA, "Size")
        other.post(f"/merchant/groups/{gid}/options/add", data={"name": "Evil", "price_delta": "0"})
        other.post(f"/merchant/groups/{gid}/delete")
        oid = self.option_id(MILK_TEA, "Size", "Large")
        other.post(f"/merchant/options/{oid}/delete")
        self.assertEqual(len(self.query("SELECT id FROM variation_groups")), before)
        self.assertEqual(len(self.query("SELECT id FROM variation_options WHERE group_id = ?", (gid,))), 2)

    def test_TC77_removing_a_product_hides_its_variation_pages(self):
        self.merchant.post(f"/merchant/products/{MILK_TEA}/remove")
        self.assertEqual(self.merchant.get(f"/merchant/products/{MILK_TEA}").status_code, 404)


# ===================================================================== old database
class TestOldDatabase(unittest.TestCase):
    def test_TC78_old_version_database_gives_clear_message(self):
        import sqlite3
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "old.db")
            conn = sqlite3.connect(path)
            conn.execute("CREATE TABLE merchants (id INTEGER PRIMARY KEY, name TEXT, pin TEXT)")
            conn.commit()
            conn.close()
            with self.assertRaises(RuntimeError) as ctx:
                db.init_db(path)
            self.assertIn("older version", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
