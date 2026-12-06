"""Read-only catalogue: GET /stalls, GET /stalls/{id}, GET /categories, GET /menu (PRD §10)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.catalog import service
from app.catalog.schemas import CategoryOut, MenuItemOut, StallDetailOut, StallOut
from app.deps import DB
from app.errors import ApiError

router = APIRouter(tags=["catalog"])


@router.get("/stalls", response_model=list[StallOut])
def list_stalls(db: DB) -> list[StallOut]:
    return service.list_stalls(db)


@router.get("/stalls/{stall_id}", response_model=StallDetailOut)
def get_stall(stall_id: int, db: DB) -> StallDetailOut:
    found = service.get_stall(db, stall_id)
    if found is None:
        raise ApiError(404, "stall_not_found", "We couldn't find that stall.")
    stall, out = found
    return StallDetailOut(**out.model_dump(), menu=service.search_menu(db, stall_id=stall.id))


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: DB) -> list[CategoryOut]:
    return service.list_categories(db)


@router.get("/menu", response_model=list[MenuItemOut])
def menu(
    db: DB,
    q: Annotated[str | None, Query(max_length=100, description="Search item or stall name")] = None,
    category: Annotated[str | None, Query(max_length=60, description="Category slug")] = None,
    stall: Annotated[int | None, Query(description="Stall ID")] = None,
) -> list[MenuItemOut]:
    return service.search_menu(db, q=q, category=category, stall_id=stall)
