# CanteenGo: changes from the first Flask version to version 2

Version 2 adds **student accounts**, **merchant accounts**, **merchant product management** and **product variations**.
The original `canteengo_flask.zip` was left untouched; everything below was built in a copy.

Date: 2026-11-26 · Tests: 78 automated tests pass (was 33) · Also checked by hand in a browser (guest → sign-up → order; merchant sign-up → product → variations → map).

---

## 1. What is new (plain language)

| Feature | What users can do now |
|---|---|
| **Student accounts** | Sign up with name, student ID number, email and password. Log in and out. Orders belong to the account, so "My Orders" is private and the old "type any ID" lookup is gone. |
| **Merchant accounts** | Merchants log in with **email + password** instead of a stall dropdown and PIN. New merchants can sign up themselves with a **merchant sign-up code** the team gives them; signing up creates their stall. |
| **Merchant product management** | Add, edit, remove and mark sold out their own products. "Remove" hides a product but keeps old orders intact. |
| **Variations** | Each product can have option groups: **"choose one"** (required, e.g. Size) or **"choose any"** (optional, e.g. Add-ons). Each option can add an extra price. Students pick options on the menu; the cart, order and merchant screen show them. |
| **Stall settings** | Merchants edit stall name, category, location note, and choose their own **map column and row**. Stalls without a map spot appear in a "Stalls not on the map yet" list. |

## 2. Decisions I made (change any of these)

1. **Merchant sign-up needs a shared code.** Without it, anyone could create a fake stall on the student map. Default code: `canteengo-merchant`; set your own with the `MERCHANT_SIGNUP_CODE` environment variable. The team gives the code to real merchants.
2. **Merchants place their own stall on the map** by typing a column and row (0-9). Two stalls cannot share a spot. This avoids needing an admin screen.
3. **"Delete product" hides it** (`removed = 1`) instead of erasing it, so past orders still show correctly. There is no "undo remove" screen yet.
4. **Variations come in two kinds only**: choose exactly one (required) or choose any (optional). Limits: 5 groups per product, 10 options per group, extra price from 0 up. Choices cost extra, never less.
5. **Student email domain restriction is optional.** If `ALLOWED_EMAIL_DOMAIN` is set (e.g. `university.edu.ph`), only that domain can sign up. If not set, any valid email works. This is the strongest check available without a list of real students.
6. **Browsing needs no account; ordering does.** A guest can build a cart; checkout asks them to log in or sign up and brings them back to the cart.
7. **No-show ban is NOT built yet.** Accounts now make it possible (add a counter on the student), but it was not requested in this round.
8. **Existing data is not migrated.** The database design changed; see section 6.

## 3. Database changes (`schema.sql`, `db.py`)

| Table | Change |
|---|---|
| `students` | **New.** `student_number` (unique, not case-sensitive), `name`, `email` (unique), `password_hash`, `created_at`. |
| `merchants` | **Changed.** Removed `pin`. Added `email` (unique), `password_hash`, `location_note`, `created_at`. `map_x` / `map_y` may now be empty (stall not placed yet); a unique index stops two stalls sharing a spot. |
| `menu_items` | **Changed.** Added `removed` (1 = deleted by the merchant). Price must now be greater than 0. |
| `variation_groups` | **New.** One row per choice on a product: `menu_item_id`, `name`, `kind` (`single` or `multiple`). |
| `variation_options` | **New.** One row per option: `group_id`, `name`, `price_delta` (extra price, 0 or more). Deleting a group deletes its options. |
| `orders` | **Changed.** `student_id` now points to a `students` row. `student_name` and `student_number` are still copied onto the order at order time. |
| `order_items` | **Changed.** Added `options_text` (e.g. `Size: Large; Add-ons: Pearls`). `price` is now the **unit price including options**. |

`db.py`: sample merchants have emails `stall1@example.com` … `stall5@example.com` with password `canteen123` (stored hashed). Sample variations were added to Milk Tea (Size, Add-ons) and Chicken Adobo (Extra rice). `init_db` now refuses to run on a version-1 database and tells you to delete it.

## 4. Business rules (`services.py`)

