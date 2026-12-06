"""SQLAlchemy models for CanteenGo (PRD §9, with order QR fields from the decisions doc §3)."""

from __future__ import annotations

import enum
from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UserRole(str, enum.Enum):
    customer = "customer"
    staff = "staff"


class OrderStatus(str, enum.Enum):
    placed = "placed"
    preparing = "preparing"
    ready = "ready"
    collected = "collected"
    cancelled = "cancelled"


FINAL_STATUSES = (OrderStatus.collected, OrderStatus.cancelled)


def _in_check(column: str, enum_cls: type[enum.Enum]) -> str:
    values = ", ".join(f"'{m.value}'" for m in enum_cls)
    return f"{column} IN ({values})"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


# --- Accounts and sessions -------------------------------------------------


class User(TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(_in_check("role", UserRole), name="role_valid"),
        CheckConstraint("email = lower(btrim(email))", name="email_normalized"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    # Customer sign-up details (from the USTP ID QR or typed). Kept on the account only:
    # never copied to orders, staff views, logs or the order QR.
    student_number: Mapped[str | None] = mapped_column(String(20), unique=True)
    course: Mapped[str | None] = mapped_column(String(120))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    assignments: Mapped[list[StaffAssignment]] = relationship(back_populates="user")


class UserSession(Base):
    """Server-side session. Only a SHA-256 hash of the opaque token is stored."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    csrf_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    user: Mapped[User] = relationship()


# --- Stalls and catalogue --------------------------------------------------


class Stall(TimestampMixin, Base):
    __tablename__ = "stalls"
    __table_args__ = (
        CheckConstraint("closes_at > opens_at", name="hours_valid"),
        CheckConstraint(
            "region_x >= 0 AND region_y >= 0 AND region_w > 0 AND region_h > 0 "
            "AND region_x + region_w <= 1 AND region_y + region_h <= 1",
            name="region_normalized",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    tagline: Mapped[str | None] = mapped_column(String(200))
    counter_label: Mapped[str] = mapped_column(String(60), nullable=False)
    landmark: Mapped[str] = mapped_column(String(200), nullable=False)
    opens_at: Mapped[time] = mapped_column(Time, nullable=False)
    closes_at: Mapped[time] = mapped_column(Time, nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    # Normalized 2D floor-plan region (0..1 of the plan's width/height)
    region_x: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    region_y: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    region_w: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    region_h: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    photo_url: Mapped[str | None] = mapped_column(String(500))
    photo_alt: Mapped[str | None] = mapped_column(String(300))

    menu_items: Mapped[list[MenuItem]] = relationship(back_populates="stall")


class StaffAssignment(TimestampMixin, Base):
    __tablename__ = "staff_assignments"
    __table_args__ = (UniqueConstraint("user_id", "stall_id", name="uq_staff_assignments_user_stall"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    stall_id: Mapped[int] = mapped_column(
        ForeignKey("stalls.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    user: Mapped[User] = relationship(back_populates="assignments")
    stall: Mapped[Stall] = relationship()


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))


class MenuItem(TimestampMixin, Base):
    __tablename__ = "menu_items"
    __table_args__ = (
        CheckConstraint("price > 0", name="price_positive"),
        UniqueConstraint("stall_id", "name", name="uq_menu_items_stall_name"),
        Index("ix_menu_items_stall_category", "stall_id", "category_id"),
        Index("ix_menu_items_category", "category_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    stall_id: Mapped[int] = mapped_column(ForeignKey("stalls.id", ondelete="RESTRICT"), nullable=False)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_available: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    image_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))

    stall: Mapped[Stall] = relationship(back_populates="menu_items")
    category: Mapped[Category] = relationship()


# --- Pickup and orders -----------------------------------------------------


class PickupSlot(Base):
    __tablename__ = "pickup_slots"
    __table_args__ = (
        UniqueConstraint("stall_id", "starts_at", name="uq_pickup_slots_stall_start"),
        CheckConstraint("capacity > 0", name="capacity_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    stall_id: Mapped[int] = mapped_column(ForeignKey("stalls.id", ondelete="CASCADE"), nullable=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)


class Order(TimestampMixin, Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(_in_check("status", OrderStatus), name="status_valid"),
        CheckConstraint("total >= 0", name="total_nonnegative"),
        UniqueConstraint("customer_id", "submission_key", name="uq_orders_customer_submission"),
        Index("ix_orders_stall_queue", "stall_id", "status", "pickup_at"),
        Index("ix_orders_customer", "customer_id", "created_at"),
        # Short pickup code is unique among a stall's active orders only (decisions §3).
        Index(
            "uq_orders_stall_active_pickup_code",
            "stall_id",
            "pickup_code",
            unique=True,
            postgresql_where=text("status NOT IN ('collected', 'cancelled')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(
        String(20), unique=True, nullable=False,
        server_default=text("'CG-' || nextval('order_reference_seq')"),
    )
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    stall_id: Mapped[int] = mapped_column(ForeignKey("stalls.id", ondelete="RESTRICT"), nullable=False)
    slot_id: Mapped[int] = mapped_column(
        ForeignKey("pickup_slots.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    pickup_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=OrderStatus.placed.value)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    submission_key: Mapped[str] = mapped_column(String(64), nullable=False)
    submission_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    # Order QR pickup (decisions §3): only a hash of the raw token is stored.
    pickup_token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    pickup_code: Mapped[str] = mapped_column(String(8), nullable=False)
    cancel_reason: Mapped[str | None] = mapped_column(String(300))

    lines: Mapped[list[OrderLine]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderLine.id"
    )
    events: Mapped[list[OrderStatusEvent]] = relationship(order_by="OrderStatusEvent.id")
    stall: Mapped[Stall] = relationship()
    slot: Mapped[PickupSlot] = relationship()
    customer: Mapped[User] = relationship()


class OrderLine(Base):
    __tablename__ = "order_lines"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price > 0", name="unit_price_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    menu_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("menu_items.id", ondelete="SET NULL"), index=True
    )
    # Snapshot at checkout, so menu edits never change past orders.
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)

    order: Mapped[Order] = relationship(back_populates="lines")


class OrderStatusEvent(Base):
    __tablename__ = "order_status_events"
    __table_args__ = (
        CheckConstraint(
            "from_status IS NULL OR " + _in_check("from_status", OrderStatus), name="from_status_valid"
        ),
        CheckConstraint(_in_check("to_status", OrderStatus), name="to_status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str] = mapped_column(String(20), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
