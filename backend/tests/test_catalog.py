from datetime import datetime, time
from zoneinfo import ZoneInfo

from app.catalog.service import stall_status
from app.models import Stall

MANILA = ZoneInfo("Asia/Manila")


def test_stalls_list(client):
    r = client.get("/api/v1/stalls")
    assert r.status_code == 200
    stalls = r.json()
    assert {s["slug"] for s in stalls} == {"sweet-tooth", "snack-corner", "brew-and-go"}
    for s in stalls:
        assert 0 <= s["region"]["x"] < 1 and s["region"]["w"] > 0
        assert s["status"] in {"open", "closed", "paused"}
        assert s["item_count"] > 0


def test_stall_detail_has_menu(client):
    stall_id = next(s["id"] for s in client.get("/api/v1/stalls").json() if s["slug"] == "sweet-tooth")
    r = client.get(f"/api/v1/stalls/{stall_id}")
    assert r.status_code == 200
    body = r.json()
    names = {i["name"] for i in body["menu"]}
    assert {"Halo-Halo", "Leche Flan"} <= names
    assert all(i["stall"]["id"] == stall_id for i in body["menu"])


def test_unknown_stall_404(client):
    r = client.get("/api/v1/stalls/999999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "stall_not_found"


def test_menu_lists_items_from_every_stall(client):
    items = client.get("/api/v1/menu").json()
    assert len({i["stall"]["slug"] for i in items}) == 3
    halo = next(i for i in items if i["name"] == "Halo-Halo")
    assert halo["price"] == "50.00" and halo["category"]["slug"] == "desserts"
    assert any(not i["is_available"] for i in items), "seed includes an unavailable item"


def test_menu_search_and_filters(client):
    assert [i["name"] for i in client.get("/api/v1/menu", params={"q": "halo"}).json()] == ["Halo-Halo"]
    # Searching a stall name finds its items.
    brew = client.get("/api/v1/menu", params={"q": "brew"}).json()
    assert brew and all(i["stall"]["slug"] == "brew-and-go" for i in brew)
    drinks = client.get("/api/v1/menu", params={"category": "drinks"}).json()
    assert drinks and all(i["category"]["slug"] == "drinks" for i in drinks)
    stall_id = drinks[0]["stall"]["id"]
    by_stall = client.get("/api/v1/menu", params={"stall": stall_id}).json()
    assert by_stall and all(i["stall"]["id"] == stall_id for i in by_stall)
    # LIKE wildcards are treated literally.
    assert client.get("/api/v1/menu", params={"q": "%"}).json() == []


def test_categories(client):
    slugs = [c["slug"] for c in client.get("/api/v1/categories").json()]
    assert slugs == ["meals", "snacks", "drinks", "desserts"]


def test_reseed_is_idempotent(client):
    from app import seed_demo

    before = client.get("/api/v1/menu").json()
    assert seed_demo.main([]) == 0
    assert client.get("/api/v1/menu").json() == before


def test_stall_status_uses_manila_hours():
    stall = Stall(opens_at=time(9, 0), closes_at=time(17, 0), is_paused=False)
    assert stall_status(stall, datetime(2026, 12, 7, 10, 0, tzinfo=MANILA))[0] == "open"
    assert stall_status(stall, datetime(2026, 12, 7, 8, 59, tzinfo=MANILA))[0] == "closed"
    # 01:30 UTC is 09:30 in Manila.
    assert stall_status(stall, datetime(2026, 12, 7, 1, 30, tzinfo=ZoneInfo("UTC")))[0] == "open"
    stall.is_paused = True
    assert stall_status(stall, datetime(2026, 12, 7, 10, 0, tzinfo=MANILA))[0] == "paused"


def test_health(client):
    assert client.get("/api/v1/health").json() == {"status": "ok", "database": "ok"}