- **Passwords** are hashed with Werkzeug (`generate_password_hash`, `check_password_hash`). Plain passwords are never stored. Minimum 8 characters.
- **Validation** for emails, student numbers (3-20 letters, numbers or dashes), prices (number, above 0, at most 10,000, rounded to 2 decimals) and map spots.
- **Same error for wrong email or wrong password**, so the login page doesn't reveal which emails exist.
- **Options are checked twice**: when added to the cart and again at checkout, because a merchant may have edited or removed things in between. A cart line whose product or option disappeared is shown with a red message and blocks checkout until it is removed.
- **Prices always come from the database**, never from the browser, including option extras.
- **Ownership checks**: a merchant can only edit their own products, groups, options and orders.
- New functions: `create_student`, `check_student_login`, `create_merchant`, `check_merchant_login`, `update_stall`, `add_product`, `update_product`, `remove_product`, `add_group`, `delete_group`, `add_option`, `delete_option`, `check_option_ids`, `price_line`, `cart_lines`.
- Changed: `create_order` now takes the logged-in student and cart lines with options; `student_orders` and `student_cancel` use the student's account id; `get_menu` hides removed products and includes variations.
- Removed: the PIN login check and `merchant_set_availability` by raw item id (now checks ownership).

## 5. Pages and routes (`app.py`, `templates/`)

New or changed routes:

| URL | Who | What |
|---|---|---|
| `/signup`, `/login`, `/logout` | Student | Account pages. After login you return to where you were (`next`), only to pages on this site. |
| `/orders`, `/orders/<id>/cancel` | Student (login required) | Own orders only. No student ID field any more. |
| `/checkout` | Student (login required) | Pickup time only; name and ID come from the account. |
| `/cart/add`, `/cart/update` | Anyone | Cart lines now hold options; same product with the same options merges into one line; update works by line number. |
| `/merchant/signup`, `/merchant/login`, `/merchant/logout` | Merchant | Email + password; sign-up needs the code. |
| `/merchant` | Merchant | Orders only (menu switches moved to Products). |
| `/merchant/products` (+ `/add`, `/<id>`, `/<id>/remove`, `/<id>/availability`) | Merchant | Product list, add, edit, remove, sold-out switch. |
| `/merchant/products/<id>/groups/add`, `/merchant/groups/<id>/delete`, `/merchant/groups/<id>/options/add`, `/merchant/options/<id>/delete` | Merchant | Variation management. |
| `/merchant/settings` | Merchant | Stall name, category, location note, map spot. |

Templates: new `student_login`, `student_signup`, `merchant_base`, `merchant_signup`, `merchant_products`, `merchant_product_edit`, `merchant_settings`. Changed: `base` (login state in the navigation), `map` (unplaced stalls), `stalls`, `menu` (variation choices), `cart`, `orders`, `merchant_login`, `merchant_dashboard`.

Security settings added: session cookie `SameSite=Lax`; login redirects only to same-site paths.

Order pages refresh every 10 seconds, as in the first version.

## 6. Upgrading from the first Flask version

Run it in a new folder, or delete the old `canteengo.db` first. Version-1 data (PIN merchants, typed student IDs) cannot be converted automatically, and the app will say so instead of crashing. Since your real menu data will be entered manually anyway, nothing important is lost.

## 7. Tests (`tests/test_app.py`)

78 tests, named TC01-TC78 (**renumbered**: the old TC01-TC33 are not the same numbers any more). New groups:

- TC11-TC22 student accounts (sign-up, hashed password, duplicates, domain rule, login/logout, safe redirects)
- TC43-TC53 merchant accounts and stall settings (sign-up code, login, map spot rules)
- TC54-TC62 products (add, validation, edit, remove with history kept, ownership, sold-out)
- TC63-TC77 variations (required and optional choices, pricing, limits, deleting options after adding to cart, ownership)
- TC78 old database message

Tests use a fast password hash and a frozen clock so they run in a few seconds at any time of day.

## 8. Known limitations (state these honestly in the paper)

- **Student identity is not verified.** Anyone could sign up with another student's ID number or any email. Mitigations: unique ID and email, optional school email domain. A real launch needs the university's login or an email verification link.
- **No password reset** and **no email verification** (needs an email service).
- **No login rate limiting and no CSRF tokens** (only `SameSite=Lax`). Fine for a class demo, not for a public launch.
- **The merchant sign-up code is one shared secret**, not per-merchant approval.
- **No "restore removed product" screen** and no product photos or descriptions.
- **Map placement is manual** and the map rescales when a stall uses a far column, so existing stalls shift a little.
- **Still not built:** no-show counter and ban rule, inventory counts, live (push) updates, order history filters.
- Sample stalls, prices and the demo password are fictional; change them before any public use. Set `SECRET_KEY` for anything shared.
