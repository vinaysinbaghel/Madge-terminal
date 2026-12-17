"""Authenticated user watchlist CRUD endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.market import Instrument
from app.models.user import User, Watchlist, WatchlistItem
from app.schemas.api import WatchlistCreate, WatchlistItemCreate, WatchlistOut
from app.services import market_service
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/watchlists", tags=["watchlists"])


def _serialize_watchlist(db: Session, wl: Watchlist) -> WatchlistOut:
    inst_ids = [item.instrument_id for item in wl.items]
    instruments = (
        db.scalars(
            select(Instrument)
            .options(joinedload(Instrument.exchange))
            .where(Instrument.id.in_(inst_ids))
        )
        .unique()
        .all()
        if inst_ids
        else []
    )
    summaries = market_service.build_instrument_summaries(db, list(instruments))
    return WatchlistOut(id=wl.id, name=wl.name, created_at=wl.created_at, items=summaries)


@router.get("", response_model=list[WatchlistOut])
def get_watchlists(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WatchlistOut]:
    """Return all watchlists for the authenticated user."""
    wls = (
        db.scalars(
            select(Watchlist)
            .options(joinedload(Watchlist.items))
            .where(Watchlist.user_id == current_user.id)
            .order_by(Watchlist.id.asc())
        )
        .unique()
        .all()
    )
    return [_serialize_watchlist(db, wl) for wl in wls]


@router.post("", response_model=WatchlistOut, status_code=status.HTTP_201_CREATED)
def create_watchlist(
    payload: WatchlistCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    """Create a new named watchlist."""
    existing = db.scalar(
        select(Watchlist).where(
            Watchlist.user_id == current_user.id,
            Watchlist.name == payload.name.strip(),
        )
    )
    if existing is not None:
        raise HTTPException(status_code=400, detail="Watchlist name already exists")
    wl = Watchlist(user_id=current_user.id, name=payload.name.strip())
    db.add(wl)
    db.commit()
    db.refresh(wl)
    return WatchlistOut(id=wl.id, name=wl.name, created_at=wl.created_at, items=[])


@router.post("/{watchlist_id}/items", response_model=WatchlistOut)
def add_watchlist_item(
    watchlist_id: int,
    payload: WatchlistItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    """Add an instrument to a user watchlist."""
    wl = db.scalar(
        select(Watchlist)
        .options(joinedload(Watchlist.items))
        .where(Watchlist.id == watchlist_id, Watchlist.user_id == current_user.id)
    )
    if wl is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")

    inst = db.scalar(select(Instrument).where(Instrument.id == payload.instrument_id))
    if inst is None:
        raise HTTPException(status_code=404, detail="Instrument not found")

    exists = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.watchlist_id == wl.id,
            WatchlistItem.instrument_id == inst.id,
        )
    )
    if exists is None:
        db.add(WatchlistItem(watchlist_id=wl.id, instrument_id=inst.id))
        db.commit()
        db.refresh(wl)
    return _serialize_watchlist(db, wl)


@router.delete("/{watchlist_id}/items/{instrument_id}", response_model=WatchlistOut)
def remove_watchlist_item(
    watchlist_id: int,
    instrument_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WatchlistOut:
    """Remove an instrument from a user watchlist."""
    wl = db.scalar(
        select(Watchlist)
        .options(joinedload(Watchlist.items))
        .where(Watchlist.id == watchlist_id, Watchlist.user_id == current_user.id)
    )
    if wl is None:
        raise HTTPException(status_code=404, detail="Watchlist not found")

    item = db.scalar(
        select(WatchlistItem).where(
            WatchlistItem.watchlist_id == wl.id,
            WatchlistItem.instrument_id == instrument_id,
        )
    )
    if item is not None:
        db.delete(item)
        db.commit()
        db.refresh(wl)
    return _serialize_watchlist(db, wl)
