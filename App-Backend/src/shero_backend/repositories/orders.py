from sqlalchemy import select
from sqlalchemy.orm import Session
from shero_backend.models.order import Order

def get_order(db: Session, order_id: str) -> Order | None:
    return db.get(Order, order_id)

def get_customer_order(db: Session, order_id: str, customer_id: str) -> Order | None:
    return db.scalar(select(Order).where(Order.order_id == order_id, Order.customer_id == customer_id))

def list_orders(db: Session) -> list[Order]:
    return list(db.scalars(select(Order).order_by(Order.order_id)))

def list_customer_orders(db: Session, customer_id: str) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.customer_id == customer_id).order_by(Order.order_id)))


def save_order(db: Session, values: dict) -> Order:
    order = get_order(db, values["order_id"])
    if order is None:
        order = Order(**values)
        db.add(order)
    else:
        for key, value in values.items():
            setattr(order, key, value)
    db.flush()
    return order
