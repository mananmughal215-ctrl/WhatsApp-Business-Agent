from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Order, Product
from app.security import get_current_user

router = APIRouter(prefix="/orders", tags=["Orders"])


class OrderCreate(BaseModel):
    customer_phone: str
    product_id: int
    quantity: int = 1


@router.get("/")
def list_orders(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return db.query(Order).filter(Order.owner_id == user.id).all()


@router.post("/")
def create_order(data: OrderCreate, db: Session = Depends(get_db), user=Depends(get_current_user)):
    product = db.query(Product).filter(Product.id == data.product_id, Product.owner_id == user.id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    if data.quantity < 1 or product.stock < data.quantity:
        raise HTTPException(status_code=400, detail="Stock kaafi nahi hai")

    product.stock -= data.quantity
    order = Order(
        customer_phone=data.customer_phone,
        product_id=product.id,
        status="pending",
        owner_id=user.id,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


@router.get("/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id, Order.owner_id == user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status")
def update_status(order_id: int, status: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id, Order.owner_id == user.id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    order.status = status
    db.commit()
    db.refresh(order)
    return order