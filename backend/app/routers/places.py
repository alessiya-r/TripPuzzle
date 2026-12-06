from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.db import get_db
from app.models import Place
from app.schemas import PlaceOut

router = APIRouter(prefix="/api/places", tags=["places"])


@router.get("", response_model=list[PlaceOut])
def list_places(db: Session = Depends(get_db)):
    stmt = select(Place).options(selectinload(Place.opening_hours)).order_by(Place.id)
    return db.scalars(stmt).all()
