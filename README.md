# CanteenGo (Flask, version 2)

A canteen pre-order website for university students. Students create an account, pick a stall on the map, pre-order (with options like size) for a pickup time, and track the order. Merchants log in with email and password, manage their own products and variations, and update order status. Payment is **not** in the app: students pay the merchant at pickup.

See **CHANGES.md** for everything that changed since the first Flask version.

Stack: **Flask + Jinja templates + SQLite**. Only one dependency (Flask).

## Run it

```bash
python3 -m venv .venv                 # once
source .venv/bin/activate             # Windows: .venv\Scripts\activate
pip install -r requirements.txt       # once
python3 app.py
```

Open http://localhost:5000 (students) and http://localhost:5000/merchant (merchants).
The database `canteengo.db` is created automatically with sample stalls and menus. To reset it: `python3 db.py`.

**Sample logins** (demo data only):
- Merchants: `stall1@example.com` … `stall5@example.com`, password `canteen123`
- Students: create your own at `/signup`
- New merchants sign up at `/merchant/signup` and need the sign-up code (default `canteengo-merchant`)

**Settings** (environment variables, all optional):

| Variable | Purpose | Default |
|---|---|---|
| `SECRET_KEY` | Signs login cookies. Set it for anything shared. | development key |
| `MERCHANT_SIGNUP_CODE` | Code the team gives real merchants to create a stall | `canteengo-merchant` |
| `ALLOWED_EMAIL_DOMAIN` | Only allow student sign-ups from this email domain, e.g. `university.edu.ph` | any email |
| `CANTEENGO_DB` | Database file path | `canteengo.db` next to `app.py` |
| `PORT` | Port to run on | `5000` |

If you have a database from the first Flask version, delete it first (`canteengo.db`); the app will tell you if it finds an old one.

## Where things live

| File | What it does | Touch it when… |
|---|---|---|
| `app.py` | Routes: which URL shows which page or handles which form | adding a page or button |
| `services.py` | Business rules: validation, pickup time, order status flow | changing a rule (e.g. the no-show ban) |
| `db.py`, `schema.sql` | Database connection, tables, sample data | adding a table or column, real stalls and prices |
| `templates/*.html` | The pages (Jinja) | changing what a page shows |
| `static/style.css` | Colors and layout | restyling |
| `tests/test_app.py` | 78 automated tests, TC01-TC78 | adding a feature (add its tests too) |
| `CHANGES.md` | What changed in version 2 and why | writing the paper or reviewing the work |

Tip: a typical change touches `services.py` (the rule), `app.py` (the route that calls it) and one template.

## How a request flows (good for the paper)

Browser → route in `app.py` → rule in `services.py` → SQL in SQLite → back to `app.py` → `render_template` fills a Jinja page → browser.

## Example: add a new feature in 4 steps

Say merchants should see a page of today's completed orders:
1. `services.py`: write `merchant_completed_orders(conn, merchant_id)` with a `SELECT ... WHERE status = 'completed'`.
2. `app.py`: add `@app.route("/merchant/history")` with `@merchant_required`, call the function, `render_template("merchant_history.html", ...)`.
3. `templates/merchant_history.html`: copy `merchant_dashboard.html` and keep only the order cards.
4. `tests/test_app.py`: add a test that completes an order and checks it appears.

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

Tests use a temporary database and a frozen clock, so they pass at any time of day.

## What's included

Student accounts (sign up, log in, log out), stall map (merchants place themselves), menu per stall with options, cart, pre-order with validated pickup time, student cancel (only while pending), merchant accounts with sign-up code, order queue with status buttons, merchant cancel for unavailable orders, product add/edit/remove/sold-out, variations (choose one or choose any, with extra prices), pause orders, stall settings. Order pages refresh every 10 seconds.

## Known limitations (state these honestly in the paper)

- **Student identity is not verified** (we have no list of real ID numbers). Unique ID and email are required; set `ALLOWED_EMAIL_DOMAIN` for a school-email check. No email verification or password reset.
- **No login rate limiting and no CSRF tokens** (cookies use `SameSite=Lax`). Fine for a class demo, not for a public launch.
- **Not built yet:** no-show counter and ban rule, inventory counts, true real-time updates (pages reload), order history views, restoring removed products.
- **Sample data only:** stalls, prices, the map layout and the demo password are fictional.
- One canteen, same-day pickup only, runs on one machine.
