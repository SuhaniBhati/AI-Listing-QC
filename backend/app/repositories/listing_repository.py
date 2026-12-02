"""Repository for Listing CRUD operations."""

from __future__ import annotations

from typing import Any
from sqlalchemy.orm import Session

from app.models.listing import Listing


class ListingRepository:
    def create(self, db: Session, **kwargs) -> Listing:
        obj = Listing(**kwargs)
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj

    def get_by_listing_id(self, db: Session, listing_id: str) -> Listing | None:
        return db.query(Listing).filter(Listing.listing_id == listing_id).first()

    def get_all(self, db: Session, skip: int = 0, limit: int = 20) -> tuple[list[Listing], int]:
        total = db.query(Listing).count()
        items = (
            db.query(Listing)
            .order_by(Listing.created_at.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
        return items, total

    def update(self, db: Session, listing: Listing, **kwargs) -> Listing:
        for key, value in kwargs.items():
            setattr(listing, key, value)
        db.commit()
        db.refresh(listing)
        return listing

    def delete(self, db: Session, listing: Listing) -> None:
        db.delete(listing)
        db.commit()


listing_repository = ListingRepository()
