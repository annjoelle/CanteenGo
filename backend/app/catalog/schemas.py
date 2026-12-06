from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

StallStatus = Literal["open", "closed", "paused"]


class Region(BaseModel):
    x: float
    y: float
    w: float
    h: float


class StallOut(BaseModel):
    id: int
    slug: str
    name: str
    tagline: str | None
    counter_label: str
    landmark: str
    opens_at: str  # "HH:MM", Asia/Manila
    closes_at: str
    status: StallStatus
    status_label: str
    accepting_orders: bool
    region: Region
    photo_url: str | None
    photo_alt: str | None
    item_count: int


class CategoryOut(BaseModel):
    id: int
    slug: str
    name: str


class StallRef(BaseModel):
    id: int
    slug: str
    name: str
    counter_label: str


class MenuItemOut(BaseModel):
    id: int
    name: str
    description: str | None
    price: Decimal
    is_available: bool
    image_url: str | None
    category: CategoryOut
    stall: StallRef


class StallDetailOut(StallOut):
    menu: list[MenuItemOut]
