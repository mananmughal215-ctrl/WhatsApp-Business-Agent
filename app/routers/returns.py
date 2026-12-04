from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order, Return
from app.security import get_current_user

router = APIRouter(prefix="/returns", tags=["Returns"])

RETURN_STATUSES = ["requested", "approved", "rejected", "refunded"]


class ReturnCreate(BaseModel):
    order_id: int
    reason: str


@router.get("/")
def list_returns(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(Return).filter(Return.owner_id == user.id).all()


@router.post("/")
def create_return(data: ReturnCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == data.order_id, Order.owner_id == user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status != "delivered":
        raise HTTPException(status_code=400, detail="Return sirf delivered order ka ho sakta hai")

    existing = db.query(Return).filter(Return.order_id == order.id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Is order ki return request pehle se hai")

    ret = Return(
        order_id=order.id,
        reason=data.reason.strip(),
        status="requested",
        owner_id=user.id,
    )
    db.add(ret)
    db.commit()
    db.refresh(ret)
    return ret


@router.patch("/{return_id}/status")
def update_return_status(return_id: int, status: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if status not in RETURN_STATUSES:
        raise HTTPException(status_code=400, detail="Ghalat status")
    ret = db.query(Return).filter(Return.id == return_id, Return.owner_id == user.id).first()
    if not ret:
        raise HTTPException(status_code=404, detail="Return not found")
    ret.status = status
    db.commit()
    db.refresh(ret)
    return ret