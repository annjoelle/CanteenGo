"""Catalogue queries and stall status (open / closed / paused) in Asia/Manila."""

from datetime import datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.catalog.schemas import CategoryOut, MenuItemOut, Region, StallOut, StallRef
from app import clock
from app.config import get_settings
from app.models import Category, MenuItem, Stall


def fmt_time(t) -> str:
    """12-hour clock without platform-specific strftime flags (e.g. 7:00 AM)."""
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def stall_status(stall: Stall, now: datetime | None = None) -> tuple[str, str]:
    now_local = (now or clock.now()).astimezone(get_settings().tz)
    hours = f"{fmt_time(stall.opens_at)} – {fmt_time(stall.closes_at)}"
    if stall.is_paused:
        return "paused", "Not taking orders"
    if stall.opens_at <= now_local.time() < stall.closes_at:
        return "open", f"Open · {hours}"
    return "closed", f"Closed · Opens {fmt_time(stall.opens_at)}"


def stall_out(stall: Stall, item_count: int, now: datetime | None = None) -> StallOut:
    status, label = stall_status(stall, now)
    return StallOut(
        id=stall.id,
        slug=stall.slug,
        name=stall.name,
        tagline=stall.tagline,
        counter_label=stall.counter_label,
        landmark=stall.landmark,
        opens_at=f"{stall.opens_at:%H:%M}",
        closes_at=f"{stall.closes_at:%H:%M}",
        status=status,
        status_label=label,
        accepting_orders=not stall.is_paused,
        region=Region(x=float(stall.region_x), y=float(stall.region_y), w=float(stall.region_w), h=float(stall.region_h)),
        photo_url=stall.photo_url,
        photo_alt=stall.photo_alt,
        item_count=item_count,
    )


def _item_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(MenuItem.stall_id, func.count()).where(MenuItem.is_active.is_(True)).group_by(MenuItem.stall_id)
    ).all()
    return {stall_id: n for stall_id, n in rows}


def list_stalls(db: Session) -> list[StallOut]:
    counts = _item_counts(db)
    stalls = db.scalars(select(Stall).order_by(Stall.name)).all()
    return [stall_out(s, counts.get(s.id, 0)) for s in stalls]


def get_stall(db: Session, stall_id: int) -> tuple[Stall, StallOut] | None:
    stall = db.get(Stall, stall_id)
    if stall is None:
        return None
    return stall, stall_out(stall, _item_counts(db).get(stall.id, 0))


def list_categories(db: Session) -> list[CategoryOut]:
    rows = db.scalars(select(Category).order_by(Category.sort_order, Category.name)).all()
    return [CategoryOut(id=c.id, slug=c.slug, name=c.name) for c in rows]


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def search_menu(
    db: Session, q: str | None = None, category: str | None = None, stall_id: int | None = None
) -> list[MenuItemOut]:
    stmt = (
        select(MenuItem)
        .join(MenuItem.stall)
        .join(MenuItem.category)
        .options(joinedload(MenuItem.stall), joinedload(MenuItem.category))
        .where(MenuItem.is_active.is_(True))
    )
    if q and q.strip():
        pattern = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(or_(MenuItem.name.ilike(pattern, escape="\\"), Stall.name.ilike(pattern, escape="\\")))
    if category:
        stmt = stmt.where(Category.slug == category)
    if stall_id is not None:
        stmt = stmt.where(MenuItem.stall_id == stall_id)
    stmt = stmt.order_by(Stall.name, MenuItem.sort_order, MenuItem.name)
    return [
        MenuItemOut(
            id=i.id,
            name=i.name,
            description=i.description,
            price=i.price,
            is_available=i.is_available,
            image_url=i.image_url,
            category=CategoryOut(id=i.category.id, slug=i.category.slug, name=i.category.name),
            stall=StallRef(id=i.stall.id, slug=i.stall.slug, name=i.stall.name, counter_label=i.stall.counter_label),
        )
        for i in db.scalars(stmt).unique().all()
    ]
